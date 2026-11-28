# Bitcoin Core Developer source register

Pinned upstream archives (reproducible via `fetch-sources.sh` and verified against `checksums.sha256`; raw tarballs are gitignored and not committed to the repository):

- Bitcoin Core v31.1, `9be056a8a72b624dae9623b2f7bded92c2a21c91` (MIT): source, `doc/`, and release notes.
- BIPs, `3a10b5b5f0a7586df8928d580a3009744ebb2079`: pending per-file SPDX validation; quarantined in `BIP-RIGHTS.md` with no unapproved BIP text copied into the repository.
- Bitcoin Optech, `dde4704ac894fc59829b283e5e9c8c4b8e50dcec` (MIT site text).

`validate-sources.py` verifies every extracted English Optech newsletter against `optech-newsletters.sha256`, enforces the `BIP-RIGHTS.md` quarantine invariant, and checks `checksums.sha256` whenever pinned archives are present locally under `sources/`.

## Optech newsletter extraction

`extract-optech-newsletters.py` extracts the pinned MIT English (`/_posts/en/`) newsletter posts as individual source files, preserving each post's upstream frontmatter. Their per-file SHA-256 values are recorded in `optech-newsletters.sha256`.
