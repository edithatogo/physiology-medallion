"""Bounded, explicitly admitted BIDMC intake and lossless numerical CSV reading.

This module performs acquisition and format validation. It estimates no physiology.
"""
from __future__ import annotations

import csv
import hashlib
from http.client import IncompleteRead
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import socket
import tempfile
import time
from typing import Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

import numpy as np

DATASET_ID = "physionet:bidmc"
SOURCE_VERSION = "1.0.0"
BASE_URL = "https://physionet.org/files/bidmc/1.0.0/"
DOCUMENTS = {"LICENSE", "README", "ANNOTATORS", "DBS", "RECORDS", "SHA256SUMS.txt"}
CSV_PATH = re.compile(r"bidmc_csv/bidmc_(0[1-9]|[1-4][0-9]|5[0-3])_(Signals\.csv|Numerics\.csv|Breaths\.csv|Fix\.txt)\Z")


class AdmissionError(ValueError):
    """Source admission or source identity does not permit this operation."""


class IntegrityError(ValueError):
    """A source object or immutable cache entry failed its contract."""


class AcquisitionError(RuntimeError):
    """A source transport failed, with its exact object and attempt retained."""


def _transient_transport(error: Exception) -> bool:
    if isinstance(error, HTTPError):
        return error.code in {502, 503, 504}
    if isinstance(error, URLError):
        error = error.reason
    return (isinstance(error, (TimeoutError, ConnectionError, IncompleteRead))
            or isinstance(error, socket.gaierror) and error.errno == socket.EAI_AGAIN)


