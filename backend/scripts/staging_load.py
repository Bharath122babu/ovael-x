"""Synthetic loopback-only learner concurrency smoke/soak; no live model calls.

Accounts file: JSON list of disposable {username,password} accounts that have
explicit test personalization enabled. This script will create learning data.
"""
from __future__ import annotations

import argparse
import json
import statistics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic,sleep
from urllib.parse import urlsplit
from uuid import uuid4

import httpx


def run(base,accounts,duration,*,self_signed=False):
    parsed=urlsplit(base)
    if parsed.hostname not in {'localhost','127.0.0.1','::1'} or parsed.username:
        raise ValueError('Use an explicitly disposable loopback staging stack')
    def learner(account):
        latencies=[];errors=[];graded=False;abstained=False;replayed=False
        with httpx.Client(base_url=base,verify=not self_signed,timeout=45) as client:
            def request(method,path,**kwargs):
                started=monotonic()
                try:
                    response=client.request(method,path,**kwargs)
                except httpx.RequestError:
                    latencies.append(monotonic()-started)
                    errors.append({'path':path.split('?')[0],'status':'transport_error'})
                    return None
                latencies.append(monotonic()-started)
                if response.status_code>=400:
                    errors.append({'path':path.split('?')[0],'status':response.status_code})
                    return None
                return response.json()
            login=request('POST','/v1/auth/login',json=account)
            if not login:
                return latencies,errors,graded,abstained,replayed
            client.headers['Authorization']='Bearer '+login['access_token']
            session=request('POST','/v1/learning/sessions',json={'subject_id':'BIO','concept_id':'bio_golgi','mode':'practice'})
            if not session:
                return latencies,errors,graded,abstained,replayed
            path='/v1/learning/sessions/'+session['teaching_session_id']+'/turns'
            headers={'Idempotency-Key':'load-'+uuid4().hex}
            answer={'response':'It modifies, sorts and packages proteins.'}
            first=request('POST',path,headers=headers,json=answer)
            second=request('POST',path,headers=headers,json=answer)
            graded=bool(first and first.get('evidence',{}).get('score') is not None)
            evaluation=(first or {}).get('evidence',{}).get('evaluation') or {}
            abstained=bool(first and evaluation.get('status')=='needs_review'
                and evaluation.get('score') is None and evaluation.get('needs_review_reason'))
            replayed=bool(first and second and second.get('idempotent_replay') and second['move']==first['move'])
            until=monotonic()+duration
            while monotonic()<until:
                request('GET','/v1/memory/documents?subject_id=BIO')
                request('GET','/v1/learning/sessions/'+session['teaching_session_id'])
                sleep(.8)
        return latencies,errors,graded,abstained,replayed
    started=monotonic()
    with ThreadPoolExecutor(max_workers=len(accounts)) as pool:
        outcomes=list(pool.map(learner,accounts))
    latencies=sorted(value for outcome in outcomes for value in outcome[0])
    errors=[value for outcome in outcomes for value in outcome[1]]
    return {'kind':'soak' if duration>=3600 else 'smoke','concurrent_learners':len(accounts),
        'requested_duration_seconds':duration,'elapsed_seconds':round(monotonic()-started,2),
        'requests':len(latencies),'http_errors':len(errors),'error_samples':errors[:10],
        'graded_learners':sum(outcome[2] for outcome in outcomes),
        'safe_abstentions':sum(outcome[3] for outcome in outcomes),
        'idempotent_replays':sum(outcome[4] for outcome in outcomes),
        'p50_seconds':round(statistics.median(latencies),3) if latencies else None,
        'p95_seconds':round(latencies[min(len(latencies)-1,int(len(latencies)*.95))],3) if latencies else None}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url',required=True)
    parser.add_argument('--accounts-file',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--duration',type=int,default=30)
    parser.add_argument('--local-self-signed',action='store_true')
    args=parser.parse_args()
    accounts=json.loads(args.accounts_file.read_text())
    if not 1<=len(accounts)<=25 or not 1<=args.duration<=7200:
        parser.error('Use 1–25 disposable accounts and a bounded duration')
    report=run(args.base_url,accounts,args.duration,self_signed=args.local_self_signed)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))
    if report['http_errors'] or report['graded_learners']+report['safe_abstentions']!=len(accounts) or report['idempotent_replays']!=len(accounts):
        raise SystemExit(1)


if __name__=='__main__':
    main()
