"""Small authenticated operations surface; no prompts, identities or secrets."""
from __future__ import annotations

import hashlib
from time import time


def admit_request(db,peer,group,*,limit=120,window_seconds=60):
    bucket=int(time())//window_seconds
    key=hashlib.sha256(f'{peer}:{group}:{bucket}'.encode()).hexdigest()
    with db.transaction():
        db.execute('INSERT INTO api_rate_windows(window_id,expires_at) VALUES(?,?) ON CONFLICT(window_id) DO NOTHING',
                   (key,(bucket+1)*window_seconds))
        allowed=db.execute('UPDATE api_rate_windows SET requests=requests+1 WHERE window_id=? AND requests<?',(key,limit))==1
        db.execute('DELETE FROM api_rate_windows WHERE expires_at<?',(time()-3600,))
        return allowed


def readiness(s):
    s.db.fetchone('SELECT 1 AS ready')
    worker_required=s.settings.production or s.settings.background_documents
    latest=s.db.fetchone('SELECT MAX(seen_at) AS latest FROM worker_heartbeats')['latest']
    worker_ready=bool(latest and latest>time()-180)
    return {'ready':not worker_required or worker_ready,'database':True,
            'worker':worker_ready,'worker_required':worker_required}


def metrics(s):
    jobs=[dict(r) for r in s.db.fetchall('SELECT status,COUNT(*) AS count FROM durable_jobs GROUP BY status')]
    budgets=s.db.fetchone('SELECT COUNT(*) AS roots,COALESCE(SUM(reserved_cost_micros),0) AS reserved_cost_micros FROM inference_roots')
    failures=s.db.fetchone("SELECT COUNT(*) AS count FROM agent_tasks WHERE status='failed'")['count']
    return {'jobs':jobs,'inference':dict(budgets),'failed_specialists':failures,
            'readiness':readiness(s)}
