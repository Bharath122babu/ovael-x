"""Rehearse/copy a SQLite snapshot into an EMPTY PostgreSQL database/schema.

Default is inventory only. --apply never overwrites existing application rows.
Private uploads/Markdown must be copied with the backup procedure separately;
this tool preserves their storage keys and reports that requirement explicitly.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from adaptive_backend.database import Database


def quote(name):
    if not re.fullmatch(r'[a-z_][a-z_0-9]*',name):
        raise ValueError('Unexpected schema identifier')
    return '"'+name+'"'


def digest(rows):
    normalized=sorted(json.dumps(list(row),ensure_ascii=False,separators=(',',':'),allow_nan=False) for row in rows)
    return hashlib.sha256('\n'.join(normalized).encode()).hexdigest()


def migrate(source: Path,target_url: str | None=None,*,apply=False):
    source=source.resolve(strict=True)
    if apply and (not target_url or not target_url.startswith(('postgresql://','postgres://'))):
        raise ValueError('An explicit PostgreSQL destination is required')
    with tempfile.TemporaryDirectory(prefix='ovael-migration-') as temporary:
        snapshot=Path(temporary)/'snapshot.db'
        with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as original:
            with closing(sqlite3.connect(snapshot)) as copy:
                original.backup(copy)
        # Upgrade only the private copy, never the caller's original database.
        Database(snapshot).initialize()
        with closing(sqlite3.connect(snapshot)) as copy:
            tables=[row[0] for row in copy.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY rowid")
                    if not row[0].startswith(('sqlite_','knowledge_fts'))]
            report={'mode':'apply' if apply else 'inventory','source_snapshot_sha256':hashlib.sha256(snapshot.read_bytes()).hexdigest(),
                    'tables':{},'private_files':'Storage keys preserved. Restore uploads and Markdown files with their original keys before serving traffic.'}
            if not apply:
                for table in tables:
                    report['tables'][table]={'rows':copy.execute('SELECT COUNT(*) FROM '+quote(table)).fetchone()[0]}
                return report
            target=Database(target_url)
            try:
                target.initialize()
                with target.transaction():
                    target.fetchone('SELECT pg_advisory_xact_lock(?) AS locked',(726091,))
                    target_tables={r['table_name'] for r in target.fetchall("SELECT table_name FROM information_schema.tables WHERE table_schema=current_schema() AND table_type='BASE TABLE'")}
                    for table in target_tables-{'schema_migrations'}:
                        if target.fetchone('SELECT COUNT(*) AS n FROM '+quote(table))['n']:
                            raise ValueError('Destination contains application data; migration refused')
                    for table in ('concepts','knowledge_chunks'):
                        target.execute('ALTER TABLE '+quote(table)+' DISABLE TRIGGER USER')
                    for table in tables:
                        if table not in target_tables:
                            raise ValueError('Source schema contains a table not supported by this release')
                        columns=[r[1] for r in copy.execute('PRAGMA table_info('+quote(table)+')')]
                        selected=','.join(quote(c) for c in columns)
                        rows=copy.execute('SELECT '+selected+' FROM '+quote(table)+' ORDER BY rowid').fetchall()
                        target.executemany('INSERT INTO '+quote(table)+'('+selected+') VALUES('+','.join('?' for _ in columns)+')',rows)
                        migrated=target.fetchall('SELECT '+selected+' FROM '+quote(table))
                        checksum=digest(rows)
                        if digest([[row[c] for c in columns] for row in migrated])!=checksum:
                            raise ValueError('Content reconciliation failed; migration rolled back')
                        report['tables'][table]={'rows':len(rows),'sha256':checksum}
                        identities=target.fetchall("SELECT column_name FROM information_schema.columns WHERE table_schema=current_schema() AND table_name=? AND is_identity='YES'",(table,))
                        for identity in identities:
                            column=identity['column_name']
                            sequence=target.fetchone('SELECT pg_get_serial_sequence(?,?) AS name',(table,column))['name']
                            largest=target.fetchone('SELECT MAX('+quote(column)+') AS value FROM '+quote(table))['value']
                            target.fetchone('SELECT setval(?,?,?) AS value',(sequence,max(1,largest or 0),bool(largest)))
                    for table in ('concepts','knowledge_chunks'):
                        target.execute('ALTER TABLE '+quote(table)+' ENABLE TRIGGER USER')
                report['verified']=True
                return report
            finally:
                target.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    if args.report.exists():
        parser.error('Choose a new report path; existing reports are not overwritten')
    report=migrate(args.source,os.getenv('OVAEL_DATABASE_URL'),apply=args.apply)
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print('Inventory/copy completed. Reconciliation report:',args.report)


if __name__=='__main__':
    main()
