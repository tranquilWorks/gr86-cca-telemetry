"""Build a complete, case-insensitive inventory of the recorder directory."""
import hashlib,json,re

def check(ok, message):
    if not ok:
        raise ValueError(message)

def manifest(directory):
    check(directory.is_dir() and not directory.is_symlink(),'Invalid recording directory')
    files={}
    seen=set()
    groups={}
    for item in sorted(directory.iterdir()):
        key=item.name.upper()
        rec=re.fullmatch(r'([0-9A-F]{8})\.(GR1|[0-9A-F]{3})',key)
        if not rec:
            check(not key.endswith('.GR1') and not re.match(r'^[0-9A-F]{8}\.',key),'Malformed recording inventory')
            continue
        check(not item.is_symlink() and item.is_file(),'Recording must be a regular file')
        st=item.stat()
        identity=(st.st_dev,st.st_ino)
        check(identity not in seen and key not in files,'Duplicate recording inventory')
        check(st.st_size>0,'Empty recording inventory entry')
        seen.add(identity)
        stem,ext=rec.groups()
        check(ext!='000','Invalid segment zero')
        groups.setdefault(stem,set()).add(0 if ext=='GR1' else int(ext,16))
        with item.open('rb') as stream:
            digest=hashlib.file_digest(stream,'sha256').hexdigest()
        files[key]=dict(bytes=st.st_size,sha256=digest)
    for group in groups.values():
        check(len(group)==max(group)+1,'Orphan or skipped recording segment in inventory')
    return files

def inventory(before,after,created):
    first,last=manifest(before),manifest(after)
    expected={p.stem.upper() for p in created}
    check(all(p.parent.resolve()==after.resolve() and p.suffix.upper()=='.GR1' for p in created),'Wrong recording directory')
    check(not any(key[:8] in expected for key in first),'Recovered recording existed before stimulus')
    check(all(last.get(k)==v for k,v in first.items()),'Previously closed recording changed')
    check({k[:8] for k in last.keys()-first.keys()}==expected,'Unexpected recording family inventory')
    return dict(before=first,after=last,created=sorted(expected))

def bind(receipt):
    return hashlib.sha256(json.dumps(receipt,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
