"""Synthetic admission-contract checks; no source rights or science are qualified."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "validate_catalogue", ROOT / "scripts/validate_catalogue.py"
)
catalogue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalogue)


def synthetic_catalogue():
    return {
        "search_status": "ongoing",
        "total_sources": 1,
        "sources": [{
            "id": "synthetic-source",
            "title": "Synthetic metadata fixture",
            "canonical_url": "https://example.org/synthetic-source",
            "source_version": "synthetic-v1",
            "modalities": ["synthetic_signal"],
            "evidence": [{"kind": "synthetic", "url": "https://example.org/terms"}],
            "rights_disposition": {"dataset_license": "synthetic-unresolved"},
            "admission": {
                "metadata": {"status": "admitted"},
                "acquisition": {"status": "blocked"},
                "analysis": {"status": "not_admitted"},
                "publication": {"status": "not_admitted"},
            },
        }],
    }


class CatalogueTests(unittest.TestCase):
    def test_metadata_admission_does_not_satisfy_acquisition_prerequisites(self):
        document = synthetic_catalogue()
        self.assertEqual(catalogue.validate_catalogue(document), [])
        source = document["sources"][0]
        source["admission"]["acquisition"]["status"] = "eligible"
        self.assertEqual(set(catalogue.validate_catalogue(document)), {
            "synthetic-source: acquisition needs verified primary terms",
            "synthetic-source: acquisition needs exact verified objects",
            "synthetic-source: acquisition needs a pinned checksum",
        })

    def test_acquisition_evidence_does_not_admit_analysis_or_publication(self):
        document = synthetic_catalogue()
        source = document["sources"][0]
        source["rights_disposition"]["primary_terms_verified"] = True
        source["admission"]["acquisition"] = {
            "status": "eligible", "exact_objects_verified": True,
            "pinned_preservation_checksum": "0" * 64,
        }
        self.assertEqual(catalogue.validate_catalogue(document), [])
        for stage in ("analysis", "publication"):
            source["admission"][stage]["status"] = "admitted"
        self.assertEqual(set(catalogue.validate_catalogue(document)), {
            "synthetic-source: analysis needs original evidence receipts",
            "synthetic-source: publication needs original evidence receipts",
        })

    def test_duplicate_identifiers_are_rejected_even_with_consistent_count(self):
        document = synthetic_catalogue()
        document["sources"].append(deepcopy(document["sources"][0]))
        document["total_sources"] = len(document["sources"])
        self.assertEqual(catalogue.validate_catalogue(document), [
            "synthetic-source: duplicate identifier",
        ])


if __name__ == "__main__":
    unittest.main()
