"""Detached Ed25519 signatures, trusted public key supplied outside the return."""
from pathlib import Path
import subprocess

def verify(path,key):
    signature=Path(str(path)+'.sig')
    if not all(p.is_file() and not p.is_symlink() for p in (path,key,signature)):
        raise ValueError('missing signature, key or signed original')
    if not subprocess.check_output(['openssl','pkey','-pubin','-in',key,'-text','-noout']).startswith(b'ED25519'):
        raise ValueError('need Ed25519 verification key')
    p=subprocess.run(['openssl','pkeyutl','-verify','-pubin','-inkey',key,'-rawin',
        '-in',path,'-sigfile',signature],capture_output=True)
    if p.returncode:raise ValueError('signature verification failed')
