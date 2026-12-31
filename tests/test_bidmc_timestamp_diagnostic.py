"""Synthetic fixtures only; these tests provide no observed BIDMC timing evidence."""
from __future__ import annotations

import csv
from decimal import Decimal
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("time_diagnostic", ROOT / "scripts/bidmc_timestamp_diagnostic.py")
diagnostic = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(diagnostic)


def hash_bytes(value):
    return hashlib.sha256(value).hexdigest()


def fixture_csv(times, header=("Time [s]", "SYNTHETIC_CHANNEL")):
    text = io.StringIO(newline="")
    writer = csv.writer(text)
    writer.writerow(header)
    for value in times:
        writer.writerow([value, "WAVEFORM_SENTINEL_MUST_NOT_BE_EXPORTED"])
    return text.getvalue().encode()


class TimeColumnTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.protocol = json.loads((ROOT / diagnostic.PROTOCOL).read_bytes())

    def tearDown(self):
        self.temp.cleanup()

    def inspect(self, times):
        path = self.root / "synthetic.csv"
        payload = fixture_csv(times)
        path.write_bytes(payload)
        result = diagnostic.inspect_time_column(path, self.protocol)
        self.assertEqual(path.read_bytes(), payload)
        self.assertNotIn("WAVEFORM_SENTINEL", json.dumps(result))
        return result

    def test_exact_125_hz_and_original_time_string_hash(self):
        times = [" 0.000 ", "0.008", "0.016", "0.024"]
        result = self.inspect(times)
        counts = result["counts"]
        self.assertEqual((counts["finite"], counts["nominal_interval_pairs"], counts["positive"]), (4, 3, 3))
        self.assertEqual(result["examples"]["first"][0]["time_string"], " 0.000 ")
        digest = hashlib.sha256(b"BIDMC-time-column-v1\0")
        for value in times:
            data = value.encode()
            digest.update(b"\1" + len(data).to_bytes(8, "big") + data)
        self.assertEqual(result["time_string_column_sha256"], digest.hexdigest())
        residual = result["nominal_sampling_comparison"]["residual_seconds"]
        self.assertEqual((float(residual["minimum_seconds"]), float(residual["maximum_seconds"])), (0, 0))

    def test_duplicate_printed_times_produce_hypothesis_without_repair(self):
        result = self.inspect(["0.00", "0.01", "0.02", "0.02", "0.03", "0.04"])
        self.assertEqual((result["counts"]["equal"], result["counts"]["positive"]), (1, 4))
        self.assertEqual(result["examples"]["equal"][0]["current"]["time_string"], "0.02")
        model = result["nominal_sampling_comparison"]
        self.assertEqual(model["status"], "hypothesis_only_not_a_derived_clock")
        rounding = {item["quantum_seconds"]: item for item in model["candidate_rounding_counts"]}
        self.assertEqual(rounding["0.01"]["within_half_quantum"], 6)
        self.assertLess(rounding["0.001"]["within_half_quantum"], 6)
        self.assertEqual(result["scientific_status"], "not_assessed")

    def test_nonfinite_invalid_and_missing_times_break_adjacency(self):
        result = self.inspect(["0.000", "NaN", "0.008", "0.004", "0.004", "bad", "0.020", "Inf", "na", "0.024"])
        counts = result["counts"]
        self.assertEqual((counts["finite"], counts["nonfinite"], counts["invalid"], counts["missing_time_field"]), (6, 2, 1, 1))
        self.assertEqual((counts["adjacent_finite_pairs"], counts["equal"], counts["decreasing"]), (2, 1, 1))
        self.assertEqual(result["examples"]["decreasing"][0]["current"]["data_record_index"], 3)
        self.assertEqual(result["examples"]["nonfinite"][1]["time_string"], "Inf")

    def test_decimal_and_binary64_collisions_are_distinguished(self):
        result = self.inspect(["1.00000000000000001", "1.00000000000000002"])
        self.assertEqual((result["counts"]["positive"], result["counts"]["equal"], result["counts"]["binary64_equal"]), (1, 0, 1))

    def test_printed_precision_exponents_and_bounded_histogram(self):
        self.protocol["bounds"]["max_histogram_keys"] = 1
        self.protocol["bounds"]["max_examples_per_kind"] = 2
        result = self.inspect(["0e0", "8e-3", "+0.0160", "0.024", "0.032"])
        self.assertEqual(len(result["examples"]["first"]), 2)
        self.assertEqual(len(result["examples"]["last"]), 2)
        hist = result["printed_representation_histograms"]["format"]
        self.assertEqual(hist, {"counts": {"scientific": 2}, "overflow_observations": 3})

    def test_absent_time_fields_blank_rows_and_width_observations(self):
        path = self.root / "synthetic.csv"
        path.write_text("A,B, Time [s] \nx,y,0.000\n\nx\nx,y,0.008,EXTRA_CHANNEL_VALUE\n")
        result = diagnostic.inspect_time_column(path, self.protocol)
        counts = result["counts"]
        self.assertEqual((counts["data_records"], counts["blank_records"], counts["row_width_mismatch"]), (3, 1, 2))
        self.assertEqual(counts["missing_time_field"], 1)
        self.assertEqual(counts["adjacent_finite_pairs"], 0)
        self.assertEqual(result["time_column_index"], 2)
        self.assertNotIn("EXTRA_CHANNEL_VALUE", json.dumps(result))

    def test_numeric_and_record_bounds_are_explicit(self):
        result = self.inspect(["0" * 129, "1e13", "1000000001", "0.008"])
        self.assertEqual(result["counts"]["numeric_limit_exceeded"], 3)
        first = result["examples"]["first"][0]
        self.assertNotIn("time_string", first)
        self.assertTrue(first["time_string_omitted_due_to_bound"])
        self.protocol["bounds"]["max_data_records_per_file"] = 2
        with self.assertRaisesRegex(diagnostic.DiagnosticError, "data_record_limit"):
            self.inspect(["0", ".008", ".016"])

    def test_missing_or_duplicate_time_header_is_rejected(self):
        path = self.root / "synthetic.csv"
        for header in ("OTHER,CHANNEL", "Time [s], Time [s]"):
            path.write_text(header + "\n0,0\n")
            with self.assertRaisesRegex(diagnostic.DiagnosticError, "time_column_missing_ambiguous"):
                diagnostic.inspect_time_column(path, self.protocol)

    def test_fixed_five_significant_digit_rule_across_precision_transition(self):
        times = [format(index / 125, ".5g") for index in range(60_001)]
        result = self.inspect(times)
        hypothesis = result["fixed_exporter_hypothesis"]
        self.assertEqual(result["kind"], "waveform")
        self.assertEqual(hypothesis["numeric_matches"], len(times))
        self.assertEqual((hypothesis["unexplained_mismatch_count"], hypothesis["binary64_reference_disagreements"]), (0, 0))
        self.assertGreater(result["counts"]["equal"], 0)
        self.assertTrue(result["inclusive_endpoint_count_hypothesis"]["row_count_matches"])
        self.assertEqual(result["examples"]["last"][-1]["time_string"], "480")
        self.assertEqual(result["counts"]["data_records"], 60_001)
        self.assertEqual(diagnostic.five_significant_decimal(Decimal("100.005")), Decimal("100.00"))
        self.assertEqual(diagnostic.five_significant_decimal(Decimal("100.015")), Decimal("100.02"))

    def test_fixed_rule_detects_changes_gaps_duplicates_and_origin_reset(self):
        for times in (["0", ".008", ".024"], ["0", ".008", ".008", ".016"],
                      ["0", ".008", "0"], ["1", "1.008", "1.016"], ["0", "NaN", ".016"]):
            with self.subTest(times=times):
                result = self.inspect(times)
                self.assertGreater(result["fixed_exporter_hypothesis"]["unexplained_mismatch_count"], 0)

    def test_numeric_clock_is_reported_separately_without_waveform_formatter_rule(self):
        path = self.root / "synthetic-numerics.csv"
        path.write_bytes(fixture_csv(["0", "1", "2", "3"]))
        result = diagnostic.inspect_time_column(path, self.protocol, kind="numerics")
        self.assertEqual(result["kind"], "numerics")
        self.assertEqual(result["nominal_sampling_hz"], 1)
        self.assertEqual(result["counts"]["nominal_interval_pairs"], 3)
        self.assertEqual(result["fixed_exporter_hypothesis"]["status"], "not_applied_to_upstream_rounded_numeric_clock")
        self.assertEqual(result["inclusive_endpoint_count_hypothesis"]["expected_rows"], 481)


class CacheAndReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name) / "repo"
        self.cache = Path(self.temp.name) / "cache"
        self.output = Path(self.temp.name) / "output"
        for name in diagnostic.DEFINITION_FILES:
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        self.manifest = json.loads((ROOT / diagnostic.INPUTS).read_bytes())
        self.protocol = json.loads((ROOT / diagnostic.PROTOCOL).read_bytes())
        entries = self.manifest["documents"] + self.manifest["objects"] + [self.manifest["upstream_manifest"]]
        for entry in entries:
            name = entry.get("path", "SHA256SUMS.txt")
            data = (fixture_csv(["0.00", "0.01", "0.02", "0.02"]) if name.endswith("_Signals.csv") else
                    fixture_csv(["0", "1", "2", "3"]) if name.endswith("_Numerics.csv") else
                    f"SYNTHETIC ONLY: {name}\n".encode())
            entry["sha256"] = hash_bytes(data)
            if "bytes" in entry:
                entry["bytes"] = len(data)
            content = self.cache / "objects/sha256" / entry["sha256"]
            original = self.cache / "sources/physionet-bidmc/1.0.0" / name
            for target in (content, original):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        self.admission = json.loads((ROOT / diagnostic.ADMISSION).read_bytes())
        self.sync_definition()
        self.context = {"repository": "edithatogo/physiology-medallion", "source_revision": "a" * 40,
                        "github_sha": "b" * 40, "run_id": "123", "run_attempt": "2",
                        "cache_step_outcome": "success", "cache_matched_key": self.protocol["cache_prefix"] + "older-attempt",
                        "fixture": "SYNTHETIC_ONLY"}

    def tearDown(self):
        self.temp.cleanup()

    def sync_definition(self):
        for name, data in ((diagnostic.INPUTS, self.manifest), (diagnostic.ADMISSION, self.admission)):
            (self.repo / name).write_text(json.dumps(data))
        self.protocol["inputs_sha256"] = diagnostic._sha256(self.repo / diagnostic.INPUTS)
        self.protocol["admission_sha256"] = diagnostic._sha256(self.repo / diagnostic.ADMISSION)
        input_hash = hashlib.sha256((self.repo / diagnostic.INPUTS).read_bytes()).digest()
        self.protocol["cache_prefix"] = "bidmc-bronze-v2-" + hashlib.sha256(input_hash).hexdigest() + "-"
        (self.repo / diagnostic.PROTOCOL).write_text(json.dumps(self.protocol))

    def execute(self):
        with patch.object(diagnostic, "_actions_context", return_value=self.context), \
             patch("physiology_medallion.intake._open_url", side_effect=AssertionError("network forbidden")) as network:
            code = diagnostic.execute(self.repo, self.cache, self.output)
        network.assert_not_called()
        return code

    def test_full_synthetic_cache_execution_has_hash_bound_metadata_only_receipts(self):
        before = {str(p): hash_bytes(p.read_bytes()) for p in self.cache.rglob("*") if p.is_file()}
        self.assertEqual(self.execute(), 0)
        receipt = json.loads((self.output / "execution-receipt.json").read_bytes())
        self.assertEqual((receipt["status"], receipt["inspected_time_columns"]), ("executed", 106))
        self.assertEqual(receipt["per_kind"]["waveform"]["observed_equal_pairs"], 53)
        self.assertEqual(receipt["per_kind"]["numerics"]["observed_equal_pairs"], 0)
        self.assertEqual(receipt["scientific_status"], "not_assessed")
        self.assertEqual(receipt["execution"]["source_revision"], "a" * 40)
        definition = json.loads((self.output / "definition.json").read_bytes())
        identity = definition.pop("definition_id")
        self.assertEqual(identity, hash_bytes(diagnostic._json_bytes(definition)))
        self.assertEqual(identity, receipt["definition_id"])
        verified = json.loads((self.output / "cache-verification.json").read_bytes())
        self.assertEqual(len(verified["verified_objects"]), 218)
        inventory = json.loads((self.output / "output-inventory.json").read_bytes())
        for entry in inventory["files"]:
            payload = (self.output / entry["path"]).read_bytes()
            self.assertEqual((hash_bytes(payload), len(payload)), (entry["sha256"], entry["bytes"]))
        files = [p for p in self.output.rglob("*") if p.is_file()]
        self.assertTrue(all(p.suffix == ".json" for p in files))
        self.assertLess(sum(p.stat().st_size for p in files), self.protocol["bounds"]["max_output_bundle_bytes"])
        self.assertNotIn("WAVEFORM_SENTINEL", "".join(p.read_text() for p in files))
        self.assertEqual(before, {str(p): hash_bytes(p.read_bytes()) for p in self.cache.rglob("*") if p.is_file()})

    def test_incomplete_or_corrupt_cache_fails_before_any_time_inspection(self):
        original = self.cache / "sources/physionet-bidmc/1.0.0/README"
        original.write_bytes(b"CORRUPT SYNTHETIC CACHE")
        with patch.object(diagnostic, "inspect_time_column", side_effect=AssertionError("must not inspect")) as inspect:
            self.assertEqual(self.execute(), 1)
        inspect.assert_not_called()
        receipt = json.loads((self.output / "execution-receipt.json").read_bytes())
        self.assertEqual(receipt["phase"], "cache_verification")
        self.assertEqual(receipt["error_code"], "cached_source_sha256_or_size_mismatch")
        verified = json.loads((self.output / "cache-verification.json").read_bytes())
        self.assertEqual((verified["status"], verified["current_source_path"]), ("failed", "README"))
        self.assertEqual(len(verified["verified_objects"]), 1)

    def test_cache_miss_or_wrong_key_creates_failure_receipt_without_source_acquisition(self):
        self.context["cache_matched_key"] = "wrong-input-key"
        self.assertEqual(self.execute(), 1)
        receipt = json.loads((self.output / "execution-receipt.json").read_bytes())
        self.assertEqual(receipt["error_code"], "required_original_input_cache_not_restored")
        self.assertFalse((self.output / "time-column-qc.json").exists())

    def test_cache_symlinks_and_missing_objects_are_not_promoted(self):
        original = self.cache / "sources/physionet-bidmc/1.0.0/README"
        original.unlink()
        with self.assertRaisesRegex(diagnostic.DiagnosticError, "missing_cache"):
            diagnostic.verify_cache(self.manifest, self.admission, self.cache, self.protocol, {})
        original.symlink_to(self.cache / "objects/sha256" / self.manifest["documents"][1]["sha256"])
        with self.assertRaisesRegex(diagnostic.DiagnosticError, "symlink_in_cache"):
            diagnostic.verify_cache(self.manifest, self.admission, self.cache, self.protocol, {})

    def test_original_identity_admission_and_frozen_hashes_are_required(self):
        for changed in ({**self.manifest, "record_ids": ["01"]},
                        {**self.manifest, "objects": self.manifest["objects"][:-1]}):
            with self.assertRaisesRegex(diagnostic.DiagnosticError, "original_218_object_set"):
                diagnostic.verify_cache(changed, self.admission, self.cache, self.protocol, {})
        with self.assertRaises(ValueError):
            diagnostic.verify_cache(self.manifest, {**self.admission, "acquisition": False}, self.cache, self.protocol, {})
        (self.repo / diagnostic.INPUTS).write_bytes((self.repo / diagnostic.INPUTS).read_bytes() + b" ")
        self.assertEqual(self.execute(), 1)
        self.assertEqual(json.loads((self.output / "execution-receipt.json").read_bytes())["error_code"], "frozen_definition_input_binding_mismatch")

    def test_partial_file_failure_is_retained_and_later_files_are_inspected(self):
        inspect = diagnostic.inspect_time_column
        def inspect_fixture(path, protocol, *, kind):
            if path.name == "bidmc_02_Signals.csv":
                raise diagnostic.DiagnosticError("synthetic_parse_failure")
            return inspect(path, protocol, kind=kind)
        with patch.object(diagnostic, "inspect_time_column", side_effect=inspect_fixture):
            self.assertEqual(self.execute(), 1)
        receipt = json.loads((self.output / "execution-receipt.json").read_bytes())
        self.assertEqual((receipt["status"], receipt["inspected_time_columns"], receipt["failed_time_columns"]), ("partial", 105, 1))
        self.assertEqual(receipt["per_kind"]["waveform"]["inspected_files"], 52)
        self.assertEqual(receipt["per_kind"]["numerics"]["inspected_files"], 53)
        qc = json.loads((self.output / "time-column-qc.json").read_bytes())
        self.assertEqual((len(qc["records"]), qc["records"][1]["error_code"]), (106, "synthetic_parse_failure"))

    def test_reusing_output_attempt_is_refused(self):
        self.output.mkdir()
        with self.assertRaisesRegex(diagnostic.DiagnosticError, "attempt_output_already_exists"):
            self.execute()


class ExecutionBoundaryTests(unittest.TestCase):
    def test_live_entry_requires_actions_and_explicit_repository_context(self):
        with patch.dict(os.environ, {}, clear=True), self.assertRaisesRegex(diagnostic.DiagnosticError, "requires_repository_pull_request_actions"):
            diagnostic._actions_context(ROOT)

    def test_repository_protocol_binds_existing_inputs_admission_and_cache_prefix(self):
        protocol = json.loads((ROOT / diagnostic.PROTOCOL).read_bytes())
        self.assertEqual(protocol["inputs_sha256"], diagnostic._sha256(ROOT / diagnostic.INPUTS))
        self.assertEqual(protocol["admission_sha256"], diagnostic._sha256(ROOT / diagnostic.ADMISSION))
        self.assertEqual(protocol["cache_prefix"], "bidmc-bronze-v2-626eb8fa814accf19712c91afcb5f142e3aee9fe92a3796eafa7575c5a9beb2b-")


if __name__ == "__main__":
    unittest.main()
