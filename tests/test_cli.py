import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from radiodb import __version__
from radiodb.cli import main


class ConsoleTests(unittest.TestCase):
    def test_version(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(SystemExit) as exc:
            main(["--version"])
        self.assertEqual(exc.exception.code, 0)
        self.assertEqual(output.getvalue().strip(), __version__)

    def test_self_test(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["self-test"]), 0)

    def test_parts_and_dmca(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            output = root / "dmca"
            blacklist = root / "blacklist.json"
            blacklist.write_text(json.dumps([{"issue_number": 42, "reason": "Copyright / DMCA",
                                              "scope": "Specific stream URL", "station_name": "Example",
                                              "country_code": "ES"}]))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["dmca", str(blacklist), str(output), "owner/repo"]), 0)
                self.assertEqual(main(["parts", "check", str(output)]), 0)
            self.assertTrue((output / "issue-000042.md").exists())


if __name__ == "__main__":
    unittest.main()
