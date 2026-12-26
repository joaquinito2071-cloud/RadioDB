"""Portable command-line interface for the RadioDB generator and tools."""
import argparse
import asyncio
import os
from pathlib import Path
import secrets
import ssl
import sys
import tempfile

from . import __version__, ack, archive, dmca, parts, run, triage
from .model import country_code
from .net import safe_url
from .moderation import Blacklist


def self_test():
    """Offline smoke test for native executables and installed packages."""
    from .model import record, merge
    assert country_code("Spain") == "ES"
    assert safe_url("https://example.com/live") == "https://example.com/live"
    station = record("RadioDB Example", "https://example.com/live", "ES", "news", "Manual")
    assert len(Blacklist([]).filter([station])) == 1
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        from .export import exports
        exports(root, merge([station]))
        assert (root / "all.m3u").is_file()
        assert "RadioDB Example" in (root / "all.m3u").read_text(encoding="utf-8")
        parts.check_tree(root)
        # Exercise Python's TLS implementation and the cryptography backend
        # inside the same process, just as a frozen catalogue tool does.
        ssl.create_default_context()
        # A fresh, throwaway password and a synthetic record are used only
        # locally. Do not read, expose or overwrite the user's database key.
        key_name = "RADIODB_DB_PASSWORD"
        previous_password = os.environ.get(key_name)
        try:
            os.environ[key_name] = secrets.token_urlsafe(32)
            sample = [{"name": "RadioDB encryption self-test"}]
            encrypted = root / "encrypted"
            archive.seal(sample, encrypted, "manual")
            if archive.unseal(encrypted, "manual") != sample:
                raise RuntimeError("Encrypted archive round-trip failed")
        finally:
            if previous_password is None:
                os.environ.pop(key_name, None)
            else:
                os.environ[key_name] = previous_password
    print(f"RadioDB {__version__}: offline self-test passed.")


def delegate(function, args):
    previous = sys.argv
    try:
        sys.argv = [previous[0], *args]
        return function()
    finally:
        sys.argv = previous


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="radiodb", description="RadioDB catalogue generator and maintenance tools."
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("run", help="Generate the catalogue from verified sources.")
    for name in ("state", "out", "issues", "results"):
        generate.add_argument(name, type=Path)
    archives = commands.add_parser("archive", help="Seal or restore encrypted database snapshots.")
    archives.add_argument("action", choices=("seal", "restore"))
    archives.add_argument("source")
    archives.add_argument("destination")
    reassemble = commands.add_parser("parts", help="Join numbered parts or check the 100 MB size limit.")
    partial = reassemble.add_subparsers(dest="action", required=True)
    join = partial.add_parser("join")
    join.add_argument("manifest")
    join.add_argument("destination", nargs="?")
    check = partial.add_parser("check")
    check.add_argument("directory")
    reports = commands.add_parser("dmca", help="Generate Markdown reports from the accepted removal records.")
    reports.add_argument("blacklist", type=Path)
    reports.add_argument("output", type=Path)
    reports.add_argument("repository")
    reply = commands.add_parser("ack", help="Acknowledge processed GitHub issues (requires gh).")
    reply.add_argument("results")
    commands.add_parser("triage", help="Triage the current GitHub issue event (requires gh).")
    commands.add_parser("self-test", help="Run an offline installation smoke test.")
    args = parser.parse_args(argv)
    if args.command == "run":
        asyncio.run(run.run(args.state, args.out, args.issues, args.results))
    elif args.command == "archive":
        delegate(archive.main, [args.action, args.source, args.destination])
    elif args.command == "parts":
        if args.action == "join":
            delegate(parts.main, ["join", args.manifest] + ([args.destination] if args.destination else []))
        else:
            delegate(parts.main, ["check", args.directory])
    elif args.command == "dmca":
        dmca.generate(args.blacklist, args.output, args.repository)
    elif args.command == "ack":
        delegate(ack.main, [args.results])
    elif args.command == "triage":
        triage.main()
    else:
        self_test()
    return 0
