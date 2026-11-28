#!/usr/bin/env python3
import hashlib
import pathlib
import tarfile

root = pathlib.Path(__file__).resolve().parent

optech_manifest = root / "optech-newsletters.sha256"
assert optech_manifest.exists(), "missing optech-newsletters.sha256"
optech_lines = [line for line in optech_manifest.read_text().splitlines() if line.strip()]
assert optech_lines, "empty optech-newsletters.sha256"
seen = set()
for line in optech_lines:
    digest, rel = line.split(maxsplit=1)
    assert rel not in seen, f"duplicate checksum entry: {rel}"
    seen.add(rel)
    target = root / rel
    assert target.exists(), f"missing extracted file: {rel}"
    assert hashlib.sha256(target.read_bytes()).hexdigest() == digest, f"checksum mismatch: {rel}"

actual = {
    f"optech-newsletters/{p.name}"
    for p in (root / "optech-newsletters").glob("*.md")
}
assert actual == seen, f"manifest/directory mismatch: extra={len(actual - seen)} missing={len(seen - actual)}"

bip_rights = root / "BIP-RIGHTS.md"
assert bip_rights.exists(), "missing per-file BIP rights manifest"
assert "reference-only" in bip_rights.read_text(), "manifest must quarantine unresolved BIPs"

# When pinned upstream archives are fetched locally via fetch-sources.sh, verify them too.
sources_dir = root / "sources"
if sources_dir.exists() and any(sources_dir.glob("*.tar.gz")):
    for line in (root / "checksums.sha256").read_text().splitlines():
        if not line.strip():
            continue
        digest, rel = line.split(maxsplit=1)
        assert hashlib.sha256((root / rel).read_bytes()).hexdigest() == digest, f"archive checksum mismatch: {rel}"
    bips_archive = sources_dir / "bips-3a10b5b5.tar.gz"
    if bips_archive.exists():
        with tarfile.open(bips_archive) as archive:
            bips = [m for m in archive.getmembers() if "/bip-" in m.name and m.name.endswith(".mediawiki")]
            assert bips, "no BIP sources"

print(f"Bitcoin Core Developer corpus: PASS ({len(optech_lines)} English Optech newsletters verified)")
