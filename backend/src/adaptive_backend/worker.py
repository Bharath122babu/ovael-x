"""Run the durable worker: python -m adaptive_backend.worker [--once|--drain]."""
from __future__ import annotations

import argparse
import logging
import signal
from threading import Event

from .access import ScopeDenied
from .markdown_memory import MemoryConflict


class Worker:
    def __init__(self,services):
        self.services=services
        from uuid import uuid4
        self.worker_id=uuid4().hex

    def run_once(self):
        s=self.services
        from time import time
        s.db.execute("INSERT INTO worker_heartbeats(worker_id,seen_at) VALUES(?,?) ON CONFLICT(worker_id) DO UPDATE SET seen_at=excluded.seen_at",(self.worker_id,time()))
        job=s.work.claim(kinds={'memory.refresh','memory.purge','agent.run','document.ingest'},
                         lease_seconds=min(300,s.settings.background_timeout_seconds+10))
        if job is None:
            return False
        try:
            if job['kind']=='document.ingest':
                result=self.document(job)
            elif job['kind']=='memory.refresh':
                result=s.markdown.refresh(job)
            elif job['kind']=='memory.purge':
                result=s.markdown.purge(job)
            else:
                result=s.harness.runtime.work(job)
            s.work.finish(job,result=result)
        except (ScopeDenied,MemoryConflict):
            s.work.finish(job,error_code='scope_changed')
        except ValueError:
            s.work.finish(job,error_code='invalid_artifact')
        except Exception:
            logging.getLogger(__name__).error('Durable operation failed; job_id=%s kind=%s',job['job_id'],job['kind'])
            s.work.finish(job,error_code='operation_failed',retry=True)
        return True


    def document(self,job):
        from dataclasses import asdict
        import json
        import os
        import signal
        import subprocess
        import sys
        from time import monotonic, sleep
        s=self.services
        payload=s.db.loads(job['payload_json'],{})
        record=s.documents.get(job['user_id'],payload['document_id'])
        if record.get('course_id'):
            from .access import require_scope
            scope=s.db.fetchone('SELECT subject_id FROM courses WHERE course_id=?',(record['course_id'],))
            if not scope:
                raise ScopeDenied('The source course was removed')
            require_scope(s.db,job['user_id'],scope['subject_id'],record['course_id'])
        s.jobs.update(job['user_id'],payload['legacy_job_id'],status='running',progress=.1,increment_attempt=True)
        data={'settings':asdict(s.settings),'user_id':job['user_id'],'job':dict(job),**payload}
        flags={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {'start_new_session':True}
        process=subprocess.Popen([sys.executable,'-m','adaptive_backend.document_worker'],stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**flags)
        try:
            process.stdin.write(json.dumps(data,default=str).encode());process.stdin.close()
            until=monotonic()+s.settings.background_timeout_seconds
            while process.poll() is None:
                if monotonic()>=until or not s.work.active(job):
                    raise TimeoutError('Document operation was cancelled or exceeded its deadline')
                sleep(.2)
            if process.returncode:
                raise ValueError('The document parser could not complete')
            return {'document_id':payload['document_id'],'status':s.documents.get(job['user_id'],payload['document_id'])['status']}
        except (ValueError,TimeoutError):
            s.db.execute("UPDATE jobs SET status='failed',error_message='Processing could not complete. Please retry.' WHERE job_id=? AND owner_user_id=? AND status IN ('queued','running')",(payload['legacy_job_id'],job['user_id']))
            s.db.execute("UPDATE documents SET status='failed_retryable',error_message='Processing could not complete. Please retry.' WHERE document_id=? AND owner_user_id=?",(payload['document_id'],job['user_id']))
            raise
        finally:
            if process.poll() is None:
                if os.name=='nt':
                    subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True)
                else:
                    os.killpg(process.pid,signal.SIGKILL)
                process.wait(timeout=5)


def main():
    from .app import Services
    from .config import Settings
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once',action='store_true')
    parser.add_argument('--drain',action='store_true')
    parser.add_argument('--max-jobs',type=int,default=100)
    args=parser.parse_args()
    services=Services(Settings.from_env())
    worker=Worker(services)
    stop=Event()
    for kind in (signal.SIGINT,signal.SIGTERM):
        signal.signal(kind,lambda *_:stop.set())
    count=0
    try:
        while not stop.is_set():
            worked=worker.run_once()
            count+=int(worked)
            if args.once or (args.drain and (not worked or count>=args.max_jobs)):
                break
            if not worked:
                stop.wait(1)
        services.markdown.collect_orphans()
    finally:
        services.db.close()


if __name__=='__main__':
    main()
