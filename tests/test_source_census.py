"""Synthetic software checks; no live search, source data or research execution."""
from __future__ import annotations

import argparse
import contextlib
import copy
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("source_census", ROOT / "scripts/source_census.py")
census = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(census)
SOURCE = "a" * 40
PRODUCER = "631703abf3313c4bd2608c3c67fe0c90942dfc64"


def reference_document(manifest, digest="b" * 64):
    document = {"schema_version": "org.searchright.reference-collection.v1",
        "mode": "live", "producer_revision": PRODUCER, "scientific_admission": False,
        "manifest_sha256": digest, "protocol_sha256": manifest["protocol_sha256"],
        "source_revision": manifest["source_revision"], "outcomes": []}
    for index, request in enumerate(manifest["requests"]):
        refs = ["pmid:1234", None] if index == 0 else ["pmid:1234", "pmcid:PMC1234"]
        document["outcomes"].append({"id": request["request_id"],
            "query_sha256": census.sha(request["native_query"].encode()),
            "result": {"status": "complete" if index == 0 else "partial", "references": refs,
                "provider_id": request["provider_id"], "mode": "live", "receipt_id": f"synthetic-{index}",
                "strategy_id": request["request_id"], "review_id": manifest["profile_id"],
                "run_id": SOURCE, "records": len(refs), "pages": 1,
                "warnings": index, "query_hash": "opaque-provider-digest-not-query-sha"}})
    return document


