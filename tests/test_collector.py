import importlib.util
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("collector", ROOT / "scripts/canli_veri_cek.py")
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)

class CollectorTests(unittest.TestCase):
    def test_failed_public_scan_preserves_last_good_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "kamu_duyurulari.json").write_text(json.dumps({"announcements": [{"title": "old"}], "last_success_at": "yesterday"}), encoding="utf-8")
            (root / "canli_kamu_ilanlari.json").write_text('[{"id":"old"}]', encoding="utf-8")
            with patch.object(collector, "DATA_DIR", directory), \
                 patch.object(collector, "check_public_sources", return_value={"sources": []}), \
                 patch.object(collector, "fetch_public_announcements_and_jobs", return_value=({"_complete": False, "announcements": []}, [])), \
                 patch.object(sys, "argv", ["collector", "--only-public"]):
                collector.main()
            ann = json.loads((root / "kamu_duyurulari.json").read_text(encoding="utf-8"))
            self.assertEqual(ann["announcements"][0]["title"], "old")
            self.assertEqual(ann["last_success_at"], "yesterday")
            self.assertTrue(ann["stale"])
            self.assertEqual(json.loads((root / "canli_kamu_ilanlari.json").read_text()), [{"id": "old"}])

    def test_successful_scan_replaces_data(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(collector, "DATA_DIR", directory), \
                 patch.object(collector, "check_public_sources", return_value={"sources": []}), \
                 patch.object(collector, "fetch_public_announcements_and_jobs", return_value=({"_complete": True, "announcements": [{"title": "new"}]}, [{"id": "new"}])), \
                 patch.object(sys, "argv", ["collector", "--only-public"]):
                collector.main()
            ann = json.loads((Path(directory) / "kamu_duyurulari.json").read_text(encoding="utf-8"))
            self.assertIn("last_success_at", ann)
            self.assertEqual(ann["announcements"][0]["title"], "new")

    def test_duplicate_urls_and_stable_ids(self):
        rows = [{"id": "a", "url": "https://example.org/job"}, {"id": "b", "url": "https://example.org/job"},
                {"id": "a", "url": "https://example.org/other"}]
        result = collector.deduplicate(rows)
        self.assertEqual(len(result), 2)
        self.assertEqual(len({r["id"] for r in result}), 2)

    def test_undated_old_listings_are_not_redated(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "old.json"
            p.write_text('[{"id":"old","url":"https://example.org/old"}]', encoding="utf-8")
            self.assertEqual(collector.merge_with_7day_pool([], str(p)), [])

if __name__ == "__main__":
    unittest.main()
