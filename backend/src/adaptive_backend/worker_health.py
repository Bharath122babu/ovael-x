"""Health check for the shared durable worker heartbeat."""
from __future__ import annotations

from time import time

from .config import Settings
from .database import Database


def main():
    settings=Settings.from_env()
    db=Database(settings.database_url or settings.db_path)
    try:
        row=db.fetchone('SELECT MAX(seen_at) AS latest FROM worker_heartbeats')
        if not row or not row['latest'] or row['latest']<time()-180:
            raise SystemExit(1)
    finally:
        db.close()


if __name__=='__main__':
    main()