class SourceCensusTests(unittest.TestCase):
    def setUp(self):
        self.plan, self.raw = census.load_plan(ROOT / "discovery/plan.json")
        self.protocol = census.sha(self.raw)
        self.manifests = census.materialize(self.plan, self.protocol, SOURCE, True,
            request_ids=["pubmed.radar", "europe-pmc.radar", "datacite.radar"])

    def test_materialized_bounds_identity_and_explicit_selection(self):
        self.assertEqual(len(self.plan["requests"]), 30)
        reference = self.manifests["references"]
        self.assertEqual(reference["source_revision"], SOURCE)
        self.assertEqual(reference["protocol_sha256"], self.protocol)
        self.assertTrue(reference["policy"]["live_enabled"])
        self.assertFalse(self.plan["policy"]["live_enabled"])
        self.assertEqual(reference["policy"]["max_records"], 300)
        self.assertEqual(reference["policy"]["max_pages"], 6)
        selected = census.materialize(self.plan, self.protocol, SOURCE, False,
                                     request_ids=["datacite.radar"])
        self.assertNotEqual(selected["datasets"]["collection_id"],
                            self.manifests["datasets"]["collection_id"])
        with self.assertRaisesRegex(ValueError, "Unknown request"):
            census.materialize(self.plan, self.protocol, SOURCE, True, request_ids=["unknown"])
        with tempfile.TemporaryDirectory() as tmp:
            altered = copy.deepcopy(self.plan)
            altered["policy"]["live_enabled"] = True
            path = Path(tmp) / "altered.json"
            path.write_text(json.dumps(altered))
            with self.assertRaisesRegex(ValueError, "implicit live"):
                census.load_plan(path)

    def test_nonempty_partial_reference_projection_preserves_aliases_and_nulls(self):
        manifest = self.manifests["references"]
        document = reference_document(manifest)
        outcomes, observations = census.validate_export("references", document, manifest, "b" * 64, PRODUCER)
        self.assertEqual([o["status"] for o in outcomes], ["complete", "partial"])
        self.assertEqual(len(observations), 4)
        for item in observations:
            item.update(export_path="synthetic.json", export_sha256="c" * 64)
        candidates = census.group_candidates(observations)
        self.assertEqual(len(candidates), 3)
        pmid = next(c for c in candidates if c["identifier"] == "pmid:1234")
        self.assertEqual(len(pmid["observations"]), 2)
        self.assertEqual(pmid["admission"], census.ADMISSION)
        self.assertEqual(sum(c["identifier"] is None for c in candidates), 1)
        self.assertTrue(any(c["identifier"] == "pmcid:PMC1234" for c in candidates))

    def test_zero_exit_shaped_all_failed_export_is_not_successful_discovery(self):
        manifest = self.manifests["references"]
        document = reference_document(manifest)
        for row in document["outcomes"]:
            row["result"] = {"status": "failed", "error": "request_timeout"}
        outcomes, observations = census.validate_export("references", document, manifest, "b" * 64, PRODUCER)
        self.assertEqual({o["status"] for o in outcomes}, {"failed"})
        self.assertFalse(observations)

    def test_changed_protocol_query_revision_count_or_missing_outcome_is_rejected(self):
        manifest = self.manifests["references"]
        changes = [lambda d: d.update(protocol_sha256="c" * 64),
                   lambda d: d.update(source_revision="d" * 40),
                   lambda d: d.update(producer_revision="d" * 40),
                   lambda d: d.update(manifest_sha256="d" * 64),
                   lambda d: d["outcomes"][0].update(query_sha256="d" * 64),
                   lambda d: d["outcomes"][0]["result"].update(records=7),
                   lambda d: d["outcomes"].pop()]
        for mutate in changes:
            document = reference_document(manifest)
            mutate(document)
            with self.subTest(document=document), self.assertRaises(ValueError):
                census.validate_export("references", document, manifest, "b" * 64, PRODUCER)

    def test_dataset_related_publication_and_version_are_not_merge_keys(self):
        manifest = self.manifests["datasets"]
        request = manifest["requests"][0]
        receipt = {"receipt_id": "synthetic-data", "provider_id": "datacite",
            "source_label": request["source_label"],
            "strategy_id": request["request_id"], "run_id": manifest["collection_id"],
            "review_id": manifest["profile_id"], "execution_mode": "live", "policy": manifest["policy"],
            "records_retrieved": 2, "pages_retrieved": 1, "warnings": []}
        bound = {"policy": manifest["policy"], "run_id": manifest["collection_id"],
            "page_size": request["page_size"], "cursor": None,
            "review_id": manifest["profile_id"], "strategy": {"query": request["native_query"],
                "strategy_id": request["request_id"]}}
        record = {"source_receipt_id": "synthetic-data", "record_id": "synthetic-record-1",
            "native_id": "10.1234/ABC", "kind": "dataset", "identifiers": {"doi": "10.1234/ABC"},
            "title": "Synthetic fixture", "provider_metadata": {"related_identifiers": [
                {"relation_type": "IsPreviousVersionOf", "identifier_type": "DOI", "identifier": "10.1234/next"}]}}
        unresolved = copy.deepcopy(record)
        unresolved.update(record_id="synthetic-record-2", kind="journal_article")
        document = {"schema_version": "org.searchright.dataset-collection.v1",
            "producer_revision": PRODUCER, "scientific_admission": False,
            "collection_id": manifest["collection_id"], "profile_id": manifest["profile_id"],
            "sources": [{**request, "request": bound, "status": "partial", "receipt": receipt,
                         "error_code": None}], "records": [record, unresolved]}
        outcomes, observations = census.validate_export("datasets", document, manifest, "b" * 64, PRODUCER)
        self.assertEqual(outcomes[0]["status"], "partial")
        self.assertEqual([o["identifier"] for o in observations], ["doi:10.1234/abc", None])
        for field, value in (("page_size", 1), ("cursor", "unplanned-resume")):
            changed = copy.deepcopy(document)
            changed["sources"][0]["request"][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "frozen manifest"):
                census.validate_export("datasets", changed, manifest, "b" * 64, PRODUCER)
        changed = copy.deepcopy(document)
        changed["sources"][0]["source_label"] = "different source"
        with self.assertRaisesRegex(ValueError, "frozen manifest"):
            census.validate_export("datasets", changed, manifest, "b" * 64, PRODUCER)
        document["records"][0]["source_receipt_id"] = "unknown"
        with self.assertRaisesRegex(ValueError, "no successful receipt"):
            census.validate_export("datasets", document, manifest, "b" * 64, PRODUCER)

    def test_live_guard_requires_original_clean_actions_identity(self):
        env = {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": "edithatogo/physiology-medallion",
               "GITHUB_SHA": SOURCE, "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "1"}
        census.live_guard(SOURCE, False, env)
        for key in env:
            broken = dict(env)
            broken.pop(key)
            with self.subTest(key=key), self.assertRaises(ValueError):
                census.live_guard(SOURCE, False, broken)
        with self.assertRaises(ValueError):
            census.live_guard(SOURCE, True, env)

    def test_preview_retains_original_bytes_and_manifest_hashes_without_discovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            provider = base / "producer"
            provider.mkdir()
            executable = provider / "searchright"
            executable.write_text("synthetic mock, never executed")
            (provider / "Cargo.lock").write_text("synthetic lock")
            args = argparse.Namespace(plan=ROOT / "discovery/plan.json", live=False,
                provider_checkout=provider, searchright_bin=executable, output=base / "out",
                partition="references", request_id=["pubmed.radar"])

            def fake_git(checkout, *argv):
                if argv == ("rev-parse", "HEAD"):
                    return SOURCE if Path(checkout) == ROOT else PRODUCER
                return ""

            def fake_provider(argv, stdout, stderr, timeout):
                manifest_path = Path(argv[3])
                manifest = json.loads(manifest_path.read_text())
                result = {"mode": "preview", "producer_revision": PRODUCER,
                    "scientific_admission": False, "manifest_sha256": census.file_sha(manifest_path),
                    "requests": len(manifest["requests"])}
                stdout.write(json.dumps(result).encode())
                self.assertNotIn("--live", argv)
                return subprocess.CompletedProcess(argv, 0)

            with patch.object(census, "git", fake_git), patch.object(census.subprocess, "run", fake_provider), \
                    patch.object(census.platform, "platform", return_value="synthetic-platform"), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(census.execute(args), 0)
            receipt_path = next((base / "out").glob("*/*/attempt.json"))
            attempt = json.loads(receipt_path.read_text())
            self.assertEqual(attempt["execution_status"], "preview")
            self.assertEqual(attempt["observation_count"], 0)
            self.assertEqual(attempt["scientific_status"], "not_assessed")
            inventory = json.loads(receipt_path.with_name("artifacts.json").read_text())
            self.assertNotIn("artifacts.json", [x["path"] for x in inventory["artifacts"]])
            for item in inventory["artifacts"]:
                self.assertEqual(item["sha256"], census.file_sha(receipt_path.with_name(item["path"])))
            definition = json.loads(receipt_path.with_name("definition.json").read_text())
            self.assertEqual(attempt["run_id"], census.sha(census.canonical(definition)))

    def test_html_preserves_status_and_escapes_source_strings(self):
        attempt = {"execution_status": "partial", "run_id": "synthetic", "attempt_id": "synthetic",
                   "observation_count": 0, "query_outcomes": [{"request_id": "<unsafe>"}]}
        report = census.render_report(attempt, [])
        self.assertNotIn("<unsafe>", report)
        self.assertIn("&lt;unsafe&gt;", report)
        self.assertIn("not counts of independent datasets", report)
        self.assertIn("durable preservation remain open", report)


if __name__ == "__main__":
    unittest.main()
