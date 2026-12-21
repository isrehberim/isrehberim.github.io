import importlib.util
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("converter", ROOT / "scripts/osym_kilavuz_donusturucu.py")
converter = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {"pdfplumber": types.ModuleType("pdfplumber")}):
    spec.loader.exec_module(converter)

class ConverterTests(unittest.TestCase):
    def test_metadata_requires_explicit_exam_and_level(self):
        self.assertEqual(converter.detect_meta("KPSS ÖN LİSANS"), ("KPSS", "Ön Lisans", "P93"))
        self.assertEqual(converter.detect_meta("EKPSS Lisans"), ("EKPSS", "Lisans", "EKPSSP3"))
        with self.assertRaises(ValueError):
            converter.detect_meta("Tercih kılavuzu")
        with self.assertRaises(ValueError):
            converter.detect_meta("KPSS Kılavuzu")

    def test_legacy_cutoffs_are_not_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "old.json"
            p.write_text(json.dumps([{"id": "osym-123456789", "lastCutoff": 80}]), encoding="utf-8")
            self.assertEqual(converter.load_exact_cutoff_map(str(p)), {})

if __name__ == "__main__":
    unittest.main()
