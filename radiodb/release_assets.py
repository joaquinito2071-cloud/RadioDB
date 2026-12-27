"""Strict manifest for Windows and Linux release distributions."""
import argparse
import hashlib
from pathlib import Path
import re

from .parts import PART_BYTES


def expected_assets(version):
    if not re.fullmatch(r"0\.1\.[1-9][0-9]*", version):
        raise ValueError("Invalid RadioDB release version")
    base = f"radiodb-{version}"
    names = {
        f"{base}-py3-none-any.whl",
        f"{base}.tar.gz",
        f"{base}-windows-x64.exe",
        f"{base}-windows-x64.zip",
        f"{base}-alpine-noarch.apk",
    }
    for arch in ("x64", "arm64"):
        for extension in ("deb", "rpm", "pkg.tar.zst", "tar.gz"):
            names.add(f"{base}-linux-{arch}.{extension}")
    return sorted(names)


def write_checksums(directory, version):
    """Reject missing, unexpected, oversized, empty or non-regular assets."""
    directory = Path(directory)
    expected = expected_assets(version)
    manifest = directory / "SHA256SUMS"
    actual = {p.name for p in directory.iterdir() if p.name != manifest.name}
    missing = set(expected) - actual
    unexpected = actual - set(expected)
    if missing or unexpected:
        raise ValueError(f"Incorrect release assets. Missing: {sorted(missing)}; unexpected: {sorted(unexpected)}")
    if manifest.is_symlink() or (manifest.exists() and not manifest.is_file()):
        raise ValueError("Invalid checksum manifest path")
    entries = []
    for name in expected:
        path = directory / name
        if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= PART_BYTES:
            raise ValueError(f"Invalid release asset: {name}")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        entries.append(f"{digest}  {name}\n")
    manifest.write_text("".join(entries), encoding="utf-8", newline="\n")
    print(f"Verified {len(expected)} Windows, Linux and Python distributions.")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("version")
    args = parser.parse_args()
    write_checksums(args.directory, args.version)


if __name__ == "__main__":
    main()
