"""Synthetic software integration only: no physiological downloads or analysis."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import numpy as np
import pyarrow.parquet as pq

from physiology_medallion import pipeline as p


def synthetic_record():
    """Generated sinusoids exercise the BIDMC adapter's output contract."""
    t = np.arange(60001, dtype=float) / 125
    labels = np.arange(625, 60000, 625, dtype=float)
    participant = "physionet:bidmc:subject:s99999"
    return {"record_id": "01", "recording_id": "physionet:bidmc:1.0.0:record:01",
        "participant_id": participant, "participant_group_id": participant,
        "session_id": participant + ":session:2999-01-01-00-00", "dataset_id": "physionet:bidmc",
        "source_version": "1.0.0", "source_role": "clinical_reference_only", "time_s": t,
        "signals": {"RESP": np.sin(2 * np.pi * .2 * t), "PLETH": np.sin(2 * np.pi * 1.2 * t),
                    "II": np.sin(2 * np.pi * 1.5 * t)},
        "nominal_sample_rate_hz": 125.0, "numeric_nominal_sample_rate_hz": 1.0,
        "numerics_time_s": np.arange(481, dtype=float),
        "numerics": {"HR": np.full(481, 90.0), "PULSE": np.full(481, 72.0),
                     "RESP": np.full(481, 12.0), "SpO2": np.full(481, 98.0)},
        "breaths": {"annotator_1": t[labels.astype(int)], "annotator_2": t[labels.astype(int)]},
        "breath_sample_numbers": {"annotator_1": labels.copy(), "annotator_2": labels.copy()},
        "units": {"numerics": {"HR": "beats/min", "PULSE": "pulses/min", "RESP": "breaths/min", "SpO2": "%"}},
        "missingness": {}, "timing": {"annotation_sample_origin": None, "resampled": False},
        "limitations": ["Generated software fixture; not measured physiological observations."]}


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.params = json.loads((p.ROOT / "experiments/bidmc-rates-v1/parameters.json").read_text())
        self.context = {"repository": "synthetic/software-fixture", "github_run_id": "123",
            "github_run_attempt": "1", "run_url": "https://github.com/synthetic/software-fixture/actions/runs/123/attempts/1",
            "job": "synthetic-fixture", "execution_mode": "synthetic_software_fixture"}

    def freeze(self, output, attempt="synthetic-attempt"):
        output.mkdir()
        with patch.object(p, "_source_revision", return_value="a" * 64):
            return p._freeze(p.ROOT, output, self.context, attempt)

    def test_actions_gate_precedes_output_or_acquisition(self):
        output = self.root / "refused"
        with patch.dict("os.environ", {}, clear=True), patch.object(p, "acquire_bidmc_objects") as acquire:
            with self.assertRaises(p.AdmissionError):
                p.run_pipeline(output, self.root / "cache")
        self.assertFalse(output.exists())
        acquire.assert_not_called()

    def test_native_tables_windows_summary_and_shared_verifier(self):
        output = self.root / "integration"
        state = self.freeze(output)
        record = synthetic_record()
        record["signals"]["PLETH"][1] = np.nan
        record["signals"]["UNDOCUMENTED"] = np.zeros_like(record["time_s"])
        qc = p.write_silver(record, p._source_entries(state["inputs"]), output, state)
        self.assertTrue(qc["recording_schema_valid"])
        wave = pq.read_table(output / "silver/bidmc_01/waveforms.parquet")
        np.testing.assert_array_equal(wave["time_s"].to_numpy(), record["time_s"])
        self.assertEqual(wave["PLETH"].null_count, 1)
        self.assertEqual(wave["time_s"][-1].as_py(), 480.0)
        metadata = json.loads((output / "silver/bidmc_01/recording.json").read_text())
        self.assertTrue(all(c["timing_uncertainty_seconds"] is None for c in metadata["clocks"]))
        self.assertEqual(metadata["group_id"], record["participant_id"])
        pulse = next(c for c in metadata["channels"] if c["id"].endswith(":numeric:PULSE"))
        self.assertEqual(pulse["measurement_semantics"], "pulse_rate")
        self.assertEqual(pulse["value_origin"], "instrument_estimated")
        unknown = next(c for c in metadata["channels"] if c["id"].endswith(":waveform:UNDOCUMENTED"))
        self.assertEqual(unknown["measurement_semantics"], "other")
        self.assertTrue(unknown["sensor_id"].endswith(":unknown"))
        rows = p.evaluate_record(record, self.params)
        self.assertEqual(len(rows), 8 * 6 * 2)
        rejected = [r for r in rows if r["endpoint"] == "contact_ppg_pulse_vs_monitor_pulse" and r["start_s"] == 0]
        self.assertTrue(all(r["estimate_bpm"] is None and r["estimate_reason"] == "nonfinite_samples" for r in rejected))
        summary = p.summarize_windows(rows, self.params)
        self.assertEqual(len(summary["results"]), 12)
        rr = next(r for r in summary["results"] if r["endpoint"] == "impedance_rr_consensus" and r["method"] == "spectral")
        self.assertEqual(rr["all_windows"], 8)
        self.assertEqual(rr["participants"], 1)
        self.assertIsNone(rr["participant_cluster_mae_ci95"])
        p._write_json(output / "gold/windows.json", {"schema_version": 1, "windows": rows})
        p._write_json(output / "gold/summary.json", summary)
        body = {"attempt_id": "synthetic-attempt", "run_id": state["run_id"], "failure": None,
                "execution_status": "passed", "execution": self.context,
                "scope": "Synthetic software integration only; no real source acquisition or analysis"}
        p._write_json(output / "execution-receipt.json", body)
        final = p._finish(output, state, body, time.perf_counter())
        self.assertEqual(final["execution_status"], "passed", final)
        verification = json.loads((output / "verification.json").read_text())
        self.assertTrue(verification["envelope_valid"])
        self.assertFalse(verification["durable_retention_verified"])
        self.assertFalse(any(".parquet" in item["locator"] for item in verification["local_artifacts"]))
        envelope = json.loads((output / "envelope.json").read_text())
        (output / "artifact-manifest.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            state["shared"].verify_artifacts(envelope, output)

    def test_numeric_threshold_invalid_counts_and_irregular_grid(self):
        record = synthetic_record()
        record["numerics"]["PULSE"][:6] = np.nan
        result = p.numeric_reference(record, "PULSE", 0, self.params)
        self.assertEqual(result["reference_bpm"], 72)
        self.assertEqual(result["numeric_valid_count"], 54)
        self.assertEqual(result["numeric_invalid_count"], 6)
        record["numerics"]["PULSE"][6] = 0
        self.assertIsNone(p.numeric_reference(record, "PULSE", 0, self.params)["reference_bpm"])
        record["numerics"]["PULSE"][:] = 72
        record["numerics_time_s"][1] += .1
        self.assertEqual(p.numeric_reference(record, "PULSE", 0, self.params)["reference_reason"],
                         "irregular_numeric_timestamps")

    def test_origin_boundary_sensitivity_and_disagreement_retained(self):
        record = synthetic_record()
        labels = np.array([5, 11, 17, 23, 29, 35, 41, 47, 53, 60], dtype=float) * 125
        for name in record["breaths"]:
            record["breath_sample_numbers"][name] = labels.copy()
            record["breaths"][name] = record["time_s"][labels.astype(int)]
        rows = p.evaluate_record(record, self.params)
        first = {r["endpoint"]: r for r in rows if r["start_s"] == 0 and r["method"] == "spectral"}
        self.assertAlmostEqual(first["impedance_rr_consensus"]["reference_bpm"], 10)
        self.assertAlmostEqual(first["impedance_rr_origin1_consensus"]["reference_bpm"], 540 / 55)
        record["breaths"]["annotator_2"] = np.arange(3, 480, 3.0)
        rows = p.evaluate_record(record, self.params)
        primary = next(r for r in rows if r["start_s"] == 0 and r["endpoint"] == "impedance_rr_consensus")
        self.assertEqual(primary["reference_reason"], "annotator_disagreement")
        self.assertIsNone(primary["reference_bpm"])
        self.assertIsNotNone(primary["estimate_bpm"])
        self.assertEqual(len(rows), 96)

    def test_definition_identity_stable_across_attempts(self):
        first = self.freeze(self.root / "first", "attempt-one")
        second = self.freeze(self.root / "second", "attempt-two")
        self.assertEqual(first["run_id"], second["run_id"])
        changed = copy.deepcopy(first["definition"])
        changed["parameters"]["sha256"] = "b" * 64
        self.assertNotEqual(first["run_id"], first["shared"].definition_id(changed))

    def test_failed_acquisition_retains_verified_failure_receipt(self):
        output = self.root / "failed-attempt"
        def failing_acquisition(*args, **kwargs):
            self.assertTrue((output / "definition.json").is_file())
            self.assertTrue((output / "start-receipt.json").is_file())
            raise p.IntegrityError("Deliberate synthetic acquisition failure")
        with patch.object(p, "_actions_context", return_value=self.context), \
             patch.object(p, "_source_revision", return_value="a" * 64), \
             patch.object(p, "acquire_bidmc_objects", side_effect=failing_acquisition):
            result = p.run_pipeline(output, self.root / "unused-cache")
        self.assertEqual(result["execution_status"], "failed")
        self.assertEqual(result["failure"]["stage"], "acquisition")
        self.assertEqual(result["verification_status"], "passed")
        envelope = json.loads((output / "envelope.json").read_text())
        self.assertEqual(envelope["attempt"]["execution_status"], "failed")
        self.assertEqual(envelope["attempt"]["scientific_status"], "not_assessed")
        self.assertEqual(envelope["attempt"]["publication_status"], "not_published")
        with self.assertRaises(FileExistsError), patch.object(p, "_actions_context", return_value=self.context):
            p.run_pipeline(output, self.root / "unused-cache")

    def test_later_record_failure_retains_completed_record_windows(self):
        output = self.root / "partial-attempt"
        with patch.object(p, "_actions_context", return_value=self.context), \
             patch.object(p, "_source_revision", return_value="a" * 64), \
             patch.object(p, "acquire_bidmc_objects", return_value={}), \
             patch.object(p, "_bronze", return_value={}), \
             patch.object(p, "read_bidmc_record", side_effect=[synthetic_record(),
                 p.IntegrityError("Synthetic second record unavailable")]):
            result = p.run_pipeline(output, self.root / "unused-cache")
        self.assertEqual(result["execution_status"], "failed")
        self.assertEqual(result["records_processed"], 1)
        self.assertEqual(result["comparison_rows"], 96)
        partial = json.loads((output / "gold/by_record/bidmc_01.json").read_text())
        self.assertEqual(len(partial["windows"]), 96)
        self.assertFalse((output / "gold/summary.json").exists())
        inventory = json.loads((output / "artifact-manifest.json").read_text())
        self.assertIn("gold/by_record/bidmc_01.json", {item["path"] for item in inventory["files"]})
        self.assertEqual(result["verification_status"], "passed")


    def test_denied_or_unknown_analysis_blocks_acquisition_and_estimation(self):
        freeze = p._freeze
        for index, disposition in enumerate(("denied", None, True, "eligible")):
            with self.subTest(disposition=disposition):
                def denied(*args, **kwargs):
                    state = freeze(*args, **kwargs)
                    state["admission"]["analysis"] = disposition
                    return state
                with patch.object(p, "_actions_context", return_value=self.context), \
                     patch.object(p, "_source_revision", return_value="a" * 64), \
                     patch.object(p, "_freeze", side_effect=denied), \
                     patch.object(p, "acquire_bidmc_objects") as acquire, \
                     patch.object(p, "read_bidmc_record") as read:
                    result = p.run_pipeline(self.root / f"denied-{index}", self.root / "unused")
                self.assertEqual(result["execution_status"], "failed")
                self.assertEqual(result["failure"]["stage"], "analytical_admission")
                acquire.assert_not_called()
                read.assert_not_called()

    def test_verified_partial_acquisition_is_preserved_in_failed_attempt(self):
        output, cache = self.root / "partial-source", self.root / "cache"
        payload = b"Synthetic source licence fixture, no physiological observations.\n"
        digest = hashlib.sha256(payload).hexdigest()
        entries = {"LICENSE": {"sha256": digest}, "README": {"sha256": "b" * 64}}
        def partial_acquisition(*args, **kwargs):
            source = cache / "sources/physionet-bidmc/1.0.0/LICENSE"
            source.parent.mkdir(parents=True)
            source.write_bytes(payload)
            kwargs["on_progress"]({"event": "verified", "path": "LICENSE", "sha256": digest})
            kwargs["on_progress"]({"event": "failed", "path": "README", "attempt": 3})
            raise RuntimeError("Synthetic retry budget exhausted for README")
        with patch.object(p, "_actions_context", return_value=self.context), \
             patch.object(p, "_source_revision", return_value="a" * 64), \
             patch.object(p, "_source_entries", return_value=entries), \
             patch.object(p, "acquire_bidmc_objects", side_effect=partial_acquisition):
            result = p.run_pipeline(output, cache)
        self.assertEqual(result["source_objects_preserved"], 1)
        self.assertFalse(result["source_acquisition_completed"])
        self.assertEqual(result["records_processed"], 0)
        self.assertEqual(result["execution_status"], "failed")
        self.assertEqual(result["verification_status"], "passed")
        self.assertEqual((output / "bronze/physionet-bidmc/1.0.0/LICENSE").read_bytes(), payload)
        events = [json.loads(line) for line in (output / "acquisition-events.jsonl").read_text().splitlines()]
        self.assertEqual([event["event"] for event in events], ["verified", "failed"])
        inventory = json.loads((output / "artifact-manifest.json").read_text())
        self.assertIn("bronze/physionet-bidmc/1.0.0/LICENSE", {item["path"] for item in inventory["files"]})
        with self.assertRaises(p.IntegrityError):
            p._bronze({"LICENSE": cache / "sources/physionet-bidmc/1.0.0/LICENSE"}, entries, output)

if __name__ == "__main__":
    unittest.main()
