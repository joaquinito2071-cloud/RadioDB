"""Create genuine native Linux packages using nFPM, not renamed archives."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess

MAINTAINER = "RadioDB bot <41898282+github-actions[bot]@users.noreply.github.com>"
HOMEPAGE = "https://github.com/joaquinito2071-cloud/RadioDB"


def package(version, arch, packager, contents, target, depends=None):
    config = {
        "name": "radiodb", "arch": arch, "platform": "linux",
        "version": version, "release": "1", "maintainer": MAINTAINER,
        "description": "RadioDB internet radio catalogue generator and maintenance tools",
        "homepage": HOMEPAGE, "license": "LicenseRef-NotSpecified",
        "section": "utils", "priority": "optional", "contents": contents,
        "depends": depends or [],
    }
    if packager == "apk":
        config["apk"] = {"arch": "noarch"}
    config_path = Path("build") / f"nfpm-{packager}.json"
    config_path.parent.mkdir(exist_ok=True)
    config_path.write_text(json.dumps(config), encoding="utf-8")
    subprocess.run(["nfpm", "package", "--config", str(config_path),
                    "--packager", packager, "--target", str(target)], check=True)
    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError(f"No {packager} package produced")


def native(version, arch, output):
    machine = {"x64": "amd64", "arm64": "arm64"}[arch]
    binary = Path("native-bin/radiodb")
    if not binary.is_file():
        raise FileNotFoundError(binary)
    contents = [{"src": str(binary), "dst": "/usr/bin/radiodb", "file_info": {"mode": 493}}]
    for packager, extension in (("deb", "deb"), ("rpm", "rpm"), ("archlinux", "pkg.tar.zst")):
        deps = ["ca-certificates"]
        if packager == "deb":
            deps.append("libc6 (>= 2.35)")
        elif packager == "rpm":
            deps.append("glibc >= 2.35")
        else:
            deps.append("glibc")
        package(version, machine, packager, contents,
                output / f"radiodb-{version}-linux-{arch}.{extension}", deps)


def alpine(version, output):
    # Alpine uses musl rather than glibc. Package Python code with native
    # Alpine interpreter/dependency packages instead of a glibc executable.
    stage = Path("build/alpine")
    if stage.exists():
        shutil.rmtree(stage)
    root = stage / "radiodb"
    root.mkdir(parents=True)
    for source in Path("radiodb").rglob("*"):
        if source.is_file() and (source.suffix == ".py" or source.name == "countries.json"):
            dest = root / source.relative_to("radiodb")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
    launcher = stage / "launch.py"
    launcher.write_text("from radiodb.cli import main\nraise SystemExit(main())\n", encoding="utf-8")
    wrapper = stage / "radiodb.sh"
    wrapper.write_text('#!/bin/sh\nexec /usr/bin/python3 /usr/lib/radiodb/launch.py "$@"\n', encoding="utf-8")
    package(version, "noarch", "apk", [
        {"src": str(root), "dst": "/usr/lib/radiodb/radiodb", "type": "tree"},
        {"src": str(launcher), "dst": "/usr/lib/radiodb/launch.py", "file_info": {"mode": 420}},
        {"src": str(wrapper), "dst": "/usr/bin/radiodb", "file_info": {"mode": 493}},
    ], output / f"radiodb-{version}-alpine-noarch.apk",
        ["python3>=3.12", "py3-aiohttp>=3.12", "py3-cryptography>=44", "ca-certificates"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("arch", choices=("x64", "arm64", "alpine"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"0\.1\.[1-9][0-9]*", args.version):
        raise SystemExit("Invalid release version")
    args.output.mkdir(parents=True, exist_ok=True)
    if args.arch == "alpine":
        alpine(args.version, args.output)
    else:
        native(args.version, args.arch, args.output)


if __name__ == "__main__":
    main()
