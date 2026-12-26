import re
import sys
from pathlib import Path

version = sys.argv[1]
if not re.fullmatch(r"0\.1\.[1-9][0-9]*", version):
    raise SystemExit("Invalid release version")
path = Path("radiodb/__init__.py")
source = path.read_text(encoding="utf-8")
old = '__version__ = "0.1.0"'
if source.count(old) != 1:
    raise SystemExit("Expected development version in radiodb/__init__.py")
path.write_text(source.replace(old, f'__version__ = "{version}"'), encoding="utf-8")
