"""Presentation contract for a synthetic summary; no physiological analysis."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts/build_site.py")
site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(site)


class SiteTests(unittest.TestCase):
    def test_summary_availability_is_displayed_and_missing_result_is_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            absent, inputs = site.benchmark(root)
            self.assertIn("No completed result", absent)
            self.assertEqual(inputs, [])
            (root / "gold").mkdir()
            summary = {"results": [{"endpoint": "synthetic", "method": "synthetic",
                        "unit": "synthetic", "participant_equal_mae": 2,
                        "participant_equal_bias": 1, "participant_equal_rmse": 3,
                        "output_availability": 0.625, "evaluable_coverage": 0.75,
                        "participants": 10}]}
            (root / "gold/summary.json").write_text(json.dumps(summary))
            rendered, inputs = site.benchmark(root)
            self.assertIn("<td>0.625</td>", rendered)
            self.assertIn("<td>0.75</td>", rendered)
            self.assertNotIn("Not established", rendered)
            self.assertEqual(inputs, [root / "gold/summary.json"])


if __name__ == "__main__":
    unittest.main()