def _log_progress(event: dict) -> None:
    print(json.dumps(event, allow_nan=False), flush=True)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open_url(url: str, timeout: float):
    return build_opener(_NoRedirect()).open(
        Request(url, headers={"User-Agent": "physiology-medallion-research-intake/1"}),
        timeout=timeout,
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _checked_entries(manifest: Mapping, admission: Mapping) -> list[dict]:
    if manifest.get("dataset_id") != DATASET_ID or manifest.get("source_version") != SOURCE_VERSION:
        raise AdmissionError("Only the pinned BIDMC 1.0.0 source is supported")
    if (admission.get("dataset_id") != DATASET_ID
            or admission.get("source_version") != SOURCE_VERSION
            or admission.get("acquisition") is not True):
        raise AdmissionError("Explicit acquisition admission matching source and version is required")
    entries = list(manifest.get("documents", [])) + list(manifest.get("objects", []))
    upstream = manifest.get("upstream_manifest")
    if upstream:
        entries.append({"path": "SHA256SUMS.txt", **dict(upstream)})
    checked: dict[str, dict] = {}
    if not entries:
        raise AdmissionError("No pinned source objects")
    for entry in entries:
        path = entry.get("path", "")
        if not isinstance(path, str) or not (path in DOCUMENTS or CSV_PATH.fullmatch(path)):
            raise AdmissionError(f"Source object is outside the BIDMC allowlist: {path!r}")
        if PurePosixPath(path).is_absolute() or ".." in PurePosixPath(path).parts:
            raise AdmissionError("Invalid source path")
        url = entry.get("url")
        if url != BASE_URL + path:
            raise AdmissionError("Object URL does not match its approved source path")
        split = urlsplit(url)
        if split.scheme != "https" or split.netloc != "physionet.org" or split.query or split.fragment:
            raise AdmissionError("Unapproved object URL")
        expected = entry.get("sha256", "")
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise AdmissionError("Every object requires a pinned lowercase SHA256")
        previous = checked.get(path)
        if previous and previous["sha256"] != expected:
            raise AdmissionError("Conflicting pinned hashes for one original path")
        checked[path] = dict(entry)
    if not {"LICENSE", "README"}.issubset(checked):
        raise AdmissionError("Source LICENSE and README must accompany intake")
    return list(checked.values())


def _download(entry: Mapping, destination: Path, limit: int, timeout: float) -> None:
    temporary = None
    try:
        with _open_url(entry["url"], timeout) as response:
            if response.geturl() != entry["url"]:
                raise AdmissionError("Source redirect is not admitted")
            length = response.headers.get("Content-Length")
            if length is not None and (not str(length).isdigit() or int(length) > limit):
                raise IntegrityError("Declared download size exceeds budget or is malformed")
            with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".partial-", delete=False) as stream:
                temporary = Path(stream.name)
                digest = hashlib.sha256()
                total = 0
                while True:
                    chunk = response.read(min(1024 * 1024, limit - total + 1))
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > limit:
                        raise IntegrityError("Download exceeds configured byte budget")
                    digest.update(chunk)
                    stream.write(chunk)
                stream.flush()
                os.fsync(stream.fileno())
            if length is not None and total != int(length):
                raise IntegrityError("Download length differs from Content-Length")
            if digest.hexdigest() != entry["sha256"]:
                raise IntegrityError("Downloaded object SHA256 differs from pinned source hash")
            # Never replace an immutable object, including after concurrent acquisition.
            try:
                os.link(temporary, destination)
            except FileExistsError:
                if _sha256(destination) != entry["sha256"]:
                    raise IntegrityError("Existing content-addressed object is corrupt")
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def acquire_bidmc_objects(
    manifest: Mapping,
    cache_dir: str | Path,
    *,
    admission: Mapping,
    max_file_bytes: int = 8_000_000,
    max_total_bytes: int = 250_000_000,
    timeout: float = 60,
    on_progress: Callable[[dict], None] | None = None,
) -> dict[str, Path]:
    """Acquire only approved pinned objects; return original-path to local-path mapping.

    Existing cache and original-name entries are rehashed on every invocation.
    Byte budgets apply to requested objects even when already cached. A corrupt
    entry raises rather than being overwritten. Source bytes are never modified.
    Each download has at most three attempts, retrying transient transport errors
    only. JSON-safe progress events go to the callback, or stdout if omitted.
    A verified event means both cache names identify the pinned complete bytes.
    """
    entries = _checked_entries(manifest, admission)
    if min(max_file_bytes, max_total_bytes) <= 0 or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Byte budgets and timeout must be positive")
    progress = on_progress if on_progress is not None else _log_progress
    cache_dir = Path(cache_dir)
    object_dir = cache_dir / "objects" / "sha256"
    original_dir = cache_dir / "sources" / "physionet-bidmc" / SOURCE_VERSION
    object_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Path] = {}
    used = 0
    for entry in entries:
        context = {"dataset_id": DATASET_ID, "path": entry["path"], "url": entry["url"],
                   "sha256": entry["sha256"], "max_attempts": 3}
        attempt = 0
        cached = object_dir / entry["sha256"]
        was_cached = cached.exists()
        progress({**context, "event": "started", "cached": was_cached})
        try:
            limit = min(max_file_bytes, max_total_bytes - used)
            if limit <= 0:
                raise IntegrityError("Total intake byte budget exhausted")
            if cached.is_symlink():
                raise IntegrityError("Content-addressed objects may not be symlinks")
            if was_cached:
                if cached.stat().st_size > limit or _sha256(cached) != entry["sha256"]:
                    raise IntegrityError("Cached object failed size/hash verification")
            else:
                for attempt in range(1, 4):
                    try:
                        _download(entry, cached, limit, timeout)
                        break
                    except (OSError, IncompleteRead) as exc:
                        if attempt == 3 or not _transient_transport(exc):
                            raise AcquisitionError(
                                f"{entry['path']} failed after {attempt} download attempt(s): "
                                f"{type(exc).__name__}: {exc}"
                            ) from exc
                        delay = 2 ** attempt
                        progress({**context, "event": "retrying", "attempt": attempt,
                                  "error_type": type(exc).__name__, "error": str(exc),
                                  "retry_delay_seconds": delay})
                        time.sleep(delay)
            original = original_dir / entry["path"]
            original.parent.mkdir(parents=True, exist_ok=True)
            if original.is_symlink():
                raise IntegrityError("Original source paths may not be symlinks")
            if original.exists():
                if _sha256(original) != entry["sha256"]:
                    raise IntegrityError("Immutable original-name entry failed hash verification")
            else:
                try:
                    os.link(cached, original)
                except FileExistsError:
                    if _sha256(original) != entry["sha256"]:
                        raise IntegrityError("Concurrent original-name entry failed verification")
        except Exception as exc:
            progress({**context, "event": "failed", "attempt": attempt,
                      "error_type": type(exc).__name__, "error": str(exc),
                      "verified_objects": len(result), "verified_bytes": used})
            if isinstance(exc, (AdmissionError, IntegrityError)):
                raise type(exc)(f"{entry['path']}: {exc}") from exc
            raise
        used += cached.stat().st_size
        result[entry["path"]] = original
        progress({**context, "event": "verified", "attempt": attempt,
                  "cached": was_cached, "size_bytes": cached.stat().st_size,
                  "verified_objects": len(result), "verified_bytes": used})
    return result


