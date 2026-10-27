"""Small durable queue: claim leases, fencing tokens, and bounded recovery."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from time import time
from uuid import uuid4


def now():
    return datetime.now(timezone.utc).isoformat()


class DurableWork:
    KINDS = frozenset({"memory.refresh", "memory.purge", "agent.run", "document.ingest"})

    def __init__(self, db):
        self.db = db

    def enqueue(self, *, user_id, subject_id, course_id=None, kind, key, payload=None):
        if kind not in self.KINDS or not key or len(key) > 256:
            raise ValueError("Invalid durable job contract")
        payload = payload or {}
        encoded = self.db.dumps(payload)
        if len(encoded.encode()) > 16000:
            raise ValueError("Job payload exceeds limit")
        # Same key with different work is a conflict, never an accidental replay.
        job_id = hashlib.sha256(f"{user_id}:{kind}:{key}".encode()).hexdigest()
        with self.db.transaction():
            if self.db.dialect=='postgresql':
                self.db.fetchone('SELECT pg_advisory_xact_lock(?) AS locked',(726092,))
            existing=self.db.fetchone('SELECT * FROM durable_jobs WHERE job_id=?',(job_id,))
            if not existing and kind in {'agent.run','document.ingest'}:
                pending=self.db.fetchone("SELECT COUNT(*) AS n FROM durable_jobs WHERE user_id=? AND status IN ('queued','running')",(user_id,))['n']
                total=self.db.fetchone("SELECT COUNT(*) AS n FROM durable_jobs WHERE status IN ('queued','running')")['n']
                if pending>=100 or total>=1000:
                    raise ValueError('The work queue is full. Retry later.')
            self.db.execute("""INSERT INTO durable_jobs(job_id,user_id,subject_id,course_id,kind,idempotency_key,
                payload_json,available_at,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(user_id,kind,idempotency_key) DO NOTHING""",
                (job_id,user_id,subject_id,course_id or '',kind,key,encoded,time(),now(),now()))
            row = self.db.fetchone("SELECT * FROM durable_jobs WHERE job_id=?", (job_id,))
            if (row['subject_id'],row['course_id'],row['payload_json']) != (subject_id,course_id or '',encoded):
                raise ValueError("Idempotency key belongs to a different operation")
        return dict(row)

    def claim(self, *, kinds=None, lease_seconds=120):
        kinds = tuple(sorted(kinds or self.KINDS))
        if not kinds or not set(kinds) <= self.KINDS or not 1 <= lease_seconds <= 300:
            raise ValueError("Invalid claim policy")
        epoch = time()
        with self.db.coordination_lock("durable-job-claim"), self.db.transaction():
            self.db.execute("""UPDATE durable_jobs SET status='failed',error_code='retry_exhausted',updated_at=?
                WHERE status='running' AND lease_until<? AND attempts>=2""", (now(),epoch))
            active=self.db.fetchone("SELECT COUNT(*) AS n FROM durable_jobs WHERE status='running' AND lease_until>=?",(epoch,))['n']
            if active>=2:
                return None
            suffix = " FOR UPDATE SKIP LOCKED" if self.db.dialect == 'postgresql' else ''
            row = self.db.fetchone(f"""SELECT * FROM durable_jobs WHERE kind IN ({','.join('?' for _ in kinds)})
                AND attempts<2 AND available_at<=? AND
                (status='queued' OR (status='running' AND lease_until<?))
                ORDER BY available_at,job_id LIMIT 1{suffix}""", (*kinds,epoch,epoch))
            if not row:
                return None
            token = uuid4().hex
            self.db.execute("""UPDATE durable_jobs SET status='running',attempts=attempts+1,
                lease_token=?,lease_until=?,updated_at=? WHERE job_id=?""", (token,epoch+lease_seconds,now(),row['job_id']))
            return dict(self.db.fetchone("SELECT * FROM durable_jobs WHERE job_id=?", (row['job_id'],)))

    def active(self, job):
        row = self.db.fetchone("SELECT status,lease_token,lease_until FROM durable_jobs WHERE job_id=?", (job['job_id'],))
        return bool(row and row['status']=='running' and row['lease_token']==job['lease_token'] and row['lease_until']>=time())

    def finish(self, job, *, result=None, error_code=None, retry=False):
        if error_code and (not error_code.replace('_','').isalnum() or len(error_code)>60):
            raise ValueError("Use a sanitized error code")
        status = 'queued' if retry and job['attempts']<2 else ('failed' if error_code else 'succeeded')
        return self.db.execute("""UPDATE durable_jobs SET status=?,result_json=?,error_code=?,available_at=?,
            lease_token=NULL,lease_until=NULL,updated_at=? WHERE job_id=? AND status='running'
            AND lease_token=? AND lease_until>=?""",
            (status,self.db.dumps(result or {}),error_code,time()+2,now(),job['job_id'],job['lease_token'],time())) == 1

    def cancel(self, *, user_id, job_id):
        return self.db.execute("""UPDATE durable_jobs SET status='cancelled',lease_token=NULL,lease_until=NULL,updated_at=?
            WHERE job_id=? AND user_id=? AND status IN ('queued','running')""",(now(),job_id,user_id))==1

    def get(self, *, user_id, job_id):
        row = self.db.fetchone("""SELECT job_id,subject_id,course_id,kind,status,attempts,error_code,
            result_json,created_at,updated_at FROM durable_jobs WHERE job_id=? AND user_id=?""",(job_id,user_id))
        if not row:
            raise ValueError("Unknown job")
        out = dict(row)
        out['result'] = self.db.loads(out.pop('result_json'),{})
        return out
