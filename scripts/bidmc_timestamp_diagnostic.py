"""Actions-only inspection of original BIDMC time strings; no acquisition or physiology.

Local unit tests call this module only with explicitly synthetic cache/CSV fixtures.
The live entry point requires the pull-request Actions context and a complete,
hash-verified cache. It never imports the scientific pipeline or changes clocks.
"""
from __future__ import annotations

import argparse
from collections import deque
import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, localcontext
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import time

from physiology_medallion.intake import _checked_entries, _sha256


PROTOCOL = "experiments/bidmc-rates-v1/timestamp-diagnostic-v1.json"
INPUTS = "experiments/bidmc-rates-v1/inputs.json"
ADMISSION = "experiments/bidmc-rates-v1/admission.json"
DEFINITION_FILES = (
    PROTOCOL, INPUTS, ADMISSION, "scripts/bidmc_timestamp_diagnostic.py",
    ".github/workflows/bidmc-timestamp-diagnostic.yml",
    "src/physiology_medallion/intake.py", "requirements.lock", ".python-version",
)
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE]([+-]?[0-9]+))?\Z")
RECORD_IDS = [f"{i:02d}" for i in range(1, 54)]


class DiagnosticError(ValueError):
    """An enumerated diagnostic error; never contains arbitrary CSV row data."""


def _json_bytes(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def _write_json(path: Path, value: object, limit: int = 2_000_000) -> None:
    data = _json_bytes(value)
    if len(data) > limit:
        raise DiagnosticError("diagnostic_json_byte_limit")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _actions_context(repo: Path) -> dict:
    if (os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("GITHUB_REPOSITORY") != "edithatogo/physiology-medallion"
            or os.environ.get("GITHUB_EVENT_NAME") != "pull_request"):
        raise DiagnosticError("live_execution_requires_repository_pull_request_actions")
    run, attempt = os.environ.get("GITHUB_RUN_ID", ""), os.environ.get("GITHUB_RUN_ATTEMPT", "")
    if not run.isdigit() or not attempt.isdigit() or int(attempt) < 1:
        raise DiagnosticError("missing_actions_run_identity")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or revision != os.environ.get("DIAGNOSTIC_HEAD_SHA"):
        raise DiagnosticError("checkout_does_not_match_pull_request_head")
    if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=repo):
        raise DiagnosticError("tracked_checkout_is_dirty")
    return {
        "repository": "edithatogo/physiology-medallion", "source_revision": revision,
        "github_sha": os.environ.get("GITHUB_SHA"), "run_id": run, "run_attempt": attempt,
        "run_url": f"https://github.com/edithatogo/physiology-medallion/actions/runs/{run}/attempts/{attempt}",
        "cache_step_outcome": os.environ.get("DIAGNOSTIC_CACHE_OUTCOME"),
        "cache_matched_key": os.environ.get("DIAGNOSTIC_CACHE_MATCHED_KEY", ""),
        "python": platform.python_version(), "platform": platform.platform(),
    }


def _regular_cache_file(path: Path, cache: Path) -> None:
    if not path.is_relative_to(cache):
        raise DiagnosticError("cache_path_outside_root")
    # Check every component below the cache boundary, not just the final file.
    current = cache
    for name in (None, *path.relative_to(cache).parts):
        if name is not None:
            current /= name
        try:
            mode = current.lstat().st_mode
        except FileNotFoundError as exc:
            raise DiagnosticError("missing_cache_object_or_original_name") from exc
        if stat.S_ISLNK(mode):
            raise DiagnosticError("symlink_in_cache_path")
        if current != path and not stat.S_ISDIR(mode):
            raise DiagnosticError("non_directory_cache_component")
        if current == path and not stat.S_ISREG(mode):
            raise DiagnosticError("non_regular_cache_object")


