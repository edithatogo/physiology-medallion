"""Pinned CORA120 intake and documented MAT inspection, without estimation.

The CLI runs only in Actions and exports field/shape/sampling metadata. The
optional reader maps documented arrays without alignment or resampling.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Mapping
from urllib.request import HTTPRedirectHandler, Request, build_opener

import numpy as np
from scipy.io import loadmat, whosmat

from .intake import AdmissionError, IntegrityError

DATASET_ID = "cora:vitalsense120"
SOURCE_VERSION = "1.3"
SOURCE_DOI = "10.34810/data2962"
BASE_URL = "https://dataverse.csuc.cat/api/access/datafile/"
METADATA_SHA256 = "2130c3c40a112f4fed094ea98a6cbdb5577dccd7ea491f96f5cd956c95b15b52"
MAT_PATH = re.compile(r"(VS(?:0[1-9]|1[0-9]|2[0-4]))/\1_(Resting|Apnea)(_Mindray)?\.mat\Z")
DOCUMENT_PATHS = {"README.txt", "Subject Information.xlsx"}
SAMPLING_FIELDS = ("T_frame", "Fs_ecg", "Fs_resp", "Fs_pleth")
REFERENCE_CHANNELS = {
    "ecg_lead2": "Fs_ecg", "ecg_lead3": "Fs_ecg", "ecg_leadv1": "Fs_ecg",
    "respiration": "Fs_resp", "pleth": "Fs_pleth",
}
FORMAT_EVIDENCE = [
    {"url": "https://github.com/Rc-W024/VS_DATASET/blob/main/VS_separation.m",
     "git_blob_sha1": "2803513a3987d7571d5baf25fea86c8d44f2ca11"},
    {"url": "https://github.com/Rc-W024/VS_DATASET/blob/main/PlotVS.m",
     "git_blob_sha1": "67f50831a3d86aedfd6461226b0d4246d41cfbf2"},
    {"url": "https://github.com/Rc-W024/VS_DATASET/blob/main/TechValidation.m",
     "git_blob_sha1": "c3a62d384570e9b582f275dd78790f12c2db88de"},
    {"url": "https://doi.org/10.1038/s41597-026-07016-6"},
]


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open_url(url: str, timeout: float):
    return build_opener(_NoRedirect()).open(
        Request(url, headers={"User-Agent": "physiology-medallion-cora-intake/1"}),
        timeout=timeout,
    )


def validate_manifest(manifest: Mapping, metadata_bytes: bytes) -> list[dict]:
    """Bind every acquired object to the preserved primary metadata edition.

    Dataverse's checksum identifies the uploaded original of an ingested table.
    Its converted TAB size/name must not be paired with the original MD5.
    """
    if (manifest.get("dataset_id") != DATASET_ID
            or manifest.get("source_version") != SOURCE_VERSION
            or manifest.get("source_doi") != SOURCE_DOI
            or manifest.get("rights") != "CC0-1.0"):
        raise AdmissionError("Only explicitly admitted CORA VitalSense120 1.3 is supported")
    if (manifest.get("source_metadata_sha256") != METADATA_SHA256
            or hashlib.sha256(metadata_bytes).hexdigest() != METADATA_SHA256):
        raise IntegrityError("Primary metadata differs from the pinned edition")
    version = json.loads(metadata_bytes)["data"]["latestVersion"]
    if (f'{version["versionNumber"]}.{version["versionMinorNumber"]}' != SOURCE_VERSION
            or version["id"] != manifest.get("source_version_id")
            or version.get("license", {}).get("rightsIdentifier") != "CC0-1.0"):
        raise AdmissionError("Primary metadata version or licence differs")
    expected = []
    for item in version["files"]:
        source = item["dataFile"]
        original = bool(source.get("tabularData"))
        filename = source["originalFileName"] if original else source["filename"]
        directory = item.get("directoryLabel", "")
        path = f"{directory}/{filename}" if directory else filename
        if path not in DOCUMENT_PATHS and MAT_PATH.fullmatch(path) is None:
            raise AdmissionError("Primary object is outside the documented source layout")
        if item.get("restricted") is not False:
            raise AdmissionError("Restricted objects are not admitted")
        expected.append({
            "file_id": source["id"], "path": path,
            "size_bytes": source["originalFileSize"] if original else source["filesize"],
            "restricted": False, "expected_checksum": source["checksum"],
            "data_access_api": BASE_URL + str(source["id"]) + ("?format=original" if original else ""),
        })
    supplied = manifest.get("objects", [])
    if len(expected) != 98 or len(supplied) != 98 or manifest.get("object_count") != 98:
        raise AdmissionError("The complete pinned edition contains exactly 98 objects")
    indexed = {entry.get("path"): entry for entry in supplied}
    if len(indexed) != len(expected):
        raise AdmissionError("Source object paths must be unique")
    for entry in expected:
        actual = indexed.get(entry["path"], {})
        if any(actual.get(key) != value for key, value in entry.items()):
            raise IntegrityError(f'Manifest differs from primary metadata: {entry["path"]}')
        checksum = entry["expected_checksum"]
        if (checksum.get("type") != "MD5"
                or re.fullmatch(r"[0-9a-f]{32}", checksum.get("value", "")) is None):
            raise AdmissionError("The source MD5 algorithm and value must be explicit")
        if type(entry["size_bytes"]) is not int or entry["size_bytes"] <= 0:
            raise AdmissionError("Object sizes must be positive integers")
    if sum(entry["size_bytes"] for entry in expected) != manifest.get("total_size_bytes"):
        raise IntegrityError("Manifest total does not match original source objects")
    return expected


def _ensure_directory(path: Path) -> None:
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise IntegrityError("Source storage directories may not be symlinks")
    path.mkdir(parents=True, exist_ok=True)


def _hashes(path: Path, entry: Mapping) -> dict:
    if path.is_symlink() or not path.is_file() or path.stat().st_size != entry["size_bytes"]:
        raise IntegrityError("Object is not a regular file with its expected source size")
    md5 = hashlib.md5(usedforsecurity=False)
    sha256 = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            md5.update(chunk)
            sha256.update(chunk)
    if md5.hexdigest() != entry["expected_checksum"]["value"]:
        raise IntegrityError("Object MD5 differs from the published original-file checksum")
    return {"size_bytes": path.stat().st_size, "md5": md5.hexdigest(), "sha256": sha256.hexdigest()}


def _download(entry: Mapping, destination: Path, timeout: float) -> dict:
    """Acquire one exact object, rejecting redirects and oversized responses."""
    temporary = None
    expected_size = entry["size_bytes"]
    try:
        with _open_url(entry["data_access_api"], timeout) as response:
            if response.geturl() != entry["data_access_api"]:
                raise AdmissionError("Source redirects require separate admission")
            if getattr(response, "status", 200) != 200:
                raise IntegrityError("Source did not return a complete object")
            length = response.headers.get("Content-Length")
            if length is not None and (not str(length).isdigit() or int(length) != expected_size):
                raise IntegrityError("Declared response size differs from pinned original size")
            with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".partial-", delete=False) as stream:
                temporary = Path(stream.name)
                total = 0
                while True:
                    chunk = response.read(min(1024 * 1024, expected_size - total + 1))
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > expected_size:
                        raise IntegrityError("Download exceeds the pinned object size")
                    stream.write(chunk)
                stream.flush()
                os.fsync(stream.fileno())
        hashes = _hashes(temporary, entry)
        try:
            os.link(temporary, destination)
        except FileExistsError:
            if _hashes(destination, entry) != hashes:
                raise IntegrityError("Concurrent immutable source object differs")
        return hashes
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def acquire_cora_objects(
    manifest: Mapping, metadata_bytes: bytes, output: str | Path,
    *, max_file_bytes: int = 2_000_000, max_total_bytes: int = 40_000_000,
    timeout: float = 45,
) -> tuple[dict[str, Path], list[dict]]:
    """Preserve originals and a SHA256 store, revalidating cached objects.

    Requires Actions. Synthetic tests mock both environment and transport.
    A flushed JSONL journal preserves successes if a later acquisition fails.
    Existing source objects and journals are never overwritten.
    """
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise AdmissionError("Real source intake is restricted to GitHub Actions")
    entries = validate_manifest(manifest, metadata_bytes)
    if (min(max_file_bytes, max_total_bytes) <= 0 or not math.isfinite(timeout) or timeout <= 0
            or any(entry["size_bytes"] > max_file_bytes for entry in entries)
            or sum(entry["size_bytes"] for entry in entries) > max_total_bytes):
        raise AdmissionError("The source edition exceeds the configured intake budget")
    output = Path(output)
    originals = output / "bronze" / "sources" / "cora-vitalsense120" / SOURCE_VERSION
    objects = output / "bronze" / "objects" / "sha256"
    _ensure_directory(objects)
    result, receipts = {}, []
    with (output / "acquisition-journal.jsonl").open("x", encoding="utf-8") as journal:
        for entry in entries:
            destination = originals / entry["path"]
            _ensure_directory(destination.parent)
            cached = destination.exists() or destination.is_symlink()
            hashes = _hashes(destination, entry) if cached else _download(entry, destination, timeout)
            content_path = objects / hashes["sha256"]
            if content_path.exists() or content_path.is_symlink():
                if _hashes(content_path, entry) != hashes:
                    raise IntegrityError("SHA256 store entry failed verification")
            else:
                try:
                    os.link(destination, content_path)
                except FileExistsError:
                    if _hashes(content_path, entry) != hashes:
                        raise IntegrityError("Concurrent SHA256 store entry differs")
            receipt = {
                **entry, **hashes, "status": "verified", "cached": cached,
                "original_path": destination.relative_to(output).as_posix(),
                "object_path": content_path.relative_to(output).as_posix(),
                "checksum_basis": "upstream_MD5_verified; preservation_SHA256_computed",
            }
            journal.write(json.dumps(receipt, sort_keys=True) + "\n")
            journal.flush()
            receipts.append(receipt)
            result[entry["path"]] = destination
    return result, receipts


def _mat(path: Path, *, variables: list[str] | None = None) -> dict:
    return loadmat(path, variable_names=variables, struct_as_record=True, squeeze_me=False,
                   chars_as_strings=False, verify_compressed_data_integrity=True)


def _field(value, name: str):
    if (not isinstance(value, np.ndarray) or value.size != 1
            or not value.dtype.names or name not in value.dtype.names):
        raise IntegrityError(f"Expected one documented MATLAB struct with field {name}")
    return value.reshape(-1)[0][name]


def _scalar(value, name: str) -> float:
    array = np.asarray(value)
    if array.size != 1 or array.dtype.kind not in "fiu":
        raise IntegrityError(f"{name} must be a real numeric scalar")
    result = float(array.reshape(-1)[0])
    if not math.isfinite(result) or result <= 0:
        raise IntegrityError(f"{name} must be finite and positive")
    return result


def inspect_cora_mat(path: str | Path, source_path: str) -> dict:
    """Return variable/shape/sampling metadata; include no waveform values.

    Unsupported MAT encodings and absent documented fields remain explicit
    holds. No channel-name guessing or alternative parser is attempted.
    """
    match = MAT_PATH.fullmatch(source_path)
    if match is None:
        raise AdmissionError("Only documented CORA MAT source paths are inspected")
    reference = match.group(3) is not None
    result = {"source_path": source_path, "subject_id": match.group(1),
              "scenario": match.group(2), "role": "reference" if reference else "radar",
              "status": "held", "benchmark_status": "held", "variables": [],
              "sampling": {}, "issues": [], "waveform_values_exported": False}
    try:
        variables = whosmat(path)
        result["variables"] = [{"name": name, "shape": list(shape), "matlab_class": kind}
                               for name, shape, kind in variables]
        names = {name for name, _, _ in variables}
        required = (set(REFERENCE_CHANNELS) | set(REFERENCE_CHANNELS.values())
                    if reference else {"VitalSig", "Radar"})
        for name in sorted(required - names):
            result["issues"].append(f"Missing documented variable: {name}")
        data = _mat(Path(path), variables=["Radar", *SAMPLING_FIELDS])
        for name in SAMPLING_FIELDS:
            if name in data:
                result["sampling"][name] = _scalar(data[name], name)
        if "Radar" in data:
            radar = data["Radar"]
            result["radar_fields"] = [
                {"name": "Radar." + name, "shape": list(np.asarray(_field(radar, name)).shape),
                 "dtype": str(np.asarray(_field(radar, name)).dtype)}
                for name in (radar.dtype.names or ())
            ]
            result["sampling"]["Radar.fs"] = _scalar(_field(radar, "fs"), "Radar.fs")
            time_shape = np.asarray(_field(radar, "t_frame")).shape
            signal_shape = next(shape for name, shape, _ in variables if name == "VitalSig")
            if np.prod(time_shape) != np.prod(signal_shape):
                result["issues"].append("Radar.t_frame and VitalSig have different element counts")
            if "T_frame" in result["sampling"] and not math.isclose(
                    result["sampling"]["Radar.fs"] * result["sampling"]["T_frame"], 1.0,
                    rel_tol=1e-9, abs_tol=1e-12):
                result["issues"].append("Radar.fs and T_frame are inconsistent")
        result["status"] = "metadata_inspected" if not result["issues"] else "held"
    except (ValueError, TypeError, KeyError, IndexError, EOFError,
            OSError, NotImplementedError, StopIteration) as exc:
        result["issues"].append(f"{type(exc).__name__}: {exc}")
    return result


def _vector(value, name: str) -> np.ndarray:
    array = np.asarray(value)
    if (array.dtype.kind not in "fiu" or array.size < 2 or array.ndim > 2
            or sum(dimension > 1 for dimension in array.shape) > 1):
        raise IntegrityError(f"{name} must be a documented real numeric vector")
    return array.reshape(-1).copy()


def read_cora_record(files: Mapping[str, str | Path], subject_id: str, scenario: str) -> dict:
    """Map documented arrays from verified source files, preserving each rate.

    Not called by the inspection CLI. Each channel keeps its own clock.
    Reference time uses PlotVS.m's derived plotting convention, not a measured
    synchronization offset. Missing fields raise rather than guessing.
    """
    radar_path = f"{subject_id}/{subject_id}_{scenario}.mat"
    reference_path = f"{subject_id}/{subject_id}_{scenario}_Mindray.mat"
    if MAT_PATH.fullmatch(radar_path) is None:
        raise AdmissionError("Unknown source participant or scenario")
    radar_data = _mat(Path(files[radar_path]))
    reference_data = _mat(Path(files[reference_path]))
    radar = radar_data["Radar"]
    signals = {"VitalSig": _vector(radar_data["VitalSig"], "VitalSig")}
    times = {"VitalSig": _vector(_field(radar, "t_frame"), "Radar.t_frame")}
    rates = {"VitalSig": _scalar(_field(radar, "fs"), "Radar.fs")}
    if (len(times["VitalSig"]) != len(signals["VitalSig"])
            or not np.all(np.isfinite(times["VitalSig"]))
            or np.any(np.diff(times["VitalSig"]) <= 0)):
        raise IntegrityError("Radar timestamps must be finite, ordered and match VitalSig")
    if "T_frame" in radar_data and not math.isclose(
            rates["VitalSig"] * _scalar(radar_data["T_frame"], "T_frame"), 1.0,
            rel_tol=1e-9, abs_tol=1e-12):
        raise IntegrityError("Radar.fs and T_frame are inconsistent")
    for name, frequency_field in REFERENCE_CHANNELS.items():
        signals[name] = _vector(reference_data[name], name)
        rates[name] = _scalar(reference_data[frequency_field], frequency_field)
        times[name] = np.arange(1, len(signals[name]) + 1, dtype=np.float64) / rates[name]
    participant = f"{DATASET_ID}:subject:{subject_id}"
    return {
        "schema_version": 1, "dataset_id": DATASET_ID, "source_id": DATASET_ID,
        "source_version": SOURCE_VERSION, "source_role": "paired_contactless_reference",
        "record_id": f"{subject_id}_{scenario}",
        "recording_id": f"{DATASET_ID}:{SOURCE_VERSION}:{subject_id}:{scenario}",
        "participant_id": participant, "participant_group_id": participant,
        "session_id": f"{participant}:session:{scenario}", "scenario": scenario,
        "participant_identity_evidence": "Source README VS01..VS24 subject-directory convention",
        "signals": signals, "time_s_by_signal": times, "sampling_rate_hz_by_signal": rates,
        "clock_domain_by_signal": {name: "source_radar_relative" if name == "VitalSig"
                                    else "derived_reference_relative" for name in signals},
        "time_origin_by_signal": {name: "observed_Radar.t_frame" if name == "VitalSig"
                                   else "derived_arange_1_to_n_divided_by_source_Fs" for name in signals},
        "units": {name: "mm" if name == "VitalSig" else "unknown" for name in signals},
        "value_origin": {name: "author_derived_displacement" if name == "VitalSig"
                         else "author_preprocessed_reference" if name.startswith("ecg_")
                         else "observed_author_exported" for name in signals},
        "clock_uncertainty_seconds": None, "resampled": False, "interpolated": False,
        "alignment_applied": False,
        "pairing": "same source participant/scenario; simultaneous acquisition per authors",
        "source_objects": {"radar": str(files[radar_path]), "reference": str(files[reference_path])},
        "format_evidence": FORMAT_EVIDENCE,
        "benchmark_status": "held", "scientific_qualification": "not_assessed",
        "limitations": [
            "VitalSig is author-derived displacement, not raw ADC or complex radar data.",
            "Reference amplitude calibration is not established by inspected scripts.",
            "Respiration is impedance effort, not measured airflow.",
            "Reference clocks follow author plotting convention; no device lag is corrected.",
            "Published NTP and post-hoc correlation do not establish precise event timing.",
            "Apnea denotes a voluntary breath-hold protocol in healthy adults.",
            "BP and monitor summary fields are not mapped as continuous waveforms.",
        ],
    }


def _write_json(path: Path, value: Mapping) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if os.environ.get("GITHUB_ACTIONS") != "true":
        parser.error("Real acquisition and inspection must run in GitHub Actions")
    if args.output.exists():
        parser.error("Use a fresh output directory; existing attempts are immutable")
    _ensure_directory(args.output)
    source_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    attempt = {
        "dataset_id": DATASET_ID, "source_version": SOURCE_VERSION,
        "started_utc": datetime.now(timezone.utc).isoformat(), "execution_status": "failed",
        "benchmark_status": "held", "scientific_qualification": "not_assessed",
        "publication_status": "not_admitted", "durable_preservation_status": "not_received",
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "source_commit": source_commit,
        "trigger_commit": os.environ.get("GITHUB_SHA"),
        "github_run_url": "https://github.com/" + os.environ.get("GITHUB_REPOSITORY", "edithatogo/physiology-medallion") + "/actions/runs/" + os.environ.get("GITHUB_RUN_ID", "unknown"),
        "runtime_packages": {name: importlib.metadata.version(name) for name in ("numpy", "scipy")},
        "scope": "source acquisition and MAT variable/shape/sampling metadata inspection only",
        "hold_reasons": ["No frozen CORA physiological benchmark executed",
                         "Per-record clock and reference-target qualification pending",
                         "Scientific review and durable preservation receipt pending"],
    }
    try:
        raw_manifest = args.manifest.read_bytes()
        manifest = json.loads(raw_manifest)
        metadata_name = manifest["source_metadata_file"]
        if metadata_name != "cora120-primary-metadata-1.3.json":
            raise AdmissionError("Unexpected primary metadata path")
        metadata_bytes = (args.manifest.parent / metadata_name).read_bytes()
        attempt["manifest_sha256"] = hashlib.sha256(raw_manifest).hexdigest()
        attempt["primary_metadata_sha256"] = hashlib.sha256(metadata_bytes).hexdigest()
        root = Path(__file__).resolve().parents[2]
        definition = {
            "source_commit": source_commit, "dataset_id": DATASET_ID,
            "source_version": SOURCE_VERSION,
            "manifest_sha256": attempt["manifest_sha256"],
            "primary_metadata_sha256": attempt["primary_metadata_sha256"],
            "files": {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in (
                "src/physiology_medallion/radar.py", "src/physiology_medallion/intake.py",
                "requirements.lock", "catalogue/cora120-format-contract.json")},
            "operation": "original_object_acquisition_and_format_inspection_only",
        }
        attempt["definition_id"] = "sha256:" + hashlib.sha256(
            json.dumps(definition, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        _write_json(args.output / "freeze.json", {
            "definition": definition, "definition_id": attempt["definition_id"],
            "frozen_before_acquisition": True, "started_utc": attempt["started_utc"],
        })
        (args.output / "source-manifest.json").write_bytes(raw_manifest)
        (args.output / "source-primary-metadata.json").write_bytes(metadata_bytes)
        files, receipts = acquire_cora_objects(manifest, metadata_bytes, args.output)
        _write_json(args.output / "intake-receipt.json", {
            "dataset_id": DATASET_ID, "source_version": SOURCE_VERSION, "status": "verified",
            "rights": "CC0-1.0", "object_count": len(receipts),
            "total_size_bytes": sum(item["size_bytes"] for item in receipts), "objects": receipts,
            "scientific_qualification": "not_assessed", "durable_preservation_status": "not_received",
        })
        inspections = [inspect_cora_mat(path, name) for name, path in files.items() if name.endswith(".mat")]
        issues = sum(item["status"] != "metadata_inspected" for item in inspections)
        _write_json(args.output / "mat-inspection.json", {
            "dataset_id": DATASET_ID, "source_version": SOURCE_VERSION,
            "format_evidence": FORMAT_EVIDENCE, "waveform_values_exported": False,
            "object_count": len(inspections), "objects_with_issues": issues,
            "objects": inspections, "benchmark_status": "held",
        })
        attempt.update(execution_status="executed" if issues == 0 else "partial",
                       acquired_objects=len(receipts), inspected_mat_objects=len(inspections),
                       objects_with_inspection_issues=issues)
        exit_code = 0 if issues == 0 else 2
    except Exception as exc:
        attempt["error"] = {"type": type(exc).__name__, "message": str(exc)}
        exit_code = 1
    attempt["finished_utc"] = datetime.now(timezone.utc).isoformat()
    _write_json(args.output / "attempt.json", attempt)
    print(json.dumps(attempt, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
