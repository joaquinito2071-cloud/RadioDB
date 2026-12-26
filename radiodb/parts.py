"""Byte-exact public file splitting and verified reassembly."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

PART_BYTES = 100_000_000  # 100 decimal MB, below GitHub's 100 MiB blob limit.
BUFFER_BYTES = 1024 * 1024
FORMAT = "radiodb-split-v1"


def manifest_path(path):
    path = Path(path)
    return path.with_name(path.name + ".manifest.json")


def part_name(name, index):
    return f"{name}.part{index:04d}"


def _remove_old_parts(path):
    """Clean artifacts for this exact filename, not its compressed counterpart."""
    for old in path.parent.glob(path.name + ".part*"):
        suffix = old.name[len(path.name + ".part"):]
        if len(suffix) >= 4 and suffix.isascii() and suffix.isdigit():
            old.unlink()
    manifest_path(path).unlink(missing_ok=True)


def split_file(path, part_bytes=PART_BYTES):
    """Return a manifest Path when split; retain the normal name at or below limit.

    The original is removed only after every part and manifest were generated.
    Each part is a consecutive byte range of the original, not an independent file.
    """
    path = Path(path)
    if not isinstance(part_bytes, int) or not 1 <= part_bytes <= PART_BYTES:
        raise ValueError("Invalid part size")
    total = path.stat().st_size
    if total <= part_bytes:
        _remove_old_parts(path)
        return None

    whole = hashlib.sha256()
    parts = []
    with tempfile.TemporaryDirectory(dir=path.parent) as tempdir:
        temp = Path(tempdir)
        with path.open("rb") as src:
            remaining = total
            index = 1
            while remaining:
                size = min(remaining, part_bytes)
                name = part_name(path.name, index)
                digest = hashlib.sha256()
                with (temp / name).open("wb") as target:
                    left = size
                    while left:
                        block = src.read(min(left, BUFFER_BYTES))
                        if not block:
                            raise ValueError("Source file changed during splitting")
                        target.write(block)
                        whole.update(block)
                        digest.update(block)
                        left -= len(block)
                parts.append({"file": name, "bytes": size, "sha256": digest.hexdigest()})
                remaining -= size
                index += 1
            if src.read(1):
                raise ValueError("Source file changed during splitting")
        manifest = manifest_path(path)
        metadata = {"format": FORMAT, "file": path.name, "bytes": total,
                    "part_bytes": part_bytes, "sha256": whole.hexdigest(),
                    "parts": parts}
        (temp / manifest.name).write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        _remove_old_parts(path)
        for part in parts:
            os.replace(temp / part["file"], path.parent / part["file"])
        os.replace(temp / manifest.name, manifest)
        path.unlink()
    return manifest


def join_parts(manifest, destination=None):
    """Reconstruct the original from an ordered manifest and verify SHA-256."""
    manifest = Path(manifest)
    metadata = json.loads(manifest.read_text(encoding="utf-8"))
    name = metadata["file"]
    if (metadata.get("format") != FORMAT or not isinstance(name, str) or
            not name or Path(name).name != name or "\\" in name or name in (".", "..")):
        raise ValueError("Invalid split manifest")
    if manifest.name != name + ".manifest.json":
        raise ValueError("Unexpected manifest filename")
    limit, total = metadata["part_bytes"], metadata["bytes"]
    if not isinstance(limit, int) or not 1 <= limit <= PART_BYTES or not isinstance(total, int) or total <= limit:
        raise ValueError("Invalid manifest sizes")
    pieces = metadata["parts"]
    if not isinstance(pieces, list) or len(pieces) != (total + limit - 1) // limit:
        raise ValueError("Missing or excess parts")
    target = Path(destination) if destination is not None else manifest.parent / name
    if target.exists() or target.is_symlink():
        raise FileExistsError(f"Destination already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    whole = hashlib.sha256()
    written = 0
    with tempfile.TemporaryDirectory(dir=target.parent) as tempdir:
        tmp = Path(tempdir) / "joined"
        with tmp.open("wb") as out:
            for index, part in enumerate(pieces, 1):
                expected_name = part_name(name, index)
                expected_size = min(limit, total - written)
                if part["file"] != expected_name or part["bytes"] != expected_size:
                    raise ValueError("Unexpected part name or size")
                digest = hashlib.sha256()
                part_size = 0
                with (manifest.parent / expected_name).open("rb") as src:
                    while block := src.read(BUFFER_BYTES):
                        part_size += len(block)
                        if part_size > expected_size:
                            raise ValueError(f"Oversized part: {expected_name}")
                        digest.update(block)
                        whole.update(block)
                        out.write(block)
                if part_size != expected_size or digest.hexdigest() != part["sha256"]:
                    raise ValueError(f"Part checksum or length mismatch: {expected_name}")
                written += part_size
        if written != total or whole.hexdigest() != metadata["sha256"]:
            raise ValueError("Reconstructed file checksum or length mismatch")
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"Destination already exists: {target}")
        os.replace(tmp, target)
    return target


def check_tree(root):
    root = Path(root)
    oversized = [p.relative_to(root).as_posix() for p in root.rglob("*")
                 if p.is_file() and p.stat().st_size > PART_BYTES]
    if oversized:
        raise ValueError("Publication contains files above 100 MB: " + ", ".join(oversized))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    join = sub.add_parser("join", help="Reassemble and verify the original file")
    join.add_argument("manifest", type=Path)
    join.add_argument("destination", type=Path, nargs="?")
    check = sub.add_parser("check", help="Ensure every file is at most 100 MB")
    check.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.action == "join":
        print(join_parts(args.manifest, args.destination))
    else:
        check_tree(args.directory)


if __name__ == "__main__":
    main()
