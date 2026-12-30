"""Synthetic-only CORA software contracts; no physiological validation."""
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from scipy.io import savemat

from physiology_medallion import radar
from physiology_medallion.intake import AdmissionError, IntegrityError

ROOT = Path(__file__).resolve().parents[1]


class Response(io.BytesIO):
    status = 200

    def __init__(self, value, url, length=True):
        super().__init__(value)
        self.url = url
        self.headers = {"Content-Length": str(len(value))} if length else {}

    def geturl(self):
        return self.url


def synthetic_source():
    """Retain source layout, replace every payload/hash/size with synthetic bytes."""
    manifest = json.loads((ROOT / "catalogue/cora120-objects-1.3.json").read_text())
    metadata = json.loads((ROOT / "catalogue/cora120-primary-metadata-1.3.json").read_text())
    payloads = {}
    by_id = {entry["file_id"]: entry for entry in manifest["objects"]}
    for item in metadata["data"]["latestVersion"]["files"]:
        source = item["dataFile"]
        entry = by_id[source["id"]]
        value = ("EXPLICITLY SYNTHETIC SOFTWARE FIXTURE " + entry["path"]).encode()
        checksum = {"type": "MD5", "value": hashlib.md5(value, usedforsecurity=False).hexdigest()}
        source["checksum"] = checksum
        source["originalFileSize" if source.get("tabularData") else "filesize"] = len(value)
        entry.update(size_bytes=len(value), expected_checksum=checksum)
        payloads[entry["data_access_api"]] = value
    raw = json.dumps(metadata).encode()
    manifest["source_metadata_sha256"] = hashlib.sha256(raw).hexdigest()
    manifest["total_size_bytes"] = sum(x["size_bytes"] for x in manifest["objects"])
    return manifest, raw, payloads


