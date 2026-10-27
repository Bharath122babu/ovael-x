"""Inspect or rebuild one consented user's derived learning state, never evidence.

Default: inventory only. Apply after a database backup; SQLite schema upgrades
also create an automatic pre-v11 backup. PostgreSQL backups follow OPERATIONS.md.
"""
from dataclasses import replace
from pathlib import Path
import argparse
import json
import os

from adaptive_backend.access import consented
from adaptive_backend.adaptive import AdaptiveEngine
from adaptive_backend.config import Settings
from adaptive_backend.database import Database
from adaptive_backend.learning import LearnerEngine
from adaptive_backend.memory import MemoryService


def rebuild(db, user, settings, *, apply=False):
    if not consented(db, user):
        raise ValueError('Saved learner state requires current personalization consent')
    events = db.fetchone('SELECT COUNT(*) n FROM learning_events WHERE user_id=?', (user,))['n']
    result = {'user_id': user, 'retained_events': events, 'mode': 'apply' if apply else 'inventory',
        'model': 'independent-3pl-grid-v1', 'evidence_mutated': False}
    if not apply:
        return result
    db.initialize()
    memory = MemoryService(db, settings.memory_compaction_session_threshold)
    memory.default_personalization = False
    learner = LearnerEngine(db, memory)
    adaptive = AdaptiveEngine(db, memory, learner, settings)
    with db.writer_lock, db.transaction():
        if not consented(db, user):
            raise ValueError('Personalization consent changed before rebuild')
        learner.rebuild_user_state(user)
        adaptive.rebuild_user_state(user)
        after = db.fetchone('SELECT COUNT(*) n FROM learning_events WHERE user_id=?', (user,))['n']
        if events != after:
            raise ValueError('Evidence changed during rebuild')
    result['concept_states'] = db.fetchone('SELECT COUNT(*) n FROM concept_state WHERE user_id=?', (user,))['n']
    result['posteriors'] = db.fetchone('SELECT COUNT(*) n FROM adaptive_posteriors WHERE user_id=?', (user,))['n']
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    targets = parser.add_mutually_exclusive_group(required=True)
    targets.add_argument('--database', help='Existing SQLite path or PostgreSQL URL')
    targets.add_argument('--database-env', help='Name of the environment variable holding the database URL')
    parser.add_argument('--user-id', required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    target = args.database or os.environ.get(args.database_env)
    if not target:
        raise ValueError('Database environment variable is not set')
    if not target.startswith(('postgres://', 'postgresql://')):
        target = str(Path(target).resolve(strict=True))
    settings = Settings.from_env()
    settings = replace(settings, database_url=target if target.startswith(('postgres://', 'postgresql://')) else None,
        db_path=Path(target) if not target.startswith(('postgres://', 'postgresql://')) else settings.db_path)
    db = Database(target)
    try:
        print(json.dumps(rebuild(db, args.user_id, settings, apply=args.apply), indent=2))
    finally:
        db.close()


if __name__ == '__main__':
    main()