def verify_cache(manifest: dict, admission: dict, cache: Path, protocol: dict, journal: dict) -> dict[str, Path]:
    """Verify both cache names for all original identities before any CSV inspection."""
    entries = _checked_entries(manifest, admission)
    expected_paths = {"LICENSE", "README", "ANNOTATORS", "DBS", "RECORDS", "SHA256SUMS.txt"}
    expected_paths.update(f"bidmc_csv/bidmc_{r}_{suffix}" for r in RECORD_IDS
                          for suffix in ("Signals.csv", "Numerics.csv", "Breaths.csv", "Fix.txt"))
    if (protocol["expected_objects"] != 218 or protocol["expected_signal_files"] != 53
            or protocol["expected_numeric_files"] != 53
            or manifest.get("record_ids") != RECORD_IDS
            or len(entries) != 218 or {e["path"] for e in entries} != expected_paths):
        raise DiagnosticError("original_218_object_set_or_53_record_identity_mismatch")
    bounds = protocol["bounds"]
    if bounds["max_file_bytes"] != 8_000_000 or bounds["max_total_source_bytes"] != 250_000_000:
        raise DiagnosticError("original_source_byte_bounds_changed")
    files, total = {}, 0
    journal.update({"status": "verifying", "expected_objects": 218, "verified_objects": [], "verified_bytes": 0})
    for entry in entries:
        journal["current_source_path"] = entry["path"]
        original = cache / "sources/physionet-bidmc/1.0.0" / entry["path"]
        content = cache / "objects/sha256" / entry["sha256"]
        for path in (content, original):
            _regular_cache_file(path, cache)
        size = content.stat().st_size
        if size > bounds["max_file_bytes"] or total + size > bounds["max_total_source_bytes"]:
            raise DiagnosticError("original_source_byte_budget_exceeded")
        if (original.stat().st_size != size or _sha256(content) != entry["sha256"]
                or (not content.samefile(original) and _sha256(original) != entry["sha256"])):
            raise DiagnosticError("cached_source_sha256_or_size_mismatch")
        if "bytes" in entry and entry["bytes"] != size:
            raise DiagnosticError("declared_original_source_size_mismatch")
        files[entry["path"]] = original
        total += size
        journal["verified_objects"].append({"path": entry["path"], "sha256": entry["sha256"], "bytes": size})
        journal["verified_bytes"] = total
    journal.pop("current_source_path", None)
    journal["status"] = "complete_original_cache_verified"
    return files


def _histogram_add(histogram: dict, value: str, limit: int) -> None:
    counts = histogram["counts"]
    if value in counts or len(counts) < limit:
        counts[value] = counts.get(value, 0) + 1
    else:
        histogram["overflow_observations"] += 1


class _Stats:
    def __init__(self):
        self.n = 0
        self.total = Decimal(0)
        self.low = self.high = None

    def add(self, value: Decimal) -> None:
        self.n += 1
        self.total += value
        self.low = value if self.low is None else min(self.low, value)
        self.high = value if self.high is None else max(self.high, value)

    def result(self) -> dict:
        return {"count": self.n, "minimum_seconds": str(self.low) if self.n else None,
                "maximum_seconds": str(self.high) if self.n else None,
                "mean_seconds": str(self.total / self.n) if self.n else None}


def five_significant_decimal(value: Decimal) -> Decimal:
    """Fixed exact-decimal rounding hypothesis; not a MATLAB-build attestation."""
    if not value:
        return Decimal(0)
    return value.quantize(Decimal(1).scaleb(value.adjusted() - 4), rounding=ROUND_HALF_EVEN)


