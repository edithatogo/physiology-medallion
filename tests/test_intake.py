"""Synthetic-only functional fixtures; not physiological validation evidence."""
import csv
import hashlib
import io
import json
import ssl
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
import numpy as np
from physiology_medallion.intake import AcquisitionError, AdmissionError, IntegrityError, acquire_bidmc_objects, read_bidmc_record

BASE = "https://physionet.org/files/bidmc/1.0.0/"
ADMISSION = {"dataset_id": "physionet:bidmc", "source_version": "1.0.0", "acquisition": True}

class Response(io.BytesIO):
    def __init__(self, data, url, length=None):
        super().__init__(data)
        self.url = url
        self.headers = {"Content-Length": str(len(data) if length is None else length)}
    def geturl(self):
        return self.url

class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.payloads = {"LICENSE": b"Synthetic license\n", "README": b"Synthetic documentation\n", "bidmc_csv/bidmc_01_Signals.csv": b"Synthetic object, no patient data\n"}
        self.manifest = {"dataset_id": "physionet:bidmc", "source_version": "1.0.0", "documents": [], "objects": []}
        for path, value in self.payloads.items():
            e = {"path": path, "url": BASE + path, "sha256": hashlib.sha256(value).hexdigest()}
            self.manifest["objects" if path.startswith("bidmc_csv/") else "documents"].append(e)
    def tearDown(self):
        self.temp.cleanup()
    def response(self, url, timeout):
        return Response(self.payloads[url[len(BASE):]], url)
    def test_explicit_admission_required_before_writes(self):
        for admission in ({}, {**ADMISSION, "acquisition": False}, {**ADMISSION, "source_version": "other"}):
            with self.subTest(admission=admission), self.assertRaises(AdmissionError):
                acquire_bidmc_objects(self.manifest, self.root, admission=admission)
        self.assertEqual(list(self.root.iterdir()), [])
    def test_allowlist_hash_and_documents_are_required(self):
        entry = self.manifest["objects"][0]
        for change in ({"url": "https://example.com/data"}, {"path": "../outside"}, {"sha256": "bad"}):
            before = dict(entry)
            entry.update(change)
            with self.assertRaises(AdmissionError):
                acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION)
            entry.clear()
            entry.update(before)
        self.manifest["documents"] = []
        with self.assertRaises(AdmissionError):
            acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION)
    def test_resume_preserves_names_and_detects_corruption(self):
        with patch("physiology_medallion.intake._open_url", side_effect=self.response) as request:
            first = acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION)
            second = acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION)
        self.assertEqual(request.call_count, 3)
        self.assertEqual(first, second)
        for name, path in first.items():
            self.assertTrue(str(path).endswith(name))
            self.assertEqual(path.read_bytes(), self.payloads[name])
        first["README"].write_bytes(b"CORRUPTED SYNTHETIC CACHE")
        with patch("physiology_medallion.intake._open_url") as request, self.assertRaises(IntegrityError):
            acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION)
        request.assert_not_called()
    def test_hash_mismatch_and_per_file_bound_fail_before_publication(self):
        with patch("physiology_medallion.intake._open_url", side_effect=lambda url, timeout: Response(b"wrong", url)):
            with self.assertRaises(IntegrityError):
                acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION)
        with patch("physiology_medallion.intake._open_url", side_effect=self.response):
            with self.assertRaises(IntegrityError):
                acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION, max_file_bytes=2)
        self.assertEqual(list((self.root / "objects" / "sha256").iterdir()), [])
    def test_total_budget_and_stream_length_are_enforced(self):
        with patch("physiology_medallion.intake._open_url", side_effect=self.response):
            with self.assertRaises(IntegrityError):
                acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION, max_total_bytes=20)
        with patch("physiology_medallion.intake._open_url", side_effect=lambda url, timeout: Response(b"abc", url, 1)):
            with self.assertRaises(IntegrityError):
                acquire_bidmc_objects(self.manifest, self.root / "other", admission=ADMISSION)

    def test_transient_gateway_failure_retries_with_source_progress(self):
        events, failed = [], False
        def transport(url, timeout):
            nonlocal failed
            if not failed:
                failed = True
                raise HTTPError(url, 502, "Synthetic gateway failure", {}, None)
            return self.response(url, timeout)
        with patch("physiology_medallion.intake._open_url", side_effect=transport) as request, \
             patch("physiology_medallion.intake.time.sleep") as sleep:
            files = acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION, on_progress=events.append)
        self.assertEqual(request.call_count, 4)
        sleep.assert_called_once_with(2)
        retries = [event for event in events if event["event"] == "retrying"]
        self.assertEqual([(e["path"], e["attempt"], e["retry_delay_seconds"]) for e in retries], [("LICENSE", 1, 2)])
        self.assertEqual([e["attempt"] for e in events if e["event"] == "verified"], [2, 1, 1])
        for event in events:
            json.dumps(event, allow_nan=False)
            self.assertEqual(event["url"], BASE + event["path"])
        self.assertEqual(set(files), set(self.payloads))

    def test_retry_exhaustion_preserves_verified_objects_for_resume(self):
        events = []
        object_path = "bidmc_csv/bidmc_01_Signals.csv"
        def transport(url, timeout):
            if url == BASE + object_path:
                raise HTTPError(url, 503, "Synthetic unavailable source", {}, None)
            return self.response(url, timeout)
        with patch("physiology_medallion.intake._open_url", side_effect=transport) as request, \
             patch("physiology_medallion.intake.time.sleep") as sleep:
            with self.assertRaisesRegex(AcquisitionError, "bidmc_01_Signals.csv failed after 3"):
                acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION, on_progress=events.append)
        self.assertEqual(request.call_count, 5)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [2, 4])
        self.assertEqual(events[-1]["event"], "failed")
        self.assertEqual(events[-1]["path"], object_path)
        self.assertEqual(events[-1]["verified_objects"], 2)
        self.assertEqual(events[-1]["verified_bytes"], len(self.payloads["LICENSE"]) + len(self.payloads["README"]))
        self.assertEqual(len(list((self.root / "objects/sha256").iterdir())), 2)
        resumed = []
        with patch("physiology_medallion.intake._open_url", side_effect=self.response) as request:
            files = acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION, on_progress=resumed.append)
        request.assert_called_once_with(BASE + object_path, 60)
        self.assertEqual([e["cached"] for e in resumed if e["event"] == "verified"], [True, True, False])
        self.assertEqual(files[object_path].read_bytes(), self.payloads[object_path])

    def test_permanent_http_and_certificate_failures_are_not_retried(self):
        failures = [HTTPError(BASE + "LICENSE", status, "Synthetic permanent failure", {}, None)
                    for status in (301, 403, 404, 429, 500)]
        failures.append(URLError(ssl.SSLCertVerificationError("Synthetic untrusted certificate")))
        for failure in failures:
            with self.subTest(failure=str(failure)), \
                 patch("physiology_medallion.intake._open_url", side_effect=failure) as request, \
                 patch("physiology_medallion.intake.time.sleep") as sleep:
                with self.assertRaisesRegex(AcquisitionError, "LICENSE failed after 1"):
                    acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION, on_progress=lambda event: None)
                self.assertEqual(request.call_count, 1)
                sleep.assert_not_called()
        self.assertEqual(list((self.root / "objects/sha256").iterdir()), [])

    def test_hash_and_admission_failures_remain_strict_without_retry(self):
        for response, expected in ((Response(b"wrong", BASE + "LICENSE"), IntegrityError),
                                   (Response(self.payloads["LICENSE"], "https://example.com/unadmitted"), AdmissionError)):
            events = []
            with patch("physiology_medallion.intake._open_url", return_value=response) as request, \
                 patch("physiology_medallion.intake.time.sleep") as sleep:
                with self.assertRaisesRegex(expected, "LICENSE"):
                    acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION, on_progress=events.append)
                self.assertEqual(request.call_count, 1)
                sleep.assert_not_called()
            self.assertEqual(events[-1]["event"], "failed")
            self.assertEqual(events[-1]["verified_objects"], 0)
        self.assertEqual(list((self.root / "objects/sha256").iterdir()), [])

    def test_stream_timeout_discards_partial_bytes_before_retry(self):
        class InterruptedResponse(Response):
            def read(self, size=-1):
                if self.tell():
                    raise TimeoutError("Synthetic midstream timeout")
                return super().read(3)
        responses = [InterruptedResponse(self.payloads["LICENSE"], BASE + "LICENSE")]
        def transport(url, timeout):
            if responses:
                return responses.pop()
            self.assertFalse(list((self.root / "objects/sha256").glob(".partial-*")))
            return self.response(url, timeout)
        with patch("physiology_medallion.intake._open_url", side_effect=transport) as request, \
             patch("physiology_medallion.intake.time.sleep") as sleep:
            files = acquire_bidmc_objects(self.manifest, self.root, admission=ADMISSION, on_progress=lambda event: None)
        self.assertEqual(request.call_count, 4)
        sleep.assert_called_once_with(2)
        self.assertEqual(files["LICENSE"].read_bytes(), self.payloads["LICENSE"])
        self.assertFalse(list((self.root / "objects/sha256").glob(".partial-*")))