def _numeric_csv(path: Path) -> tuple[list[str], dict[str, np.ndarray]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        try:
            raw_header = next(reader)
        except StopIteration as exc:
            raise IntegrityError("Empty CSV") from exc
        header = [item.strip() for item in raw_header]
        if not header or len(set(header)) != len(header) or any(not item for item in header):
            raise IntegrityError("CSV headers must be unique and nonempty")
        columns: list[list[float]] = [[] for _ in header]
        for number, row in enumerate(reader, start=2):
            if not row or all(not item.strip() for item in row):
                continue
            if len(row) != len(header):
                raise IntegrityError(f"CSV row {number} has the wrong column count")
            for index, cell in enumerate(row):
                token = cell.strip()
                if token.lower() in {"", "nan", "na", "n/a"}:
                    value = math.nan
                else:
                    try:
                        value = float(token)
                    except ValueError as exc:
                        raise IntegrityError(f"Nonnumeric CSV cell at row {number}") from exc
                    if not math.isfinite(value):
                        raise IntegrityError(f"Infinite or unsupported nonfinite CSV value at row {number}")
                columns[index].append(value)
    return header, {name: np.asarray(values, dtype=np.float64) for name, values in zip(header, columns)}


def _time_contract(values: np.ndarray, name: str) -> None:
    if values.size < 2 or not np.all(np.isfinite(values)):
        raise IntegrityError(f"{name} needs at least two finite timestamps")
    if np.any(np.diff(values) <= 0):
        raise IntegrityError(f"{name} timestamps must be strictly increasing")


def _fixed_metadata(path: Path) -> tuple[str, dict[str, str]]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if not lines:
        raise IntegrityError("Empty fixed-metadata object")
    fields: dict[str, str] = {}
    for line in lines[1:]:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key, value = key.strip(), value.strip()
        if key in fields:
            raise IntegrityError("Repeated fixed-metadata key")
        fields[key] = value
    return lines[0].strip(), fields


def read_bidmc_record(
    files: Mapping[str, str | Path],
    record_id: str | int,
    *,
    annotation_sample_origin: int | None = None,
) -> dict:
    """Read one verified record without interpolation, resampling, or estimation.

    Annotation sample origin is not specified by the source README. By default,
    seconds use published waveform timestamps indexed by sample_number (zero-based)
    and carry an explicit possible one-sample offset (8ms at the nominal rate).
    Raw sample labels are preserved. Callers needing exact event timing must
    first establish the convention; a chosen origin is labelled as chosen,
    not source-verified. A shift is constant only for regular timestamps, and
    even a constant shift can change event membership at a window boundary.
    """
    text_id = str(record_id)
    if not re.fullmatch(r"\d{1,2}", text_id) or not 1 <= int(text_id) <= 53:
        raise AdmissionError("BIDMC record must be between 01 and 53")
    record_id = f"{int(text_id):02d}"
    if annotation_sample_origin not in {None, 0, 1}:
        raise ValueError("Annotation sample origin must be 0, 1, or unknown (None)")
    prefix = f"bidmc_csv/bidmc_{record_id}_"
    required = {suffix: Path(files[prefix + suffix]) for suffix in
                ("Signals.csv", "Breaths.csv", "Numerics.csv", "Fix.txt")}
    fixed_record, fixed = _fixed_metadata(required["Fix.txt"])
    if fixed_record != f"bidmc_{record_id}":
        raise IntegrityError("Fixed metadata identifies a different record")
    subject = fixed.get("MIMIC II matched wdb ID", "")
    if not re.fullmatch(r"s\d{5,}", subject):
        raise AdmissionError("Verified source participant identifier is required for analytical admission")
    segment = fixed.get("MIMIC II data segment", "")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}-\d{2}-\d{2}(?:-\d{2})?", segment):
        raise AdmissionError("Documented source session segment is required")
    if fixed.get("Signals sampling frequency") != "125 Hz":
        raise IntegrityError("Unexpected source waveform sampling rate")
    if fixed.get("Numerics sampling frequency") != "1 Hz":
        raise IntegrityError("Unexpected source numeric sampling rate")
    declared_signals = [part.strip() for part in fixed.get("Signals", "").split(";")]
    declared_numerics = [part.strip() for part in fixed.get("Numerics", "").split(";")]
    signal_header, signal_columns = _numeric_csv(required["Signals.csv"])
    numeric_header, numeric_columns = _numeric_csv(required["Numerics.csv"])
    breath_header, breath_columns = _numeric_csv(required["Breaths.csv"])
    if signal_header != ["Time [s]", *declared_signals]:
        raise IntegrityError("Signal CSV header differs from source fixed metadata")
    if not {"RESP", "PLETH", "II"}.issubset(declared_signals):
        raise IntegrityError("Required reference waveform channels are absent")
    if numeric_header != ["Time [s]", "HR", "PULSE", "RESP", "SpO2"] or declared_numerics != numeric_header[1:]:
        raise IntegrityError("Unexpected numeric channel semantics")
    expected_breath_header = ["breaths ann1 [signal sample no]", "breaths ann2 [signal sample no]"]
    if breath_header != expected_breath_header:
        raise IntegrityError("Unexpected manual breath annotation header")
    time_s = signal_columns.pop("Time [s]")
    numerics_time_s = numeric_columns.pop("Time [s]")
    _time_contract(time_s, "waveform")
    _time_contract(numerics_time_s, "numerics")
    if time_s[0] < 0 or numerics_time_s[0] < 0:
        raise IntegrityError("Relative timestamps may not precede source start")
    samples: dict[str, np.ndarray] = {}
    breaths: dict[str, np.ndarray] = {}
    origin = 0 if annotation_sample_origin is None else annotation_sample_origin
    for number, column in enumerate(expected_breath_header, 1):
        key = f"annotator_{number}"
        events = breath_columns[column][~np.isnan(breath_columns[column])]
        if np.any(events != np.floor(events)) or np.any(events < origin) or np.any(np.diff(events) <= 0):
            raise IntegrityError("Breath sample labels must be nonnegative, integral and ordered")
        maximum = len(time_s) - 1 + origin
        if np.any(events > maximum):
            raise IntegrityError("Breath sample label is outside the waveform")
        samples[key] = events.copy()
        breaths[key] = time_s[(events - origin).astype(np.int64)].copy()
    participant_id = f"{DATASET_ID}:subject:{subject}"
    recording_id = f"{DATASET_ID}:{SOURCE_VERSION}:record:{record_id}"
    return {
        "schema_version": 1,
        "dataset_id": DATASET_ID,
        "source_id": DATASET_ID,
        "source_version": SOURCE_VERSION,
        "source_role": "clinical_reference_only",
        "record_id": record_id,
        "recording_id": recording_id,
        "participant_id": participant_id,
        "participant_group_id": participant_id,
        "session_id": f"{participant_id}:session:{segment}",
        "participant_identity_evidence": "MIMIC II matched wdb ID in original Fix.txt",
        "time_s": time_s,
        "signals": signal_columns,
        "numerics_time_s": numerics_time_s,
        "numerics": numeric_columns,
        "breaths": breaths,
        "breath_sample_numbers": samples,
        "nominal_sample_rate_hz": 125.0,
        "numeric_nominal_sample_rate_hz": 1.0,
        "sampling_rate_hz": 125.0,
        "clock_uncertainty_seconds": None,
        "clock_domain": "source_record_relative_time",
        "timing": {
            "timestamp_origin": "published_relative_seconds",
            "resampled": False,
            "interpolated": False,
            "signal_gap_count": int(np.count_nonzero(np.diff(time_s) > 1.5 / 125.0)),
            "signal_median_interval_seconds": float(np.median(np.diff(time_s))),
            "annotation_sample_origin": annotation_sample_origin,
            "annotation_origin_source_verified": False,
            "annotation_possible_constant_offset_seconds": (
                1.0 / 125.0 if annotation_sample_origin is None
                and np.allclose(np.diff(time_s), 1.0 / 125.0, rtol=0, atol=1e-7)
                else None
            ),
            "annotation_possible_index_shift_samples": 1 if annotation_sample_origin is None else None,
            "annotation_possible_max_offset_seconds": (
                float(np.max(np.diff(time_s))) if annotation_sample_origin is None else None
            ),
            "annotation_time_rule": f"published_signal_time[published_sample_number - {origin}]",
        },
        "units": {
            "time_s": "s",
            "signals": {name: "unknown" for name in signal_columns},
            "numerics": {"HR": "beats/min", "PULSE": "pulses/min", "RESP": "breaths/min", "SpO2": "%"},
        },
        "value_origin": {"signals": "observed_author_exported", "numerics": "monitor_derived", "breaths": "manually_annotated_impedance_events"},
        "missingness": {
            "signals": {key: int(np.isnan(value).sum()) for key, value in signal_columns.items()},
            "numerics": {key: int(np.isnan(value).sum()) for key, value in numeric_columns.items()},
            "breath_column_padding": {f"annotator_{i}": int(np.isnan(breath_columns[key]).sum()) for i, key in enumerate(expected_breath_header, 1)},
        },
        "source_metadata": fixed,
        "source_objects": {key: str(value) for key, value in required.items()},
        "source_headers": {"signals": signal_header, "numerics": numeric_header, "breaths": breath_header},
        "pairing": "simultaneous_channels_within_source_record; device_delay_uncertainty_unknown",
        "limitations": ["No contactless sensor.", "RESP is impedance effort, not airflow.", "Amplitude calibration not established by CSV header.", "Annotation sample origin not source-verified; precise event timing is not qualified."],
    }