def inspect_time_column(path: Path, protocol: dict, *, kind: str = "waveform") -> dict:
    """Inspect only time fields. All retained examples contain time strings only."""
    bounds = protocol["bounds"]
    cap, hcap = bounds["max_examples_per_kind"], bounds["max_histogram_keys"]
    examples = {key: [] for key in ("first", "equal", "decreasing", "nonfinite", "invalid", "missing", "row_width")}
    last = deque(maxlen=cap)
    if kind not in {"waveform", "numerics"}:
        raise DiagnosticError("unsupported_time_column_kind")
    rate = protocol["publisher_nominal_sampling_hz"] if kind == "waveform" else protocol["publisher_nominal_numeric_sampling_hz"]
    counts = {key: 0 for key in ("data_records", "blank_records", "finite", "nonfinite", "invalid",
              "missing_time_field", "numeric_limit_exceeded", "negative", "row_width_mismatch",
              "adjacent_finite_pairs", "equal", "decreasing", "positive", "nominal_interval_pairs",
              "printed_quantum_changes", "binary64_equal", "binary64_decreasing", "binary64_positive")}
    hist = {key: {"counts": {}, "overflow_observations": 0} for key in
            ("mantissa_decimal_places", "printed_exponent", "format", "printed_quantum_seconds", "delta_seconds")}
    digest = hashlib.sha256(b"BIDMC-time-column-v1\0")
    deltas, residuals = _Stats(), _Stats()
    quanta = [Decimal(value) for value in protocol["candidate_decimal_quanta_seconds"]]
    rounding = [{"quantum_seconds": str(q), "within_half_quantum": 0, "within_one_quantum": 0} for q in quanta]
    previous = anchor = end = None
    interval = Decimal(1) / Decimal(rate)
    formatter = {"status": "hypothesis_only_not_qualified", "rule": "zero_based_index_over_125_five_significant_decimal_digits_half_even",
                 "numeric_matches": 0, "numeric_mismatches": 0, "binary64_reference_disagreements": 0,
                 "trimmed_token_matches_binary64_general_format": 0, "mismatch_examples": []}

    def sample(raw: str | None, index: int, csv_index: int) -> dict:
        item = {"data_record_index": index, "csv_record_index": csv_index}
        if raw is None:
            item["time_field_absent"] = True
        elif len(raw) <= bounds["max_time_field_characters_for_numeric_analysis"]:
            item["time_string"] = raw
        else:
            item.update({"time_string_omitted_due_to_bound": True, "time_string_characters": len(raw),
                         "time_string_sha256": hashlib.sha256(raw.encode()).hexdigest()})
        return item

    def example(kind: str, item: dict) -> None:
        if len(examples[kind]) < cap:
            examples[kind].append(item)

    old_field_limit = csv.field_size_limit(bounds["max_csv_field_characters"])
    try:
        with localcontext() as ctx, path.open(encoding="utf-8-sig", newline="") as stream:
            ctx.prec = 160
            reader = csv.reader(stream, strict=True)
            try:
                raw_header = next(reader)
            except StopIteration as exc:
                raise DiagnosticError("empty_signal_csv") from exc
            header = [value.strip() for value in raw_header]
            if len(header) > bounds["max_csv_columns"] or header.count(protocol["time_column"]) != 1:
                raise DiagnosticError("time_column_missing_ambiguous_or_header_width_exceeded")
            column = header.index(protocol["time_column"])
            for csv_index, row in enumerate(reader, start=2):
                if not row or all(not value.strip() for value in row):
                    counts["blank_records"] += 1
                    continue
                index = counts["data_records"]
                if index >= bounds["max_data_records_per_file"]:
                    raise DiagnosticError("data_record_limit_exceeded")
                counts["data_records"] += 1
                raw = row[column] if column < len(row) else None
                if raw is None:
                    digest.update(b"\0")
                else:
                    data = raw.encode("utf-8")
                    digest.update(b"\1" + len(data).to_bytes(8, "big") + data)
                item = sample(raw, index, csv_index)
                example("first", item)
                last.append(item)
                if len(row) != len(header):
                    counts["row_width_mismatch"] += 1
                    example("row_width", item)
                token = raw.strip() if raw is not None else ""
                if raw is None or token.lower() in {"", "na", "n/a"}:
                    counts["missing_time_field"] += 1
                    example("missing", item)
                    previous = None
                    continue
                if len(raw) > bounds["max_time_field_characters_for_numeric_analysis"]:
                    counts["numeric_limit_exceeded"] += 1
                    previous = None
                    continue
                try:
                    value = Decimal(token)
                except InvalidOperation:
                    value = None
                if value is not None and not value.is_finite():
                    counts["nonfinite"] += 1
                    example("nonfinite", item)
                    previous = None
                    continue
                match = NUMBER.fullmatch(token)
                if value is None or match is None:
                    counts["invalid"] += 1
                    example("invalid", item)
                    previous = None
                    continue
                exponent = int(match.group(1) or "0")
                if (abs(exponent) > bounds["max_absolute_decimal_exponent"]
                        or abs(value) > Decimal(bounds["max_absolute_time_seconds"])):
                    counts["numeric_limit_exceeded"] += 1
                    previous = None
                    continue
                mantissa = re.split("[eE]", token)[0]
                places = len(mantissa.partition(".")[2])
                quantum = Decimal(1).scaleb(exponent - places)
                form = "scientific" if "e" in token.lower() else ("fixed_decimal" if "." in token else "integer")
                for key, observed in (("mantissa_decimal_places", str(places)), ("printed_exponent", str(exponent)),
                                      ("format", form), ("printed_quantum_seconds", str(quantum))):
                    _histogram_add(hist[key], observed, hcap)
                counts["finite"] += 1
                counts["negative"] += int(value < 0)
                current = (index, value, float(token), quantum, item)
                if kind == "waveform":
                    expected = five_significant_decimal(Decimal(index) / Decimal(rate))
                    reference = format(index / rate, ".5g")
                    formatter["numeric_matches" if value == expected else "numeric_mismatches"] += 1
                    formatter["binary64_reference_disagreements"] += int(Decimal(reference) != expected)
                    formatter["trimmed_token_matches_binary64_general_format"] += int(token == reference)
                    if value != expected and len(formatter["mismatch_examples"]) < cap:
                        formatter["mismatch_examples"].append({**item, "hypothesis_formatted_time": reference})
                if anchor is None:
                    anchor = current
                end = current
                residual = value - anchor[1] - Decimal(index - anchor[0]) * interval
                residuals.add(residual)
                for quantum_value, result in zip(quanta, rounding):
                    result["within_half_quantum"] += int(abs(residual) <= quantum_value / 2)
                    result["within_one_quantum"] += int(abs(residual) <= quantum_value)
                if previous is not None:
                    delta = value - previous[1]
                    counts["adjacent_finite_pairs"] += 1
                    adjacency_kind = "equal" if delta == 0 else ("decreasing" if delta < 0 else "positive")
                    counts[adjacency_kind] += 1
                    if adjacency_kind in {"equal", "decreasing"}:
                        example(adjacency_kind, {"previous": previous[4], "current": item})
                    binary_delta = current[2] - previous[2]
                    counts["binary64_equal" if binary_delta == 0 else
                           ("binary64_decreasing" if binary_delta < 0 else "binary64_positive")] += 1
                    counts["nominal_interval_pairs"] += int(delta == interval)
                    counts["printed_quantum_changes"] += int(quantum != previous[3])
                    deltas.add(delta)
                    _histogram_add(hist["delta_seconds"], str(delta), hcap)
                previous = current
            formatter["unevaluable_rows"] = counts["data_records"] - counts["finite"]
            formatter["unexplained_mismatch_count"] = formatter["numeric_mismatches"] + formatter["unevaluable_rows"]
            result = {
                "status": "time_column_inspected", "scientific_status": "not_assessed",
                "kind": kind, "nominal_sampling_hz": rate,
                "time_column_index": column, "raw_time_header": raw_header[column], "counts": counts,
                "time_string_column_sha256": digest.hexdigest(), "examples": {**examples, "last": list(last)},
                "printed_representation_histograms": hist, "adjacent_delta_seconds": deltas.result(),
                "fixed_exporter_hypothesis": formatter if kind == "waveform" else {"status": "not_applied_to_upstream_rounded_numeric_clock"},
                "inclusive_endpoint_count_hypothesis": {"status": "not_a_completeness_qualification",
                    "expected_rows": 480 * rate + 1, "observed_rows": counts["data_records"],
                    "row_count_matches": counts["data_records"] == 480 * rate + 1},
                "nominal_sampling_comparison": {
                    "status": "hypothesis_only_not_a_derived_clock", "interval_seconds": str(interval),
                    "anchor": anchor[4] if anchor else None, "residual_seconds": residuals.result(),
                    "candidate_rounding_counts": rounding,
                    "reported_finite_endpoint_span_seconds": str(end[1] - anchor[1]) if anchor else None,
                    "nominal_grid_endpoint_span_seconds": str(Decimal(end[0] - anchor[0]) * interval) if anchor else None,
                },
            }
            return result
    except (csv.Error, UnicodeError) as exc:
        raise DiagnosticError("csv_time_column_parse_failed") from exc
    finally:
        csv.field_size_limit(old_field_limit)


