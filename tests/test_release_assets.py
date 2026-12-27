import hashlib
from pathlib import Path
import tempfile
import unittest

from radiodb.release_assets import expected_assets, write_checksums
from radiodb.parts import PART_BYTES


class ReleaseAssetsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.version = "0.1.4"
        self.names = expected_assets(self.version)
        for name in self.names:
            (self.root / name).write_bytes(name.encode())

    def test_exact_windows_linux_manifest(self):
        self.assertEqual(len(self.names), 13)
        self.assertFalse(any("macos" in name for name in self.names))
        result = write_checksums(self.root, self.version)
        for line, name in zip(result.read_text().splitlines(), self.names, strict=True):
            self.assertEqual(line, f"{hashlib.sha256(name.encode()).hexdigest()}  {name}")

    def test_reject_extra_macos_asset(self):
        (self.root / "radiodb-0.1.4-macos-x64.pkg").write_bytes(b"not allowed")
        with self.assertRaisesRegex(ValueError, "unexpected"):
            write_checksums(self.root, self.version)

    def test_reject_missing_asset(self):
        (self.root / self.names[0]).unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            write_checksums(self.root, self.version)

    def test_reject_empty_and_oversized_assets(self):
        asset = self.root / self.names[0]
        asset.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "Invalid release asset"):
            write_checksums(self.root, self.version)
        with asset.open("wb") as stream:
            stream.truncate(PART_BYTES + 1)
        with self.assertRaisesRegex(ValueError, "Invalid release asset"):
            write_checksums(self.root, self.version)


if __name__ == "__main__":
    unittest.main()
