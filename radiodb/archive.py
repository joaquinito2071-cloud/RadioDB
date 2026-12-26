"""Authenticated password-encrypted tar.gz snapshots, split at 100 decimal MB."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from .parts import PART_BYTES
KINDS=("manual","providers","blacklist")

def password():
    value=os.environ.get("RADIODB_DB_PASSWORD","")
    if len(value)<20 or "\n" in value or "\r" in value:
        raise SystemExit("Set RADIODB_DB_PASSWORD to a strong single-line secret (20+ characters).")
    return (value+"\n").encode()

def encrypt_file(src,dst,decrypt=False):
    """RadioDB v1 envelope: magic, salt, nonce, AES-GCM ciphertext, tag."""
    secret=password().rstrip(b"\n")
    with src.open("rb") as inp, dst.open("wb") as out:
        if decrypt:
            header=inp.read(32)
            if len(header)!=32 or not header.startswith(b"RDB1"): raise ValueError("Invalid archive header")
            remaining=src.stat().st_size-32-16
            if remaining<0: raise ValueError("Incomplete encrypted archive")
            inp.seek(-16,2); tag=inp.read(16); inp.seek(32)
        else:
            header=b"RDB1"+os.urandom(16)+os.urandom(12)
            out.write(header)
            remaining=src.stat().st_size
        key=Scrypt(salt=header[4:20],length=32,n=2**17,r=8,p=1).derive(secret)
        mode=modes.GCM(header[20:32],tag) if decrypt else modes.GCM(header[20:32])
        cipher=Cipher(algorithms.AES(key),mode)
        ctx=cipher.decryptor() if decrypt else cipher.encryptor()
        ctx.authenticate_additional_data(header)
        while remaining:
            block=inp.read(min(1024*1024,remaining))
            if not block: raise ValueError("Archive truncated")
            remaining-=len(block)
            out.write(ctx.update(block))
        out.write(ctx.finalize())
        if not decrypt: out.write(ctx.tag)

def seal(data,folder,kind,part_bytes=PART_BYTES):
    folder.mkdir(parents=True,exist_ok=True)
    for old in folder.glob(kind+".tar.gz.enc*"): old.unlink()
    with tempfile.TemporaryDirectory() as temp:
        temp=Path(temp); tar=temp/"archive.tar.gz"; encrypted=temp/"archive.enc"
        raw=json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()
        with tarfile.open(tar,"w:gz") as t:
            i=tarfile.TarInfo(kind+".json"); i.size=len(raw); i.mode=0o600
            t.addfile(i,io.BytesIO(raw))
        encrypt_file(tar,encrypted)
        base=kind+".tar.gz.enc"; count=(encrypted.stat().st_size+part_bytes-1)//part_bytes
        pieces=[]
        with encrypted.open("rb") as f:
            for i in range(count):
                chunk=f.read(part_bytes)
                name=base if count==1 else f"{base}.part{i+1:04d}"
                (folder/name).write_bytes(chunk)
                pieces.append({"file":name,"bytes":len(chunk),"sha256":hashlib.sha256(chunk).hexdigest()})
        (folder/(base+".manifest.json")).write_text(json.dumps({"format":"tar.gz+RadioDB v1 AES-256-GCM/scrypt","parts":pieces},indent=2)+"\n")

def unseal(folder,kind):
    base=kind+".tar.gz.enc"; manifest=folder/(base+".manifest.json")
    if not manifest.exists():
        raise ValueError(f"Missing encrypted {kind} manifest")
    data=json.loads(manifest.read_text())
    with tempfile.TemporaryDirectory() as temp:
        temp=Path(temp); encrypted=temp/"archive.enc"; tar=temp/"archive.tar.gz"
        pieces=data["parts"]
        if not pieces: raise ValueError("Empty archive manifest")
        with encrypted.open("wb") as target:
            for i,part in enumerate(pieces,1):
                expected=base if len(pieces)==1 else f"{base}.part{i:04d}"
                if part["file"]!=expected: raise ValueError("Unexpected archive filename")
                raw=(folder/expected).read_bytes()
                if len(raw)!=part["bytes"] or hashlib.sha256(raw).hexdigest()!=part["sha256"]: raise ValueError("Archive part checksum mismatch")
                target.write(raw)
        encrypt_file(encrypted,tar,True)
        with tarfile.open(tar,"r:gz") as t:
            member=t.getmember(kind+".json")
            if not member.isfile() or member.size>512_000_000: raise ValueError("Invalid archive member")
            return json.load(t.extractfile(member))

def main():
    action,src,dst=sys.argv[1:]
    src,dst=Path(src),Path(dst)
    password()
    dst.mkdir(parents=True,exist_ok=True)
    legacy=action=="restore" and src.exists() and not (src/"schema.json").exists() and not any(src.glob("blacklist.tar.gz.enc*"))
    if action=="restore" and (src/"schema.json").exists():
        if json.loads((src/"schema.json").read_text())!={"version":2,"kinds":list(KINDS)}: raise ValueError("Unexpected internal snapshot schema")
    for kind in KINDS:
        if action=="seal": seal(json.loads((src/(kind+".json")).read_text()),dst,kind)
        elif action=="restore":
            if src.exists() and not (legacy and kind=="blacklist"): data=unseal(src,kind)
            else: data=[] if kind in ("manual","blacklist") else {"radio_browser":[],"tunein":[],"crawl":{}}
            path=dst/(kind+".json"); path.write_text(json.dumps(data,ensure_ascii=False)); path.chmod(0o600)
        else: raise SystemExit("Use seal or restore.")
    if action=="seal": (dst/"schema.json").write_text(json.dumps({"version":2,"kinds":list(KINDS)})+"\n")
if __name__=="__main__": main()
