"""Actions-only prospective BIDMC reference benchmark and immutable attempt receipts."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time
import tomllib
import uuid

import fastjsonschema
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from .baselines import annotated_rate, estimate_rates, summarize, window_values
from .intake import AdmissionError, IntegrityError, acquire_bidmc_objects, read_bidmc_record

ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT = "bidmc-rates-v1"
METHODS = ("spectral", "autocorrelation")
LIMITATIONS = [
    "Clinical reference-only; no contactless measurement or clinical validation.",
    "Manual breaths annotate the same impedance trace used by the RR estimator.",
    "Device numeric agreement is not independent clinical accuracy.",
    "Annotation sample origin and device timing uncertainty are not source-qualified.",
    "Execution and artifact verification do not establish scientific validity.",
    "Artifacts are ephemeral pending permitted durable preservation and independent readback.",
]


def _utc():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_json(path, value, *, canonical=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False,
                      separators=(",", ":") if canonical else None,
                      indent=None if canonical else 2)
    with path.open("x", encoding="ascii") as stream:
        stream.write(text + "\n")


def _shared(repo):
    spec = importlib.util.spec_from_file_location("medallion_shared_research_evidence",
        repo / "vendor/repository_standards/scripts/research_evidence.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _actions_context():
    run = os.environ.get("GITHUB_RUN_ID", "")
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "1")
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    if (os.environ.get("GITHUB_ACTIONS") != "true" or not re.fullmatch(r"[1-9]\d*", run)
            or not re.fullmatch(r"[1-9]\d*", attempt)
            or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository)):
        raise AdmissionError("Real acquisition and analysis require GitHub Actions run identity")
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
    if server != "https://github.com":
        raise AdmissionError("Only the declared public GitHub execution service is admitted")
    return {"repository": repository, "github_run_id": run, "github_run_attempt": attempt,
            "run_url": f"{server}/{repository}/actions/runs/{run}/attempts/{attempt}",
            "job": os.environ.get("GITHUB_JOB", "unknown"), "execution_mode": "github_actions"}


def _source_revision(repo):
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", revision) or not revision.strip("0"):
        raise IntegrityError("Checked-out source revision is not an immutable Git identity")
    if subprocess.run(["git", "diff", "--quiet", "HEAD"], cwd=repo, check=False).returncode:
        raise IntegrityError("Tracked source differs from the checked-out revision")
    return revision


def _environment(repo):
    package = tomllib.loads((repo / "pyproject.toml").read_text())
    if platform.python_version() != (repo / ".python-version").read_text().strip():
        raise IntegrityError("Python runtime differs from the frozen Python version")
    versions = {}
    for requirement in package["project"]["dependencies"]:
        name, version = requirement.split("==", 1)
        actual = importlib.metadata.version(name)
        if actual != version:
            raise IntegrityError(f"Installed {name} differs from the locked package version")
        versions[name] = actual
    return {"python": sys.version, "python_executable": sys.executable,
            "implementation": platform.python_implementation(), "platform": platform.platform(),
            "machine": platform.machine(), "packages": versions,
            "requirements_lock_sha256": _sha256(repo / "requirements.lock"),
            "package_version": package["project"]["version"],
            "runner_image_os": os.environ.get("ImageOS"),
            "runner_image_version": os.environ.get("ImageVersion")}


def _reference(output, relative, role, revision):
    return {"role": role, "locator": relative, "revision": revision,
            "sha256": _sha256(output / relative), "retention": "ephemeral"}


def _freeze(repo, output, context, attempt_id):
    shared, revision = _shared(repo), _source_revision(repo)
    experiment = f"experiments/{EXPERIMENT}"
    copies = {"protocol": f"{experiment}/protocol.md", "inputs": f"{experiment}/inputs.json",
        "admission": f"{experiment}/admission.json", "parameters": f"{experiment}/parameters.json",
        "pipeline": "conductor/pipeline.json", "requirements": "requirements.lock",
        "python": ".python-version", "package": "pyproject.toml",
        "recording_schema": "schemas/recording.schema.json",
        "vendor_provenance": "vendor/repository_standards/provenance.json",
        "bpmn": "docs/pipeline.bpmn", "mermaid": "docs/architecture.mmd", "erd": "docs/domain-model.mmd"}
    frozen = {}
    for role, source in copies.items():
        path = Path("frozen") / source
        (output / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / source, output / path)
        frozen[role] = path.as_posix()
    paths = ["src/physiology_medallion/intake.py", "src/physiology_medallion/baselines.py",
             "src/physiology_medallion/pipeline.py",
             "vendor/repository_standards/scripts/research_evidence.py",
             "vendor/repository_standards/schemas/research-evidence-run.schema.json"]
    implementations = [{"path": p, "sha256": _sha256(repo / p)} for p in paths]
    _write_json(output / "frozen/implementation-manifest.json", {"source_revision": revision, "files": implementations})
    frozen["implementation"] = "frozen/implementation-manifest.json"
    params = shared.load_json(output / frozen["parameters"])
    inputs = shared.load_json(output / frozen["inputs"])
    admission = shared.load_json(output / frozen["admission"])
    if inputs["record_ids"] != [f"{number:02d}" for number in range(1, 54)]:
        raise AdmissionError("The frozen benchmark requires all 53 BIDMC records in source order")
    if (params["window_seconds"] <= 0 or params["step_seconds"] != params["window_seconds"]
            or params["record_duration_seconds"] % params["window_seconds"]
            or params["minimum_annotation_events"] != 3):
        raise IntegrityError("Frozen parameters conflict with the declared window/event contract")
    _write_json(output / "environment.json", _environment(repo))
    ref = lambda key, role: _reference(output, frozen[key], role, revision)
    definition = {"repository": context["repository"], "source_revision": revision,
        "protocol": ref("protocol", "protocol"), "pipeline": ref("pipeline", "pipeline"),
        "environment": ref("requirements", "locked_environment"), "parameters": ref("parameters", "parameters"),
        "inputs": [ref(key, role) for key, role in [("inputs", "input_manifest"), ("admission", "source_admission"),
            ("implementation", "implementation_manifest"), ("recording_schema", "recording_schema"),
            ("package", "package_metadata"), ("python", "python_version"), ("vendor_provenance", "vendor_provenance")]]}
    run_id = shared.definition_id(definition)
    _write_json(output / "definition.json", definition, canonical=True)
    _write_json(output / "start-receipt.json", {"schema_version": 1, "run_id": run_id,
        "attempt_id": attempt_id, "observed_at": _utc(), "source_revision": revision, "execution": context,
        "definition_sha256": _sha256(output / "definition.json"), "definition_frozen_before_acquisition": True})
    return {"shared": shared, "revision": revision, "frozen": frozen, "definition": definition,
        "run_id": run_id, "params": params, "inputs": inputs, "admission": admission, "implementations": implementations,
        "validate_recording": fastjsonschema.compile(shared.load_json(output / frozen["recording_schema"]))}


def _source_entries(inputs):
    entries = [*inputs["documents"], *inputs["objects"],
               {"path": "SHA256SUMS.txt", **inputs["upstream_manifest"]}]
    return {entry["path"]: entry for entry in entries}


def _bronze(files, entries, output, *, require_complete=True):
    result = {}
    for original, source in files.items():
        destination = output / "bronze/physionet-bidmc/1.0.0" / original
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists():
            shutil.copyfile(source, destination)
        if _sha256(destination) != entries[original]["sha256"]:
            raise IntegrityError("Bronze copy differs from the admitted source object")
        result[original] = destination
    if require_complete and set(result) != set(entries):
        raise IntegrityError("Acquired objects differ from the complete admitted inventory")
    return result


def _gaps(timestamps, frequency, duration):
    result = [{"start_seconds": float(timestamps[i] + 1 / frequency),
               "end_seconds": float(timestamps[i + 1]), "reason": "source_timestamp_gap"}
              for i in np.flatnonzero(np.diff(timestamps) > 1.5 / frequency)]
    if timestamps[0] > 0:
        result.insert(0, {"start_seconds": 0.0, "end_seconds": float(timestamps[0]),
                          "reason": "source_start_unobserved"})
    if timestamps[-1] + 1 / frequency < duration:
        result.append({"start_seconds": float(timestamps[-1] + 1 / frequency),
                       "end_seconds": float(duration), "reason": "source_end_unobserved"})
    return result


def _parquet(path, columns, metadata):
    arrays = {key: pa.array(value, from_pandas=True) for key, value in columns.items()}
    table = pa.table(arrays).replace_schema_metadata({
        b"physiology_medallion": json.dumps(metadata, sort_keys=True, allow_nan=False).encode()})
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, path, compression="zstd", version="2.6")
    return _sha256(path)


def write_silver(record, entries, output, state):
    """Write native-time typed tables and schema-validated source-derived metadata."""
    relative = f"silver/bidmc_{record['record_id']}"
    directory = output / relative
    directory.mkdir(parents=True)
    rid, prefix = record["recording_id"], f"bidmc_csv/bidmc_{record['record_id']}_"
    source = {suffix: entries[prefix + suffix] for suffix in
              ("Signals.csv", "Numerics.csv", "Breaths.csv", "Fix.txt")}
    note = {"source_role": record["source_role"], "recording_id": rid,
            "modification": "CSV numeric parsing and typed Parquet export; no interpolation or resampling.",
            "rights_ref": state["frozen"]["admission"], "amplitude_calibration": "unknown"}
    outputs = {"waveforms": _parquet(directory / "waveforms.parquet", {
        "source_sample_index_zero_based": np.arange(len(record["time_s"]), dtype=np.int64),
        "time_s": record["time_s"], **record["signals"]}, note),
        "numerics": _parquet(directory / "numerics.parquet", {
        "time_s": record["numerics_time_s"], **record["numerics"]}, note)}
    annotation = {"annotator": [], "source_sample_number": [], "time_s_working_origin0": []}
    for annotator, labels in record["breath_sample_numbers"].items():
        annotation["annotator"].extend([annotator] * len(labels))
        annotation["source_sample_number"].extend(labels.astype(np.int64).tolist())
        annotation["time_s_working_origin0"].extend(record["breaths"][annotator].tolist())
    outputs["annotations"] = _parquet(directory / "annotations.parquet", {
        "annotator": pa.array(annotation["annotator"], type=pa.string()),
        "source_sample_number": pa.array(annotation["source_sample_number"], type=pa.int64()),
        "time_s_working_origin0": pa.array(annotation["time_s_working_origin0"], type=pa.float64())},
        {**note, "annotation_origin_source_verified": False,
         "modification": "Raw sample labels retained; provisional times use zero-based published waveform positions."})
    sensor_ids = {name: f"{rid}:sensor:{name}" for name in ("ecg", "impedance", "ppg", "monitor", "unknown")}
    clock_ids = {name: f"{rid}:clock:{name}" for name in ("waveforms", "numerics")}
    sensors = [{"id": sensor_ids[name], "modality": modality, "instrument": None, "purpose": "reference"}
               for name, modality in [("ecg", "electrical_contact"), ("impedance", "electrical_contact"),
                                      ("ppg", "optical_contact"), ("monitor", "clinical_numeric"), ("unknown", "unknown")]]
    clocks = [{"id": clock_ids[name], "time_origin": "Published source-record relative timestamps",
               "original_unit": "s", "timing_uncertainty_seconds": None,
               "uncertainty_disposition": "unknown", "alignment_status": "source_timebase_preserved",
               "applied_offset_seconds": 0.0,
               "missing_intervals": _gaps(t, fs, state["params"]["record_duration_seconds"])}
              for name, t, fs in [("waveforms", record["time_s"], record["nominal_sample_rate_hz"]),
                  ("numerics", record["numerics_time_s"], record["numeric_nominal_sample_rate_hz"])]]
    channels = []
    ecg_leads = {"I", "II", "III", "AVR", "AVL", "AVF", "V", "V1", "V2", "V3", "V4", "V5", "V6"}
    for name in record["signals"]:
        sensor, semantics = (("impedance", "respiratory_impedance_effort_surrogate") if name == "RESP"
                             else ("ppg", "contact_photoplethysmogram") if name == "PLETH"
                             else ("ecg", "electrical_cardiac_activity") if name.upper() in ecg_leads
                             else ("unknown", "other"))
        channels.append({"id": f"{rid}:waveform:{name}", "sensor_id": sensor_ids[sensor],
                         "clock_id": clock_ids["waveforms"], "measurement_semantics": semantics,
                         "unit": "unknown", "nominal_sample_rate_hz": record["nominal_sample_rate_hz"],
                         "value_origin": "observed", "source_columns": [name],
                         "source_object_sha256": source["Signals.csv"]["sha256"],
                         "quality_ref": f"{relative}/qc.json"})
    semantics = {"HR": "heart_rate", "PULSE": "pulse_rate", "RESP": "respiratory_rate", "SpO2": "oxygen_saturation"}
    for name in record["numerics"]:
        channels.append({"id": f"{rid}:numeric:{name}", "sensor_id": sensor_ids["monitor"],
                         "clock_id": clock_ids["numerics"], "measurement_semantics": semantics[name],
                         "unit": record["units"]["numerics"][name],
                         "nominal_sample_rate_hz": record["numeric_nominal_sample_rate_hz"],
                         "value_origin": "instrument_estimated", "source_columns": [name],
                         "source_object_sha256": source["Numerics.csv"]["sha256"],
                         "limitations": ["Monitor-derived estimate; device algorithm unspecified by release."]
                         + (["Peripheral pulse rate, distinct from electrical heart rate."] if name == "PULSE" else [])})
    for index, annotator in enumerate(record["breaths"], 1):
        channels.append({"id": f"{rid}:annotation:{annotator}", "sensor_id": sensor_ids["impedance"],
                         "clock_id": clock_ids["waveforms"], "measurement_semantics": "breath_event",
                         "unit": "source_sample_number", "nominal_sample_rate_hz": None,
                         "value_origin": "manually_annotated",
                         "source_columns": [f"breaths ann{index} [signal sample no]"],
                         "source_object_sha256": source["Breaths.csv"]["sha256"],
                         "limitations": ["Sample-index origin unverified; converted event time is provisional."]})
    metadata = {"schema_version": 1, "dataset_id": record["dataset_id"], "source_version": record["source_version"],
        "source_role": record["source_role"], "participant_id": record["participant_id"],
        "group_id": record["participant_group_id"], "group_basis": "documented_source_subject",
        "session_id": record["session_id"], "recording_id": rid,
        "population": {"cohort": "BIDMC PPG and Respiration", "clinical_context": "Critical-care source records",
                       "age_scope": "unknown"}, "sensors": sensors, "clocks": clocks, "channels": channels,
        "pairing": {"kind": "simultaneous_paired", "channel_ids": [c["id"] for c in channels],
            "pair_group_id": rid, "evidence_ref": "https://physionet.org/content/bidmc/1.0.0/",
            "timing_limitations": "Source within-record pairing; device delays, clock uncertainty and annotation origin unqualified."},
        "rights_ref": state["frozen"]["admission"],
        "input_objects": [{"path": obj["path"], "sha256": obj["sha256"], "source_url": obj["url"],
            "representation": "source_documentation" if suffix == "Fix.txt" else "author_processed"}
            for suffix, obj in source.items()],
        "transformations": [{"id": f"csv-to-parquet-{name}", "version": "1",
            "implementation_ref": f"git:{state['revision']}:src/physiology_medallion/pipeline.py",
            "input_sha256": [obj["sha256"] for obj in source.values()], "output_sha256": digest,
            "parameters_ref": state["frozen"]["parameters"]} for name, digest in outputs.items()],
        "limitations": record["limitations"]}
    state["validate_recording"](metadata)
    if (metadata["group_id"] != metadata["participant_id"]
            or not metadata["participant_id"].startswith(record["dataset_id"] + ":subject:")
            or not metadata["session_id"].startswith(metadata["participant_id"] + ":session:")):
        raise IntegrityError("Source identity or participant grouping is inconsistent")
    if any(c["sensor_id"] not in sensor_ids.values() or c["clock_id"] not in clock_ids.values() for c in channels):
        raise IntegrityError("Channel foreign keys do not identify source sensors and clocks")
    _write_json(directory / "recording.json", metadata)
    return {"record_id": record["record_id"], "participant_id": record["participant_id"],
        "session_id": record["session_id"], "recording_id": rid, "waveform_rows": len(record["time_s"]),
        "numeric_rows": len(record["numerics_time_s"]), "missingness": record["missingness"], "timing": record["timing"],
        "clock_uncertainty_seconds": None, "recording_schema_valid": True,
        "source_role": record["source_role"], "output_sha256": outputs}


def numeric_reference(record, channel, start, params):
    duration, fs = params["window_seconds"], record["numeric_nominal_sample_rate_hz"]
    mask = (record["numerics_time_s"] >= start) & (record["numerics_time_s"] < start + duration)
    times, values = record["numerics_time_s"][mask], record["numerics"][channel][mask]
    expected = round(duration * fs)
    valid = np.isfinite(values) & (values > params["minimum_numeric_rate"])
    positions = (times - start) * fs
    grid_ok = (len(times) <= expected and np.allclose(positions, np.rint(positions), rtol=0, atol=1e-6)
               and len(np.unique(np.rint(positions))) == len(positions))
    coverage = int(valid.sum()) / expected
    reason = ("irregular_numeric_timestamps" if not grid_ok else
              "insufficient_positive_finite_numerics" if coverage < params["minimum_numeric_coverage"] else None)
    return {"reference_bpm": float(np.median(values[valid])) if reason is None else None,
            "reference_reason": reason, "numeric_expected_count": expected,
            "numeric_observed_count": len(values), "numeric_valid_count": int(valid.sum()),
            "numeric_invalid_count": int((~valid).sum()), "numeric_coverage": coverage}


def _manual_reference(events, start, params):
    rates = {name: annotated_rate(value, start, params["window_seconds"]) if value is not None else None
             for name, value in events.items()}
    first, second = rates["annotator_1"], rates["annotator_2"]
    difference = abs(first - second) if first is not None and second is not None else None
    reason = ("insufficient_annotation_events_or_unavailable_origin" if difference is None else
              "annotator_disagreement" if difference > params["maximum_annotator_disagreement_bpm"] else None)
    return rates, {"reference_bpm": (first + second) / 2 if reason is None else None,
                   "reference_reason": reason, "annotator_1_bpm": first, "annotator_2_bpm": second,
                   "annotator_disagreement_bpm": difference}


def evaluate_record(record, params):
    """Evaluate frozen comparisons, retaining every scheduled window and reference."""
    origin1 = {}
    for name, labels in record["breath_sample_numbers"].items():
        indices = labels.astype(np.int64) - 1
        origin1[name] = (record["time_s"][indices] if np.all((indices >= 0) & (indices < len(record["time_s"])))
                         else None)
    rows = []
    for start in range(0, params["record_duration_seconds"], params["step_seconds"]):
        individual, consensus = _manual_reference(record["breaths"], start, params)
        _, shifted = _manual_reference(origin1, start, params)
        references = [
            ("impedance_rr_consensus", "primary", "RESP", "breaths/min", consensus, 0),
            ("impedance_rr_annotator_1", "secondary", "RESP", "breaths/min",
             {"reference_bpm": individual["annotator_1"], "reference_reason": None if individual["annotator_1"] is not None else "insufficient_annotation_events"}, 0),
            ("impedance_rr_annotator_2", "secondary", "RESP", "breaths/min",
             {"reference_bpm": individual["annotator_2"], "reference_reason": None if individual["annotator_2"] is not None else "insufficient_annotation_events"}, 0),
            ("impedance_rr_origin1_consensus", "secondary_origin_sensitivity", "RESP", "breaths/min", shifted, 1),
            ("contact_ppg_pulse_vs_monitor_pulse", "secondary_device_agreement", "PLETH", "pulses/min",
             numeric_reference(record, "PULSE", start, params), None),
            ("ecg_ii_rate_vs_monitor_hr", "secondary_device_agreement", "II", "beats/min",
             numeric_reference(record, "HR", start, params), None)]
        estimates = {}
        for channel in ("RESP", "PLETH", "II"):
            begun = time.perf_counter()
            values, failure = window_values(record["time_s"], record["signals"][channel], start,
                params["window_seconds"], record["nominal_sample_rate_hz"])
            band = params["respiratory_band_bpm"] if channel == "RESP" else params["cardiac_band_bpm"]
            rates = (estimate_rates(values, record["nominal_sample_rate_hz"], band) if failure is None else
                {method: {"rate_bpm": None, "quality_score": None, "reason": failure} for method in METHODS})
            estimates[channel] = (rates, time.perf_counter() - begun)
        for endpoint, role, channel, unit, reference, origin in references:
            rates, seconds = estimates[channel]
            for method in METHODS:
                value = rates[method]
                rows.append({"record_id": record["record_id"], "recording_id": record["recording_id"],
                    "participant_id": record["participant_id"], "session_id": record["session_id"],
                    "start_s": start, "end_s": start + params["window_seconds"],
                    "endpoint": endpoint, "comparison_role": role, "method": method, "unit": unit,
                    "estimate_bpm": value["rate_bpm"], "quality_score": value["quality_score"],
                    "estimate_reason": value["reason"], **reference,
                    "reference_sample_origin": origin, "annotation_origin_source_verified": False,
                    "window_availability_latency_seconds": params["window_seconds"],
                    "processing_seconds_both_methods": seconds, "source_role": "clinical_reference_only"})
    return rows


def summarize_windows(rows, params):
    groups = defaultdict(list)
    for row in rows:
        groups[(row["endpoint"], row["method"])].append(row)
    results = []
    for (endpoint, method), members in sorted(groups.items()):
        report = summarize(members, seed=params["seed"], bootstrap_replicates=params["bootstrap_replicates"])
        indices = [i for i, row in enumerate(members) if row["reference_bpm"] is not None]
        shuffled = [dict(row) for row in members]
        rng = np.random.default_rng(params["seed"])
        values = rng.permutation([members[i]["reference_bpm"] for i in indices])
        for index, value in zip(indices, values):
            shuffled[index]["reference_bpm"] = float(value)
        negative = summarize(shuffled, seed=params["seed"], bootstrap_replicates=params["bootstrap_replicates"])
        results.append({"endpoint": endpoint, "method": method,
            "comparison_role": members[0]["comparison_role"], **report,
            "permuted_reference_diagnostic": {"interpretation": "Descriptive fixed-seed diagnostic; not an inferential null test.",
                "seed": params["seed"], "eligible_windows": len(indices),
                "participant_equal_mae": negative.get("participant_equal_mae"), "paired_windows": negative["paired_windows"]}})
    return {"schema_version": 1, "source_role": "clinical_reference_only", "results": results,
            "scientific_status": "not_assessed", "publication_status": "not_published", "limitations": LIMITATIONS}


def _inventory(output):
    excluded = {"artifact-manifest.json", "envelope.json", "verification.json", "execution.json"}
    files = []
    for path in sorted(output.rglob("*")):
        if path.is_symlink():
            raise IntegrityError("Output artifacts may not be symlinks")
        if path.is_file() and path.relative_to(output).as_posix() not in excluded:
            files.append({"path": path.relative_to(output).as_posix(), "sha256": _sha256(path),
                          "size_bytes": path.stat().st_size})
    return {"schema_version": 1, "files": files, "total_bytes": sum(f["size_bytes"] for f in files),
        "scope": "Data and prospective inputs; envelope, verification and final execution are separate control receipts.",
        "retention": "ephemeral", "durable_preservation_verified": False}


def run_pipeline(output, cache, *, repository_root=ROOT):
    """Run one fresh attempt; admitted failures retain final failure receipts."""
    context = _actions_context()
    output, cache, repo = Path(output).absolute(), Path(cache).absolute(), Path(repository_root)
    output.mkdir(parents=True, exist_ok=False)
    attempt_id = f"gh-{context['github_run_id']}-{context['github_run_attempt']}-{uuid.uuid4().hex[:8]}"
    started, begun = _utc(), time.perf_counter()
    state, failure, stage = None, None, "prospective_freeze"
    record_count, row_count, acquired = 0, 0, False
    preserved = set()
    try:
        state = _freeze(repo, output, context, attempt_id)
        stage = "analytical_admission"
        if state["admission"].get("analysis") != "conditional_on_verified_bytes_participant_linkage_and_qc":
            raise AdmissionError("This benchmark requires its explicit source-specific analytical admission")
        stage = "acquisition"
        entries = _source_entries(state["inputs"])
        with (output / "acquisition-events.jsonl").open("x", encoding="ascii") as journal:
            def progress(event):
                journal.write(json.dumps({"observed_at": _utc(), **event}, sort_keys=True,
                                         ensure_ascii=True, allow_nan=False) + "\n")
                journal.flush()
                if event["event"] == "verified":
                    original = event["path"]
                    source = cache / "sources/physionet-bidmc/1.0.0" / original
                    _bronze({original: source}, entries, output, require_complete=False)
                    preserved.add(original)
            cached = acquire_bidmc_objects(state["inputs"], cache, admission=state["admission"],
                                           on_progress=progress)
        bronze = _bronze(cached, entries, output)
        preserved.update(bronze)
        acquired = True
        rows, people = [], defaultdict(list)
        stage = "silver_and_gold"
        for record_id in state["inputs"]["record_ids"]:
            record = read_bidmc_record(bronze, record_id)
            qc = write_silver(record, entries, output, state)
            windows = evaluate_record(record, state["params"])
            _write_json(output / f"gold/by_record/bidmc_{record_id}.json", {
                "schema_version": 1, "record_id": record_id,
                "participant_id": record["participant_id"], "windows": windows,
                "scope": "Completed record; aggregate experiment completion is separate",
                "scientific_status": "not_assessed"})
            rows.extend(windows)
            qc["scheduled_comparison_rows"] = len(windows)
            qc["estimated_comparison_rows"] = sum(w["estimate_bpm"] is not None for w in windows)
            _write_json(output / f"silver/bidmc_{record_id}/qc.json", qc)
            people[record["participant_group_id"]].append({"record_id": record_id, "session_id": record["session_id"]})
            record_count += 1
            row_count = len(rows)
        _write_json(output / "gold/participants.json", {"group_basis": "Original documented source subject before windows",
            "fitting": "none", "groups": dict(sorted(people.items())), "participant_count": len(people), "record_count": record_count})
        _write_json(output / "gold/windows.json", {"schema_version": 1, "windows": rows})
        # All dictionaries contribute keys; optional numeric reference QC is retained.
        names = sorted({key for row in rows for key in row})
        table = pa.table({key: pa.array([row.get(key) for row in rows]) for key in names})
        pq.write_table(table, output / "gold/windows.parquet", compression="zstd")
        _write_json(output / "gold/summary.json", summarize_windows(rows, state["params"]))
        stage = "implementation_identity_check"
        if any(_sha256(repo / item["path"]) != item["sha256"] for item in state["implementations"]):
            raise IntegrityError("Implementation changed after the prospective freeze")
    except Exception as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "stage": stage}
    body = {"schema_version": 1, "experiment_id": EXPERIMENT, "attempt_id": attempt_id,
        "run_id": state["run_id"] if state else None, "started_at": started, "finished_at": _utc(),
        "duration_seconds": time.perf_counter() - begun, "execution": context,
        "execution_status": "failed" if failure else "passed", "failure": failure,
        "source_revision": state["revision"] if state else None,
        "source_acquisition_completed": acquired, "source_objects_preserved": len(preserved),
        "records_processed": record_count, "comparison_rows": row_count,
        "scientific_status": "not_assessed", "publication_status": "not_published",
        "durable_preservation_verified": False, "artifact_retention": "ephemeral", "limitations": LIMITATIONS}
    _write_json(output / "execution-receipt.json", body)
    return _finish(output, state, body, begun)


def _finish(output, state, body, begun):
    verification_error = None
    try:
        _write_json(output / "artifact-manifest.json", _inventory(output))
        if state is None:
            raise IntegrityError("Prospective definition incomplete; no envelope validity claimed")
        ref = lambda path, role: _reference(output, path, role, state["revision"])
        envelope = {"schema_version": 1, "experiment_id": EXPERIMENT, "record_mode": "prospective",
            "definition": state["definition"], "run_id": state["run_id"],
            "attempt": {"id": body["attempt_id"], "observed_at": _utc(),
                "execution_status": body["execution_status"], "scientific_status": "not_assessed",
                "publication_status": "not_published", "limitations": LIMITATIONS,
                "evidence": [ref("execution-receipt.json", "execution_receipt"),
                    ref("start-receipt.json", "prospective_start"), ref("environment.json", "native_environment")],
                "outputs": [ref("artifact-manifest.json", "artifact_digest_inventory")]},
            "diagrams": {key: ref(state["frozen"][key], key) for key in ("bpmn", "mermaid", "erd")}}
        _write_json(output / "envelope.json", envelope)
        verification = state["shared"].verify_artifacts(envelope, output)
        _write_json(output / "verification.json", {"status": "passed", **verification})
    except Exception as exc:
        verification_error = {"type": type(exc).__name__, "message": str(exc)}
        if not (output / "verification.json").exists():
            _write_json(output / "verification.json", {"status": "failed", "error": verification_error})
    final = {**body, "execution_status": "failed" if body["failure"] or verification_error else "passed",
        "data_execution_status": body["execution_status"], "verification_error": verification_error,
        "verification_status": "failed" if verification_error else "passed",
        "finished_at": _utc(), "duration_seconds": time.perf_counter() - begun,
        "control_receipts": {name: _sha256(output / name) for name in
            ("execution-receipt.json", "artifact-manifest.json", "envelope.json", "verification.json")
            if (output / name).exists()}}
    _write_json(output / "execution.json", final)
    return final


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args(argv)
    result = run_pipeline(args.output, args.cache)
    print(json.dumps({"execution_status": result["execution_status"], "run_id": result["run_id"],
        "attempt_id": result["attempt_id"], "records_processed": result["records_processed"]}, allow_nan=False))
    return 0 if result["execution_status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