def execute(repo: Path, cache: Path, output: Path) -> int:
    """Run one fresh diagnostic attempt and retain bounded JSON on failure."""
    context = _actions_context(repo)
    if output.exists():
        raise DiagnosticError("attempt_output_already_exists")
    output.mkdir(parents=True)
    started = time.monotonic()
    receipt = {"schema_version": 1, "status": "failed", "scientific_status": "not_assessed",
               "started_at_utc": datetime.now(timezone.utc).isoformat(), "execution": context,
               "attempt_id": f"{context['run_id']}-{context['run_attempt']}", "phase": "definition"}
    verification, results = {"status": "not_started"}, []
    code = 1
    try:
        protocol = json.loads((repo / PROTOCOL).read_bytes())
        inputs_bytes, admission_bytes = (repo / INPUTS).read_bytes(), (repo / ADMISSION).read_bytes()
        if (_sha256(repo / INPUTS) != protocol["inputs_sha256"]
                or _sha256(repo / ADMISSION) != protocol["admission_sha256"]
                or protocol["dataset_id"] != "physionet:bidmc" or protocol["source_version"] != "1.0.0"
                or protocol["publisher_nominal_sampling_hz"] != 125
                or protocol["publisher_nominal_numeric_sampling_hz"] != 1):
            raise DiagnosticError("frozen_definition_input_binding_mismatch")
        prefix = "bidmc-bronze-v2-" + hashlib.sha256(hashlib.sha256(inputs_bytes).digest()).hexdigest() + "-"
        if protocol["cache_prefix"] != prefix:
            raise DiagnosticError("frozen_input_cache_prefix_mismatch")
        definition = {"schema_version": 1, "diagnostic_id": protocol["diagnostic_id"],
                      "source_revision": context["source_revision"], "source_version": "1.0.0",
                      "files": {name: {"sha256": _sha256(repo / name), "bytes": (repo / name).stat().st_size}
                                for name in DEFINITION_FILES}}
        definition_id = hashlib.sha256(_json_bytes(definition)).hexdigest()
        _write_json(output / "definition.json", {"definition_id": definition_id, **definition})
        receipt["definition_id"] = definition_id
        for name in (PROTOCOL, INPUTS, ADMISSION):
            target = output / "frozen" / Path(name).name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes((repo / name).read_bytes())
        receipt["phase"] = "cache_verification"
        if context["cache_step_outcome"] != "success" or not context["cache_matched_key"].startswith(prefix):
            raise DiagnosticError("required_original_input_cache_not_restored")
        files = verify_cache(json.loads(inputs_bytes), json.loads(admission_bytes), cache, protocol, verification)
        _write_json(output / "cache-verification.json", verification)
        receipt["phase"] = "reported_time_columns"
        hashes = {entry["path"]: entry["sha256"] for entry in verification["verified_objects"]}
        for kind, suffix in (("waveform", "Signals"), ("numerics", "Numerics")):
            for record in RECORD_IDS:
                name = f"bidmc_csv/bidmc_{record}_{suffix}.csv"
                entry = {"source_path": name, "source_sha256": hashes[name], "record_id": record, "kind": kind}
                try:
                    entry.update(inspect_time_column(files[name], protocol, kind=kind))
                    if _sha256(files[name]) != hashes[name]:
                        raise DiagnosticError("source_changed_during_read_only_inspection")
                except (DiagnosticError, OSError) as exc:
                    entry.update({"status": "failed", "error_type": type(exc).__name__,
                                  "error_code": str(exc) if isinstance(exc, DiagnosticError) else "source_read_failed"})
                results.append(entry)
                _write_json(output / "time-column-qc.json", {"definition_id": definition_id,
                            "scientific_status": "not_assessed", "records": results}, protocol["bounds"]["max_qc_json_bytes"])
        failed = sum(item["status"] == "failed" for item in results)
        receipt.update({"status": "executed" if not failed else "partial", "phase": "finished",
                        "inspected_time_columns": len(results) - failed, "failed_time_columns": failed,
                        "per_kind": {kind: {
                            "inspected_files": sum(item["status"] != "failed" for item in results if item["kind"] == kind),
                            "failed_files": sum(item["status"] == "failed" for item in results if item["kind"] == kind),
                            "observed_equal_pairs": sum(item.get("counts", {}).get("equal", 0) for item in results if item["kind"] == kind),
                            "observed_decreasing_pairs": sum(item.get("counts", {}).get("decreasing", 0) for item in results if item["kind"] == kind)
                        } for kind in ("waveform", "numerics")}})
        code = int(failed > 0)
    except Exception as exc:
        if verification["status"] == "verifying":
            verification["status"] = "failed"
        receipt.update({"error_type": type(exc).__name__,
                        "error_code": str(exc) if isinstance(exc, DiagnosticError) else "definition_or_cache_check_failed"})
    finally:
        receipt["elapsed_seconds"] = round(time.monotonic() - started, 6)
        receipt["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
        receipt["time_columns_with_recorded_diagnostics"] = len(results)
        _write_json(output / "cache-verification.json", verification)
        _write_json(output / "execution-receipt.json", receipt)
        inventory = [{"path": str(path.relative_to(output)), "sha256": _sha256(path), "bytes": path.stat().st_size}
                     for path in sorted(output.rglob("*.json"))]
        # Inventory excludes itself; its digest belongs in the receiving receipt.
        _write_json(output / "output-inventory.json", {"files": inventory, "inventory_includes_itself": False})
        if sum(path.stat().st_size for path in output.rglob("*.json")) > 4_000_000:
            raise DiagnosticError("diagnostic_bundle_byte_limit")
    return code


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path(".cache/bidmc"))
    parser.add_argument("--output", type=Path, default=Path("outputs/bidmc-timestamp-diagnostic"))
    args = parser.parse_args()
    return execute(Path(__file__).resolve().parents[1], args.cache.absolute(), args.output.absolute())


if __name__ == "__main__":
    raise SystemExit(main())