class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.files = {}
        self.write("Fix.txt", "\n".join([
            "bidmc_01", "Signals: RESP; PLETH; II", "Signals sampling frequency: 125 Hz",
            "Numerics: HR; PULSE; RESP; SpO2", "Numerics sampling frequency: 1 Hz",
            "MIMIC II matched wdb ID: s99999", "MIMIC II data segment: 2600-01-01-00-00",
            "Fixture: explicitly synthetic; no patient data",
        ]))
        self.write_csv("Signals.csv", ["Time [s]", "RESP", "PLETH", "II"],
                       [[i / 125, .1, "NaN" if i == 4 else .2, .3] for i in range(501)])
        self.write_csv("Numerics.csv", ["Time [s]", "HR", "PULSE", "RESP", "SpO2"],
                       [[i, "" if i == 1 else 60, 60, 15, 99] for i in range(5)])
        self.write_csv("Breaths.csv", ["breaths ann1 [signal sample no]", "breaths ann2 [signal sample no]"],
                       [[125, 126], [250, 251], [375, "NaN"]])
    def tearDown(self):
        self.temp.cleanup()
    def write(self, suffix, text):
        path = self.root / ("bidmc_01_" + suffix)
        path.write_text(text)
        self.files["bidmc_csv/bidmc_01_" + suffix] = path
    def write_csv(self, suffix, header, rows):
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)
        self.write(suffix, stream.getvalue())
    def test_preserves_timing_missingness_and_source_identity(self):
        rec = read_bidmc_record(self.files, "01")
        self.assertEqual(rec["participant_id"], "physionet:bidmc:subject:s99999")
        self.assertEqual(rec["participant_group_id"], rec["participant_id"])
        self.assertEqual(rec["source_role"], "clinical_reference_only")
        np.testing.assert_array_equal(rec["time_s"], np.arange(501) / 125)
        np.testing.assert_array_equal(rec["breaths"]["annotator_1"], [1, 2, 3])
        self.assertEqual(rec["missingness"]["signals"]["PLETH"], 1)
        self.assertEqual(rec["missingness"]["numerics"]["HR"], 1)
        self.assertFalse(rec["timing"]["interpolated"])
        self.assertIsNone(rec["clock_uncertainty_seconds"])
        self.assertIsNone(rec["timing"]["annotation_sample_origin"])
        self.assertEqual(rec["timing"]["annotation_possible_constant_offset_seconds"], .008)
        self.assertEqual(rec["units"]["signals"]["PLETH"], "unknown")
    def test_chosen_annotation_origin_is_not_claimed_verified(self):
        rec = read_bidmc_record(self.files, 1, annotation_sample_origin=1)
        np.testing.assert_allclose(rec["breaths"]["annotator_1"], [.992, 1.992, 2.992])
        self.assertFalse(rec["timing"]["annotation_origin_source_verified"])
        np.testing.assert_array_equal(rec["breath_sample_numbers"]["annotator_1"], [125, 250, 375])
    def test_timestamp_gaps_preserved_without_interpolation(self):
        rows = [[i / 125 + (1 if i >= 125 else 0), .1, .2, .3] for i in range(501)]
        self.write_csv("Signals.csv", ["Time [s]", "RESP", "PLETH", "II"], rows)
        rec = read_bidmc_record(self.files, 1)
        self.assertEqual(rec["timing"]["signal_gap_count"], 1)
        self.assertEqual(rec["breaths"]["annotator_1"][0], 2)
        self.assertIsNone(rec["timing"]["annotation_possible_constant_offset_seconds"])
        self.assertAlmostEqual(rec["timing"]["annotation_possible_max_offset_seconds"], 1.008)
    def test_missing_subject_blocks_analytical_admission(self):
        path = self.files["bidmc_csv/bidmc_01_Fix.txt"]
        path.write_text(path.read_text().replace("MIMIC II matched wdb ID: s99999", "MIMIC II matched wdb ID: unknown"))
        with self.assertRaises(AdmissionError):
            read_bidmc_record(self.files, 1)
    def test_nonfinite_unordered_time_and_infinite_values_rejected(self):
        for times in ([0, 0], [0, "NaN"], [1, 0]):
            self.write_csv("Signals.csv", ["Time [s]", "RESP", "PLETH", "II"], [[t, .1, .2, .3] for t in times])
            with self.subTest(times=times), self.assertRaises(IntegrityError):
                read_bidmc_record(self.files, 1)
        self.write_csv("Signals.csv", ["Time [s]", "RESP", "PLETH", "II"], [[0, "inf", 1, 2], [.008, 0, 1, 2]])
        with self.assertRaises(IntegrityError):
            read_bidmc_record(self.files, 1)
    def test_annotation_schema_and_fractional_indices_rejected(self):
        self.write_csv("Breaths.csv", ["time", "event"], [[1, 1]])
        with self.assertRaises(IntegrityError):
            read_bidmc_record(self.files, 1)
        self.write_csv("Breaths.csv", ["breaths ann1 [signal sample no]", "breaths ann2 [signal sample no]"], [[1.5, 1]])
        with self.assertRaises(IntegrityError):
            read_bidmc_record(self.files, 1)

if __name__ == "__main__":
    unittest.main()
