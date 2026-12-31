"""Verify release files against MANIFEST.sha256. Does not prove publisher identity."""
import hashlib,re
from pathlib import Path,PurePosixPath

def verify(root):
    root=Path(root).resolve()
    manifest=root/"MANIFEST.sha256"
    seen=set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        digest,sep,name=line.partition("  ")
        p=PurePosixPath(name)
        if not sep or not re.fullmatch(r"[0-9a-f]{64}",digest) or not name or p.is_absolute() or "\\" in name or ":" in name or ".." in p.parts or str(p)!=name or name in seen:
            raise ValueError("Invalid manifest entry")
        target=root.joinpath(*p.parts)
        if not target.is_file() or not target.resolve().is_relative_to(root):
            raise ValueError("Missing/unsafe file: "+name)
        if hashlib.sha256(target.read_bytes()).hexdigest()!=digest:
            raise ValueError("Hash mismatch: "+name)
        seen.add(name)
    if not seen or not {"LICENSE","insight_app.py","requirements.txt"}.issubset(seen):
        raise ValueError("Incomplete manifest")
    return len(seen)

if __name__=="__main__":
    print("RELEASE FILES VERIFIED:",verify(Path(__file__).resolve().parents[1]))
