"""Streaming authenticated encryption for operational snapshots (AES-256-GCM)."""
from __future__ import annotations

import argparse
import base64
import os
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

MAGIC=b'OVAELBKP1'


def read_key(path):
    key=base64.urlsafe_b64decode(Path(path).read_bytes().strip())
    if len(key)!=32:
        raise ValueError('Backup key must decode to exactly 32 bytes')
    return key


def encrypt(source,destination,key):
    nonce=os.urandom(12)
    cipher=Cipher(algorithms.AES(key),modes.GCM(nonce)).encryptor()
    cipher.authenticate_additional_data(MAGIC)
    destination.write(MAGIC+nonce)
    while chunk:=source.read(1024*1024):
        destination.write(cipher.update(chunk))
    destination.write(cipher.finalize()+cipher.tag)


def decrypt(source,destination,key):
    if source.read(len(MAGIC))!=MAGIC:
        raise ValueError('Not an OVAEL encrypted snapshot')
    nonce=source.read(12)
    start=source.tell();source.seek(0,2);end=source.tell()-16
    if end<start:
        raise ValueError('Truncated encrypted snapshot')
    source.seek(end);tag=source.read(16);source.seek(start)
    cipher=Cipher(algorithms.AES(key),modes.GCM(nonce,tag)).decryptor()
    cipher.authenticate_additional_data(MAGIC)
    remaining=end-start
    while remaining:
        chunk=source.read(min(1024*1024,remaining))
        if not chunk:
            raise ValueError('Truncated encrypted snapshot')
        destination.write(cipher.update(chunk));remaining-=len(chunk)
    destination.write(cipher.finalize())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=['encrypt','decrypt'])
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--key-file',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():
        parser.error('The destination already exists; choose a new path')
    try:
        with args.input.open('rb') as source,args.output.open('xb') as destination:
            (encrypt if args.operation=='encrypt' else decrypt)(source,destination,read_key(args.key_file))
    except BaseException:
        args.output.unlink(missing_ok=True)
        raise


if __name__=='__main__':
    main()