class ManifestTests(unittest.TestCase):
    def test_actual_metadata_manifest_binds_original_workbook(self):
        manifest = json.loads((ROOT / "catalogue/cora120-objects-1.3.json").read_text())
        metadata = (ROOT / "catalogue/cora120-primary-metadata-1.3.json").read_bytes()
        entries = radar.validate_manifest(manifest, metadata)
        self.assertEqual(len(entries), 98)
        self.assertEqual(sum(x["size_bytes"] for x in entries), 32_448_215)
        workbook = next(x for x in entries if x["file_id"] == 403509)
        self.assertEqual(workbook["path"], "Subject Information.xlsx")
        self.assertEqual(workbook["size_bytes"], 35069)
        self.assertTrue(workbook["data_access_api"].endswith("?format=original"))

    def test_altered_identity_path_hash_or_rights_rejected(self):
        manifest = json.loads((ROOT / "catalogue/cora120-objects-1.3.json").read_text())
        metadata = (ROOT / "catalogue/cora120-primary-metadata-1.3.json").read_bytes()
        for key, value in (("source_version", "1.2"), ("rights", "unknown"), ("object_count", 97)):
            with self.subTest(key=key), self.assertRaises((AdmissionError, IntegrityError)):
                radar.validate_manifest({**manifest, key: value}, metadata)
        for change in ({"path": "../outside"}, {"restricted": True},
                       {"data_access_api": "https://example.com/object"},
                       {"expected_checksum": {"type": "MD5", "value": "0" * 32}}):
            altered = deepcopy(manifest)
            altered["objects"][0].update(change)
            with self.subTest(change=change), self.assertRaises((AdmissionError, IntegrityError)):
                radar.validate_manifest(altered, metadata)
        with self.assertRaises(IntegrityError):
            radar.validate_manifest(manifest, metadata + b" ")


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.manifest, self.metadata, self.payloads = synthetic_source()
        self.stack.enter_context(patch.object(radar, "METADATA_SHA256", self.manifest["source_metadata_sha256"]))
        self.stack.enter_context(patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}))
        self.transport = self.stack.enter_context(patch.object(radar, "_open_url", side_effect=self.respond))

    def respond(self, url, timeout):
        return Response(self.payloads[url], url)

    def test_intake_preserves_originals_records_hashes_and_reuses_cache(self):
        first = self.manifest["objects"][0]
        cached = self.root / "bronze/sources/cora-vitalsense120/1.3" / first["path"]
        cached.parent.mkdir(parents=True)
        cached.write_bytes(self.payloads[first["data_access_api"]])
        files, receipts = radar.acquire_cora_objects(self.manifest, self.metadata, self.root)
        self.assertEqual(len(files), 98)
        self.assertEqual(self.transport.call_count, 97)
        self.assertTrue(receipts[0]["cached"])
        for receipt in receipts:
            value = self.payloads[receipt["data_access_api"]]
            self.assertEqual(files[receipt["path"]].read_bytes(), value)
            self.assertEqual(receipt["sha256"], hashlib.sha256(value).hexdigest())
            self.assertEqual((self.root / receipt["object_path"]).read_bytes(), value)
        self.assertEqual(len((self.root / "acquisition-journal.jsonl").read_text().splitlines()), 98)
        with self.assertRaises(FileExistsError):
            radar.acquire_cora_objects(self.manifest, self.metadata, self.root)

    def test_actions_and_budget_guards_precede_transport(self):
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}), self.assertRaises(AdmissionError):
            radar.acquire_cora_objects(self.manifest, self.metadata, self.root)
        for limits in ({"max_total_bytes": 10}, {"max_file_bytes": 10}, {"timeout": -1}):
            with self.subTest(limits=limits), self.assertRaises(AdmissionError):
                radar.acquire_cora_objects(self.manifest, self.metadata, self.root, **limits)
        self.transport.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_partial_failure_retains_success_journal_and_no_partial_source(self):
        failed_url = self.manifest["objects"][1]["data_access_api"]
        self.payloads[failed_url] = b"X" * len(self.payloads[failed_url])
        with self.assertRaises(IntegrityError):
            radar.acquire_cora_objects(self.manifest, self.metadata, self.root)
        journal = (self.root / "acquisition-journal.jsonl").read_text().splitlines()
        self.assertEqual(len(journal), 1)
        self.assertEqual(json.loads(journal[0])["path"], "README.txt")
        self.assertFalse(any(self.root.rglob(".partial-*")))
        self.assertFalse(any(self.root.rglob("Subject Information.xlsx")))

    def test_corrupt_cached_object_is_never_replaced(self):
        first = self.manifest["objects"][0]
        cached = self.root / "bronze/sources/cora-vitalsense120/1.3" / first["path"]
        cached.parent.mkdir(parents=True)
        value = b"X" * first["size_bytes"]
        cached.write_bytes(value)
        with self.assertRaises(IntegrityError):
            radar.acquire_cora_objects(self.manifest, self.metadata, self.root)
        self.assertEqual(cached.read_bytes(), value)
        self.transport.assert_not_called()

    def test_download_size_hash_and_redirect_contracts(self):
        entry = self.manifest["objects"][0]
        value = self.payloads[entry["data_access_api"]]
        cases = [Response(value + b"X", entry["data_access_api"]),
                 Response(value + b"X", entry["data_access_api"], length=False),
                 Response(value[:-1], entry["data_access_api"], length=False),
                 Response(b"X" * len(value), entry["data_access_api"]),
                 Response(value, "https://example.com/redirect")]
        for index, response in enumerate(cases):
            with self.subTest(index=index), patch.object(radar, "_open_url", return_value=response):
                destination = self.root / f"object{index}"
                with self.assertRaises((IntegrityError, AdmissionError)):
                    radar._download(entry, destination, 1)
                self.assertFalse(destination.exists())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_storage_symlink_rejected(self):
        outside = self.root / "outside"
        outside.mkdir()
        link = self.root / "linked"
        link.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(IntegrityError):
            radar.acquire_cora_objects(self.manifest, self.metadata, link)
        self.transport.assert_not_called()

    def test_cli_local_guard_and_failed_attempt_receipt(self):
        output = self.root / "attempt"
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}), patch("sys.stderr", io.StringIO()):
            with self.assertRaises(SystemExit) as failure:
                radar.main(["--manifest", "unused.json", "--output", str(output)])
        self.assertEqual(failure.exception.code, 2)
        self.assertFalse(output.exists())
        manifest_path = self.root / "manifest.json"
        manifest_path.write_text(json.dumps(self.manifest))
        (self.root / self.manifest["source_metadata_file"]).write_bytes(self.metadata)
        with patch.object(radar, "_open_url", side_effect=OSError("synthetic transport failure")):
            with patch("sys.stdout", io.StringIO()):
                status = radar.main(["--manifest", str(manifest_path), "--output", str(output)])
        self.assertEqual(status, 1)
        attempt = json.loads((output / "attempt.json").read_text())
        self.assertEqual(attempt["execution_status"], "failed")
        self.assertEqual(attempt["error"]["type"], "OSError")
        self.assertEqual(attempt["benchmark_status"], "held")
        self.assertEqual(attempt["durable_preservation_status"], "not_received")
        self.assertFalse((output / "intake-receipt.json").exists())


class MatTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.files = {}
        self.radar = {"VitalSig": np.array([10.25, np.nan, 13.5, 14.25]),
                      "Radar": {"fs": 4.0, "t_frame": np.arange(1, 5) / 4},
                      "T_frame": .25, "Fixture": "EXPLICITLY SYNTHETIC"}
        self.reference = {"ecg_lead2": np.arange(10, dtype=np.int16),
                          "ecg_lead3": np.arange(10, dtype=np.int16) + 10,
                          "ecg_leadv1": np.arange(10, dtype=np.int16) + 20,
                          "respiration": np.arange(6, dtype=float),
                          "pleth": np.arange(3, dtype=float),
                          "Fs_ecg": 10.0, "Fs_resp": 6.0, "Fs_pleth": 3.0,
                          "BPS": 999.0, "Fixture": "EXPLICITLY SYNTHETIC"}
        self.write("Resting")
        self.write("Apnea")

    def write(self, scenario):
        for suffix, data in (("", self.radar), ("_Mindray", self.reference)):
            name = f"VS01/VS01_{scenario}{suffix}.mat"
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            savemat(path, data, do_compression=True)
            self.files[name] = path

    def test_inspection_exports_only_names_shapes_and_sampling(self):
        for name, path in self.files.items():
            result = radar.inspect_cora_mat(path, name)
            self.assertEqual(result["status"], "metadata_inspected")
            self.assertEqual(result["benchmark_status"], "held")
            self.assertFalse(result["waveform_values_exported"])
            text = json.dumps(result, allow_nan=False)
            self.assertNotIn("13.5", text)
            self.assertNotIn("999.0", text)
            self.assertNotIn("EXPLICITLY SYNTHETIC", text)
        inspected = radar.inspect_cora_mat(self.files["VS01/VS01_Resting.mat"], "VS01/VS01_Resting.mat")
        self.assertEqual(inspected["sampling"]["Radar.fs"], 4.0)
        self.assertIn({"name": "VitalSig", "shape": [1, 4], "matlab_class": "double"}, inspected["variables"])

    def test_reader_retains_arrays_and_separate_clocks_with_shared_participant(self):
        first = radar.read_cora_record(self.files, "VS01", "Resting")
        second = radar.read_cora_record(self.files, "VS01", "Apnea")
        self.assertEqual(first["participant_group_id"], second["participant_group_id"])
        self.assertNotEqual(first["recording_id"], second["recording_id"])
        np.testing.assert_equal(first["signals"]["VitalSig"], self.radar["VitalSig"])
        np.testing.assert_equal(first["signals"]["ecg_lead2"], self.reference["ecg_lead2"])
        np.testing.assert_equal(first["time_s_by_signal"]["pleth"], np.arange(1, 4) / 3)
        self.assertEqual(first["sampling_rate_hz_by_signal"]["respiration"], 6.0)
        self.assertEqual(first["signals"]["ecg_lead2"].dtype, np.dtype("int16"))
        self.assertEqual(first["units"]["VitalSig"], "mm")
        self.assertEqual(first["units"]["ecg_lead2"], "unknown")
        self.assertNotIn("BPS", first["signals"])
        self.assertFalse(first["alignment_applied"])
        self.assertFalse(first["resampled"])
        self.assertIsNone(first["clock_uncertainty_seconds"])
        self.assertEqual(first["benchmark_status"], "held")

    def test_undocumented_alias_missing_sampling_and_bad_clock_hold(self):
        self.reference["ECG"] = self.reference.pop("ecg_lead2")
        self.write("Resting")
        name = "VS01/VS01_Resting_Mindray.mat"
        result = radar.inspect_cora_mat(self.files[name], name)
        self.assertEqual(result["status"], "held")
        self.assertIn("Missing documented variable: ecg_lead2", result["issues"])
        with self.assertRaises(KeyError):
            radar.read_cora_record(self.files, "VS01", "Resting")
        self.radar["Radar"]["t_frame"] = np.ones(4)
        self.write("Resting")
        with self.assertRaises(IntegrityError):
            radar.read_cora_record(self.files, "VS01", "Resting")

    def test_invalid_sampling_and_non_mat_input_hold(self):
        self.radar["Radar"]["fs"] = np.nan
        self.write("Resting")
        name = "VS01/VS01_Resting.mat"
        self.assertEqual(radar.inspect_cora_mat(self.files[name], name)["status"], "held")
        self.files[name].write_text("synthetic unsupported format")
        self.assertEqual(radar.inspect_cora_mat(self.files[name], name)["status"], "held")


if __name__ == "__main__":
    unittest.main()
