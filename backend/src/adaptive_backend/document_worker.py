"""Trusted parsing subprocess. Receives configuration through a private pipe."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def main():
    # NumPy/OpenBLAS is imported by pytesseract. Its host-sized thread pool can
    # exhaust the parser's address-space limit before a single page is read.
    # Keep native CPU parallelism bounded inside this trusted parser process.
    for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_THREAD_LIMIT'):
        os.environ[name] = '1'
    if os.name!='nt':
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
        resource.setrlimit(resource.RLIMIT_CPU,(120,120))
        resource.setrlimit(resource.RLIMIT_FSIZE,(256*1024**2,256*1024**2))
    from .app import Services
    from .config import Settings
    payload=json.loads(sys.stdin.read(32000))
    values=payload['settings']
    for name in ('db_path','storage_dir','memory_dir','harness_recipe_path','harness_library_dir'):
        if values.get(name) is not None:
            values[name]=Path(values[name])
    services=Services(Settings(**values))
    try:
        if payload.get('job'):
            services.documents.publication_guard = lambda: services.work.active(payload['job'])
        result=services.documents._native_extract(payload['user_id'],payload['document_id'],auto_route=payload['auto_route'])
        services.jobs.update(payload['user_id'],payload['legacy_job_id'],status='succeeded',progress=1.0,result=result)
    finally:
        services.db.close()


if __name__=='__main__':
    main()
