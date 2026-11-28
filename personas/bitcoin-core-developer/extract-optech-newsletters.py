#!/usr/bin/env python3
import hashlib
import tarfile
from pathlib import Path

root = Path(__file__).resolve().parent
archive = root / "sources" / "optech-dde4704a.tar.gz"
out = root / "optech-newsletters"
out.mkdir(exist_ok=True)

rows = []
seen = set()
with tarfile.open(archive) as tar:
    for member in sorted(tar.getmembers(), key=lambda m: m.name):
        if "/_posts/en/" not in member.name or "newsletter" not in member.name or not member.name.endswith(".md"):
            continue
        f = tar.extractfile(member)
        if f is None:
            continue
        body = f.read()
        name = member.name.rsplit("/", 1)[-1]
        if name in seen:
            raise RuntimeError(f"duplicate filename in /_posts/en/: {name}")
        seen.add(name)
        (out / name).write_bytes(body)
        rows.append((name, hashlib.sha256(body).hexdigest()))

(root / "optech-newsletters.sha256").write_text(
    "".join(f"{d}  optech-newsletters/{n}\n" for n, d in sorted(rows))
)
print(len(rows))
