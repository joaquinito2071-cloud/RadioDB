import json
from pathlib import Path
import tempfile
import unittest

from radiodb.dmca import generate, render_report
from radiodb.model import record
from radiodb.moderation import Blacklist, classify, REMOVAL_CONFIRM


class DMCAReports(unittest.TestCase):
    def issue(self, number=124, reason="Copyright / DMCA", scope="Entire station"):
        return {
            "number": number, "title": "[DMCA] Example", "createdAt": "2026-01-02T03:04:05Z",
            "body": (
                "### Station name\n\nExample Radio\n\n"
                "### Stream URL\n\nhttps://example.com/live\n\n"
                "### Country\n\nES\n\n"
                f"### Removal scope\n\n{scope}\n\n"
                f"### Removal reason\n\n{reason}\n\n"
                "### Public explanation\n\nPrivate example evidence contact@example.com\n\n"
                "### Confirmation\n\n- [x] " + REMOVAL_CONFIRM
            )
        }

    def test_from_accepted_issue(self):
        station = record("Example Radio", "https://example.com/live", "ES", "kids", "Radio Browser", source_id="xyz")
        station["aliases"] = ["https://example.com/hidden"]
        kind, request, error = classify(self.issue())
        self.assertEqual(kind, "removal")
        self.assertIsNone(error)
        blacklist = Blacklist([])
        blacklist.apply(request, [station])
        self.assertEqual(blacklist.filter([station]), [])
        entry = blacklist.entries[0]
        self.assertIn("recorded_at", entry)
        self.assertEqual(entry["matched_candidates"], 1)
        report = render_report(entry, "owner/repo")
        self.assertIn("https://github.com/owner/repo/issues/124", report)
        self.assertIn("Example Radio", report)
        self.assertIn("Spain (ES)", report)
        self.assertIn("2026-01-02 03:04:05 UTC", report)
        self.assertIn("Entire matching station", report)
        self.assertIn("Matching candidates at recording:** 1", report)
        for private in ("example.com/live", "example.com/hidden", "contact@example.com", "Private example evidence", "xyz"):
            self.assertNotIn(private, report)

    def test_only_accepted_copyright_and_idempotence(self):
        blacklist = Blacklist([])
        for issue in (self.issue(), self.issue(125, "Privacy or safety")):
            kind, request, error = classify(issue)
            self.assertIsNone(error)
            blacklist.apply(request, [])
        rejected = self.issue(126)
        rejected["body"] = ""
        self.assertIsNotNone(classify(rejected)[2])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state, output = root / "blacklist.json", root / "dmca"
            state.write_text(json.dumps(blacklist.entries))
            self.assertEqual(generate(state, output, "owner/repo"), 1)
            path = output / "issue-000124.md"
            original = path.read_text()
            self.assertIn("Specific URL and known aliases only.", original)
            self.assertEqual(list(output.iterdir()), [path])
            blacklist.entries[0]["station_name"] = "Changed name"
            state.write_text(json.dumps(blacklist.entries))
            self.assertEqual(generate(state, output, "owner/repo"), 0)
            self.assertEqual(path.read_text(), original)

    def test_legacy_and_untrusted_name(self):
        _, request, _ = classify(self.issue())
        request.pop("issue_created_at")
        request["station_name"] = "https://example.com/live"
        report = render_report(request, "owner/repo")
        self.assertNotIn("https://example.com/live", report)
        self.assertEqual(report.count("Not recorded"), 3)
        request["station_name"] = "Station ` <script>alert(1)</script>"
        report = render_report(request, "owner/repo")
        self.assertIn("`` Station ` <script>alert(1)</script> ``", report)
        with self.assertRaises(ValueError):
            render_report(request, "../bad/repo")

    def test_no_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(generate(root / "absent.json", root / "dmca", "owner/repo"), 0)
            self.assertEqual(list((root / "dmca").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
