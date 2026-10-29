"""Run an isolated, clearly synthetic frontend demo. Existing databases are never reset."""
from __future__ import annotations
import argparse
import os
import secrets
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))

PASSWORD="OVAEL-demo-2026!"
ROOT=Path(__file__).resolve().parents[1]
# File-based loaders do not add this script directory to the import path.
sys.path.insert(0, str(ROOT / "scripts"))

from seed_current_demo import seed_demo


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--db',type=Path,default=ROOT/'runtime'/'frontend-current-v2.db');parser.add_argument('--seed-only',action='store_true');parser.add_argument('--live-models',action='store_true',help='Use configured model services; default demo is offline');args=parser.parse_args()
    seed_demo(args.db)
    print('Synthetic frontend demo: Bharat / '+PASSWORD)
    if args.seed_only:return
    os.environ['ADAPTIVE_DB_PATH']=str(args.db.resolve());os.environ['OVAEL_STORAGE_DIR']=str(args.db.resolve().parent/(args.db.stem+'-uploads'));os.environ['OVAEL_AUTH_REQUIRED']='true';os.environ.setdefault('OVAEL_AUTH_SECRET',secrets.token_urlsafe(48));os.environ['OVAEL_MEMORY_MODE']='server'
    os.environ.setdefault('OVAEL_PUBLIC_BASE_URL', 'http://127.0.0.1:5173')
    if not args.live_models:
        for name in ['ADAPTIVE_TUTOR_URL','ADAPTIVE_LOCAL_MODEL_URL','ADAPTIVE_SUPERVISOR_URL','OVAEL_MIMO_BASE_URL','OVAEL_MIMO_API_KEY','ADAPTIVE_STT_URL','ADAPTIVE_TTS_URL','ADAPTIVE_WHISPER_CPP_BIN','ADAPTIVE_WHISPER_CPP_MODEL']:
            os.environ[name]=''
        for name in ['OPENROUTER_API_KEY','ADAPTIVE_VISION_URL','OPENROUTER_VISION_MODEL']:
            os.environ[name]=''
    import uvicorn
    uvicorn.run('adaptive_backend.app:create_app',factory=True,host='127.0.0.1',port=8000)
if __name__=='__main__':main()
