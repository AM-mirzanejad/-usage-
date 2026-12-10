"""Tests for AI Research Radar static assets, JSON data, and JS security hygiene."""

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestAiResearchRadar(unittest.TestCase):
    def test_required_assets_and_latest_json(self) -> None:
        for rel in ("docs/index.html", "docs/styles.css", "docs/app.js", "docs/data/latest.json"):
            self.assertTrue((ROOT / rel).is_file(), f"Missing {rel}")
        data = json.loads((ROOT / "docs" / "data" / "latest.json").read_text(encoding="utf-8"))
        self.assertIn("papers", data)
        self.assertGreater(len(data["papers"]), 0)

    def test_app_js_syntax_and_no_innerhtml(self) -> None:
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn(".innerHTML", js)
        self.assertIn("UI_I18N", js)
        self.assertIn("searchLiveArxiv", js)
        self.assertIn("formatRis", js)
        proc = subprocess.run(["node", "--check", str(ROOT / "docs" / "app.js")], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
