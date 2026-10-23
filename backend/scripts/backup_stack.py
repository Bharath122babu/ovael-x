"""Encrypted, consistent snapshot of an explicitly named local Compose stack.

Stops its API/worker briefly, snapshots PostgreSQL and private files, then
restarts only the services that were running beforehand. Never deletes volumes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from datetime import datetime,timezone
from pathlib import Path

from adaptive_backend.backup_crypto import encrypt,read_key


def backup(project,env_file,output,key_file):
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,59}',project):
        raise ValueError('Invalid Compose project name')
    if output.exists():
        raise ValueError('Choose a new backup directory; existing backups are preserved')
    if key_file.resolve().is_relative_to(output.resolve()):
        raise ValueError('Keep the decryption key outside the backup directory')
    key=read_key(key_file)
    command=['docker','compose','--project-name',project,'--env-file',str(env_file)]
    running=subprocess.run(command+['ps','--status','running','--services'],capture_output=True,text=True,check=True).stdout.splitlines()
    if 'database' not in running:
        raise ValueError('The explicitly selected database is not running')
    restart=[name for name in ('api','worker') if name in running]
    output.mkdir(parents=True)
    manifest={'format':1,'project':project,'created_at':datetime.now(timezone.utc).isoformat(),'complete':False,'objects':{}}
    manifest_path=output/'manifest.json'
    try:
        if restart:
            subprocess.run(command+['stop',*restart],stdout=subprocess.DEVNULL,check=True,timeout=60)
        for name,args in [
            ('database.dump.enc',['exec','-T','database','pg_dump','-U','ovael','-d','ovael','-Fc','--lock-wait-timeout=30s']),
            ('private-files.tar.gz.enc',['run','--rm','--no-deps','--entrypoint','tar','api','-czf','-','-C','/data','.']),
        ]:
            with subprocess.Popen(command+args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as process:
                try:
                    with (output/name).open('xb') as destination:
                        encrypt(process.stdout,destination,key)
                    if process.wait(timeout=300):
                        raise RuntimeError('Snapshot command failed; this backup is incomplete')
                finally:
                    if process.poll() is None:
                        process.kill();process.wait(timeout=5)
            digest=hashlib.sha256()
            with (output/name).open('rb') as source:
                while chunk:=source.read(1024*1024):
                    digest.update(chunk)
            manifest['objects'][name]={'sha256':digest.hexdigest(),'bytes':(output/name).stat().st_size}
        manifest['complete']=True
    finally:
        manifest_path.write_text(json.dumps(manifest,indent=2),encoding='utf-8')
        if restart:
            subprocess.run(command+['start',*restart],stdout=subprocess.DEVNULL,check=True,timeout=60)
    return manifest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',required=True)
    parser.add_argument('--env-file',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--key-file',type=Path,required=True)
    args=parser.parse_args()
    backup(args.project,args.env_file,args.output,args.key_file)
    print('Encrypted backup complete:',args.output/'manifest.json')


if __name__=='__main__':
    main()
