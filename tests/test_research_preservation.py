"""Synthetic ZIP/API fixtures only; no physiological data or network calls."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("research_preservation", ROOT / "scripts/research_preservation.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
SOURCE_SHA, TRIGGER_SHA = "b" * 40, "c" * 40


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def catalogue(source, admitted=False):
    return {"sources": [{"id": p.SOURCES[source][0], "admission": {"publication": {
        "status": "admitted" if admitted else "not_admitted",
        "evidence_receipts": ["synthetic-review"] if admitted else [],
    }}}]}


def synthetic_bidmc():
    native = {"LICENSE": b"Synthetic licence fixture; no rights conveyed.\n",
              "synthetic.csv": b"Synthetic bytes; no observed physiological values.\n",
              "SHA256SUMS.txt": b"Synthetic source manifest fixture.\n"}
    manifest = {"documents": [{"path": "LICENSE", "sha256": p.sha256(native["LICENSE"])}],
                "objects": [{"path": "synthetic.csv", "sha256": p.sha256(native["synthetic.csv"])}],
                "upstream_manifest": {"sha256": p.sha256(native["SHA256SUMS.txt"])}}
    manifest_bytes = encoded(manifest)
    input_path = "frozen/experiments/bidmc-rates-v1/inputs.json"
    files = {"bronze/physionet-bidmc/1.0.0/" + name: value for name, value in native.items()}
    files.update({input_path: manifest_bytes, "frozen/.python-version": b"synthetic-runtime\n"})
    definition = {"source_revision": SOURCE_SHA, "inputs": [
        {"locator": name, "sha256": p.sha256(files[name])}
        for name in (input_path, "frozen/.python-version")]}
    context = {"repository": p.REPOSITORY, "github_run_id": "100", "github_run_attempt": "2"}
    run_id, attempt_id = p.canonical_id(definition), "gh-100-2-synthetic"
    files["definition.json"] = encoded(definition)
    files["start-receipt.json"] = encoded({"run_id": run_id, "attempt_id": attempt_id,
        "definition_sha256": p.sha256(files["definition.json"]),
        "definition_frozen_before_acquisition": True, "source_revision": SOURCE_SHA, "execution": context})
    final = {"run_id": run_id, "attempt_id": attempt_id, "source_revision": SOURCE_SHA,
             "execution": context, "execution_status": "passed", "source_acquisition_completed": True,
             "source_objects_preserved": len(native), "scientific_status": "not_assessed",
             "publication_status": "not_published"}
    files["execution-receipt.json"] = encoded(final)
    inventory = {"files": [{"path": name, "size_bytes": len(value), "sha256": p.sha256(value)}
                           for name, value in sorted(files.items())],
                 "total_bytes": sum(map(len, files.values()))}
    files["artifact-manifest.json"] = encoded(inventory)
    files["verification.json"] = encoded({"status": "passed", "fixture": "synthetic only"})
    files["envelope.json"] = encoded({"definition": definition, "run_id": run_id,
                                     "attempt": {"id": attempt_id}})
    final["control_receipts"] = {name: p.sha256(files[name]) for name in
        ("execution-receipt.json", "artifact-manifest.json", "envelope.json", "verification.json")}
    files["execution.json"] = encoded(final)
    return files, manifest_bytes


def synthetic_cora():
    native = b"Synthetic radar fixture; no observed signal arrays.\n"
    metadata = encoded({"fixture": "synthetic primary metadata"})
    entry = {"path": "synthetic.mat", "size_bytes": len(native), "restricted": False,
             "expected_checksum": {"type": "MD5", "value": hashlib.md5(native, usedforsecurity=False).hexdigest()}}
    manifest = {"dataset_id": "cora:vitalsense120", "source_version": "1.3", "rights": "CC0-1.0",
                "source_metadata_sha256": p.sha256(metadata), "objects": [entry]}
    manifest_bytes = encoded(manifest)
    receipt = {**entry, "sha256": p.sha256(native), "md5": entry["expected_checksum"]["value"],
               "status": "verified", "original_path": "bronze/sources/cora-vitalsense120/1.3/synthetic.mat",
               "object_path": "bronze/objects/sha256/" + p.sha256(native)}
    definition = {"source_commit": SOURCE_SHA, "manifest_sha256": p.sha256(manifest_bytes),
                  "primary_metadata_sha256": p.sha256(metadata)}
    definition_id = p.canonical_id(definition)
    attempt = {"source_commit": SOURCE_SHA, "trigger_commit": TRIGGER_SHA,
               "github_run_id": "100", "github_run_attempt": "2", "dataset_id": "cora:vitalsense120",
               "source_version": "1.3", "definition_id": definition_id,
               "manifest_sha256": p.sha256(manifest_bytes), "primary_metadata_sha256": p.sha256(metadata),
               "execution_status": "executed", "acquired_objects": 1, "scientific_qualification": "not_assessed",
               "publication_status": "not_admitted"}
    files = {"attempt.json": encoded(attempt), "source-manifest.json": manifest_bytes,
             "source-primary-metadata.json": metadata,
             "freeze.json": encoded({"definition": definition, "definition_id": definition_id,
                                     "frozen_before_acquisition": True}),
             "acquisition-journal.jsonl": json.dumps(receipt).encode() + b"\n",
             "intake-receipt.json": encoded({"objects": [receipt], "object_count": 1, "total_size_bytes": len(native)}),
             "mat-inspection.json": encoded({"waveform_values_exported": False, "dataset_id": "cora:vitalsense120",
                                              "object_count": 1, "objects": [{"fixture": "synthetic"}]}),
             receipt["original_path"]: native, receipt["object_path"]: native}
    return files, manifest_bytes


class ResearchPreservationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.number = 0

    def package(self, files, source="bidmc"):
        self.number += 1
        archive = self.root / f"synthetic-{self.number}.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for name, value in files.items():
                bundle.writestr(name, value)
        expected = {"source": source, "run_id": "100", "run_attempt": "2", "artifact_id": "200",
                    "source_sha": SOURCE_SHA, "archive_sha256": p.digest_file(archive)}
        run = {"id": 100, "run_attempt": 2, "status": "completed", "path": p.WORKFLOW,
               "repository": {"full_name": p.REPOSITORY}, "head_repository": {"full_name": p.REPOSITORY},
               "head_sha": SOURCE_SHA, "event": "pull_request"}
        artifact = {"id": 200, "expired": False, "name": f"{source}-100-2", "size_in_bytes": archive.stat().st_size,
                    "digest": "sha256:" + expected["archive_sha256"], "workflow_run": {"id": 100, "head_sha": SOURCE_SHA}}
        return archive, run, artifact, expected

    def verify(self, files, manifest, source="bidmc"):
        args = self.package(files, source)
        before = args[0].read_bytes()
        report = p.verify_archive(*args, manifest, catalogue(source))
        self.assertEqual(before, args[0].read_bytes())
        self.assertFalse(report["original_archive_repacked"])
        self.assertEqual(report["publication"]["status"], "held")
        self.assertFalse(report["publication"]["published"])
        self.assertEqual(report["durable_preservation"], "not_performed")
        return report

    def test_valid_bidmc_inventory_keeps_source_trigger_and_publication_distinct(self):
        files, manifest = synthetic_bidmc()
        report = self.verify(files, manifest)
        self.assertEqual(report["findings"]["source_objects_verified"], 3)
        self.assertEqual(report["source_sha"], SOURCE_SHA)
        self.assertEqual(report["run_api_head_sha"], SOURCE_SHA)
        self.assertIsNone(report["recorded_trigger_sha"])
        self.assertEqual(report["findings"]["scientific_status"], "not_assessed")

    def test_missing_hidden_frozen_input_fails_even_when_api_zip_digest_matches(self):
        files, manifest = synthetic_bidmc()
        del files["frozen/.python-version"]
        with self.assertRaisesRegex(p.Refusal, "Missing or mismatched member"):
            self.verify(files, manifest)

    def test_honestly_reinventoried_but_altered_native_source_fails_expected_hash(self):
        files, manifest = synthetic_bidmc()
        name = "bronze/physionet-bidmc/1.0.0/synthetic.csv"
        files[name] += b"synthetic alteration"
        inventory = json.loads(files["artifact-manifest.json"])
        for row in inventory["files"]:
            if row["path"] == name:
                row.update(sha256=p.sha256(files[name]), size_bytes=len(files[name]))
        inventory["total_bytes"] = sum(row["size_bytes"] for row in inventory["files"])
        files["artifact-manifest.json"] = encoded(inventory)
        final = json.loads(files["execution.json"])
        final["control_receipts"]["artifact-manifest.json"] = p.sha256(files["artifact-manifest.json"])
        files["execution.json"] = encoded(final)
        with self.assertRaisesRegex(p.Refusal, "Missing or mismatched member"):
            self.verify(files, manifest)

    def test_unexplained_extra_or_missing_control_is_rejected(self):
        for extra in (True, False):
            with self.subTest(extra=extra):
                files, manifest = synthetic_bidmc()
                if extra: files["unexplained.txt"] = b"synthetic"
                else: del files["verification.json"]
                with self.assertRaises(p.Refusal): self.verify(files, manifest)

    def test_supported_post_inventory_site_is_bound_to_its_hashes(self):
        files, manifest = synthetic_bidmc()
        site = {"site/index.html": b"synthetic metadata-only page",
                "site/sources.json": encoded({"fixture": "synthetic catalogue"}),
                "site/readiness.json": encoded({"fixture": "synthetic readiness"})}
        site["site/build-manifest.json"] = encoded({"index_sha256": p.sha256(site["site/index.html"]),
            "inputs": [{"path": a, "sha256": p.sha256(site[b])} for a, b in
                       (("catalogue/sources.json", "site/sources.json"), ("conductor/readiness.json", "site/readiness.json"))]
                      + [{"path": "scripts/build_site.py", "sha256": "e" * 64}]})
        files.update(site)
        self.verify(files, manifest)
        files["site/index.html"] += b"tampered"
        with self.assertRaises(p.Refusal): self.verify(files, manifest)

    def test_cora_checks_both_original_and_object_store_copies(self):
        files, manifest = synthetic_cora()
        report = self.verify(files, manifest, "cora120")
        self.assertEqual(report["findings"]["source_objects_verified"], 1)
        self.assertEqual(report["run_api_head_sha"], SOURCE_SHA)
        self.assertEqual(report["recorded_trigger_sha"], TRIGGER_SHA)
        object_name = next(name for name in files if name.startswith("bronze/objects/"))
        del files[object_name]
        with self.assertRaises(p.Refusal): self.verify(files, manifest, "cora120")

    def test_cora_native_checksum_and_frozen_manifest_are_independent_constraints(self):
        files, manifest = synthetic_cora()
        journal = json.loads(files["acquisition-journal.jsonl"])
        journal["md5"] = "0" * 32
        files["acquisition-journal.jsonl"] = encoded(journal).replace(b"\n", b"") + b"\n"
        intake = json.loads(files["intake-receipt.json"])
        intake["objects"] = [journal]
        files["intake-receipt.json"] = encoded(intake)
        with self.assertRaisesRegex(p.Refusal, "MD5 mismatch"):
            self.verify(files, manifest, "cora120")
        files, manifest = synthetic_cora()
        with self.assertRaisesRegex(p.Refusal, "Missing or mismatched member"):
            self.verify(files, manifest + b" ", "cora120")

    def test_failed_attempt_status_is_preserved(self):
        files, manifest = synthetic_cora()
        attempt = json.loads(files["attempt.json"])
        attempt["execution_status"] = "failed"
        files["attempt.json"] = encoded(attempt)
        report = self.verify(files, manifest, "cora120")
        self.assertEqual(report["findings"]["original_execution_status"], "failed")

    def test_api_identity_mismatch_and_archive_replacement_fail(self):
        files, manifest = synthetic_bidmc()
        for field, value in (("id", 201), ("expired", True), ("name", "bidmc-100-1"), ("digest", "sha256:" + "0" * 64)):
            with self.subTest(field=field):
                path, run, artifact, expected = self.package(files)
                artifact[field] = value
                with self.assertRaises(p.Refusal):
                    p.verify_archive(path, run, artifact, expected, manifest, catalogue("bidmc"))
        path, run, artifact, expected = self.package(files)
        run["head_sha"] = artifact["workflow_run"]["head_sha"] = "d" * 40
        with self.assertRaisesRegex(p.Refusal, "Run/source revision mismatch"):
            p.verify_archive(path, run, artifact, expected, manifest, catalogue("bidmc"))
        path, run, artifact, expected = self.package(files)
        path.write_bytes(path.read_bytes() + b"changed-original-archive")
        with self.assertRaises(p.Refusal):
            p.verify_archive(path, run, artifact, expected, manifest, catalogue("bidmc"))

    def test_unsafe_paths_symlinks_duplicate_names_and_resource_bounds_fail(self):
        for name in ("../outside", "/absolute", "a/../b", "a\\b", "C:/drive", "a//b"):
            with self.subTest(name=name):
                path, _, artifact, _ = self.package({name: b"synthetic"})
                with self.assertRaises(p.Refusal): p.Archive(path, artifact)
        info = zipfile.ZipInfo("synthetic-link")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        path, _, artifact, _ = self.package({info: b"synthetic-target"})
        with self.assertRaises(p.Refusal): p.Archive(path, artifact)
        path, _, artifact, _ = self.package({"A": b"synthetic", "a": b"synthetic"})
        with self.assertRaises(p.Refusal): p.Archive(path, artifact)
        path, _, artifact, _ = self.package({"synthetic": b"12345"})
        with patch.object(p, "MAX_MEMBER", 4), self.assertRaises(p.Refusal): p.Archive(path, artifact)
        with patch.object(p, "MAX_EXPANDED", 4), self.assertRaises(p.Refusal): p.Archive(path, artifact)

    def test_publication_always_refuses_without_exact_review_even_if_canonical_admitted(self):
        for admitted in (False, True):
            decision = p.publication_eligibility(catalogue("bidmc", admitted), "bidmc")
            self.assertEqual(decision["status"], "held")
            self.assertFalse(decision["published"])

    def test_original_transfer_has_exact_bounds_and_refuses_overwrite(self):
        payload = b"explicitly synthetic original archive transport bytes"
        class SyntheticProcess:
            def __init__(self, value): self.stdout = io.BytesIO(value)
            def wait(self, timeout=None): return 0
            def poll(self): return 0
            def kill(self): pass
        destination = self.root / "original.zip"
        with patch.object(p.subprocess, "Popen", return_value=SyntheticProcess(payload)) as remote:
            p.receive_original("synthetic-endpoint", destination, len(payload))
            self.assertEqual(destination.read_bytes(), payload)
            remote.assert_called_once()
        with patch.object(p.subprocess, "Popen") as remote:
            with self.assertRaises(FileExistsError):
                p.receive_original("synthetic-endpoint", destination, len(payload))
            remote.assert_not_called()
        for size in (len(payload) - 1, len(payload) + 1):
            with self.subTest(size=size), patch.object(p.subprocess, "Popen", return_value=SyntheticProcess(payload)):
                with self.assertRaises(p.Refusal):
                    p.receive_original("synthetic-endpoint", self.root / f"bad-{size}.zip", size)

    def test_local_cli_refuses_before_network_or_output_and_json_is_strict(self):
        with patch.dict(p.os.environ, {}, clear=True), patch.object(p, "gh_json") as remote:
            with self.assertRaises(p.Refusal):
                p.main(["--source", "bidmc", "--run-id", "100", "--run-attempt", "2",
                        "--artifact-id", "200", "--source-sha", SOURCE_SHA,
                        "--archive-sha256", "0" * 64, "--output", str(self.root / "refused")])
            remote.assert_not_called()
            self.assertFalse((self.root / "refused").exists())
        for body in (b'{"key":1,"key":2}', b'{"value":NaN}'):
            with self.assertRaises(p.Refusal): p.load_json(body)


if __name__ == "__main__":
    unittest.main()
