"""Check vendored identities and synthetic metadata contracts; no research run."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from xml.etree import ElementTree as ET

import fastjsonschema

ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def expect_rejection(function, value) -> None:
    try:
        function(value)
    except (ValueError, fastjsonschema.JsonSchemaException):
        return
    raise AssertionError("Invalid synthetic contract was accepted")


def verify() -> dict:
    checks = []
    vendor = ROOT / "vendor/repository_standards"
    provenance = json.loads((vendor / "provenance.json").read_text())
    for entry in provenance["files"]:
        data = (vendor / entry["path"]).read_bytes()
        assert len(data) == entry["bytes"]
        assert hashlib.sha256(data).hexdigest() == entry["sha256"]
        blob = b"blob " + str(len(data)).encode() + b"\0" + data
        assert hashlib.sha1(blob).hexdigest() == entry["git_blob_sha1"]
        assert entry["modified"] is False
    checks.append("three_original_vendor_objects_equal_pinned_blobs")
    shared = load_module("research_evidence", vendor / "scripts/research_evidence.py")
    held = lambda role: {"role": role, "retention": "held", "reason": "Synthetic software-contract case; no real artifact."}
    definition = {"repository": "synthetic/example", "source_revision": "a" * 64,
                  "protocol": held("protocol"), "inputs": [held("inputs")],
                  "pipeline": held("pipeline"), "environment": held("environment"),
                  "parameters": held("parameters")}
    envelope = {"schema_version": 1, "experiment_id": "synthetic-contract-only",
                "record_mode": "prospective", "definition": definition,
                "run_id": shared.definition_id(definition),
                "attempt": {"id": "not-an-execution", "observed_at": "2026-12-30T00:00:00Z",
                            "execution_status": "not_run", "scientific_status": "not_assessed",
                            "publication_status": "not_published", "evidence": [held("evidence")],
                            "outputs": [held("outputs")], "limitations": ["Synthetic schema exercise only"]},
                "diagrams": {key: held(key) for key in ("bpmn", "mermaid", "erd")}}
    for length in (40, 64):
        envelope["definition"]["source_revision"] = "a" * length
        envelope["run_id"] = shared.definition_id(envelope["definition"])
        shared.validate(envelope)
    for revision in ("a" * 41, "0" * 64):
        invalid = copy.deepcopy(envelope)
        invalid["definition"]["source_revision"] = revision
        invalid["run_id"] = shared.definition_id(invalid["definition"])
        expect_rejection(shared.validate, invalid)
    invalid = copy.deepcopy(envelope)
    invalid["definition"]["source_revision"] = "b" * 64
    expect_rejection(shared.validate, invalid)
    checks.append("unchanged_shared_envelope_accepts_40_and_64_rejects_unbound_definition")

    schema = json.loads((ROOT / "schemas/recording.schema.json").read_text())
    validate_record = fastjsonschema.compile(schema)
    digest = "a" * 64
    recording = {
        "schema_version": 1, "dataset_id": "fixture:synthetic", "source_version": "v1",
        "source_role": "synthetic", "participant_id": "fixture:synthetic:person01",
        "group_id": "fixture:synthetic:person01", "group_basis": "synthetic_identity",
        "session_id": "session01", "recording_id": "record01",
        "population": {"cohort": "Software fixture", "clinical_context": "None", "age_scope": "synthetic"},
        "sensors": [{"id": "sensor01", "modality": "synthetic", "instrument": None, "purpose": "simulation"}],
        "clocks": [{"id": "clock01", "time_origin": "synthetic relative origin", "original_unit": "s",
                    "timing_uncertainty_seconds": None, "uncertainty_disposition": "unknown",
                    "alignment_status": "source_timebase_preserved", "applied_offset_seconds": 0,
                    "missing_intervals": []}],
        "channels": [{"id": "channel01", "sensor_id": "sensor01", "clock_id": "clock01",
                      "measurement_semantics": "respiratory_impedance_effort_surrogate", "unit": "arbitrary",
                      "nominal_sample_rate_hz": 125, "value_origin": "simulated", "source_columns": ["RESP"],
                      "source_object_sha256": digest}],
        "pairing": {"kind": "synthetic", "channel_ids": ["channel01"],
                    "evidence_ref": "synthetic-fixture", "timing_limitations": "No measured observations"},
        "rights_ref": "authored-synthetic-fixture",
        "input_objects": [{"path": "fixture", "sha256": digest, "representation": "synthetic"}],
        "transformations": []}
    validate_record(recording)
    for field, value in (("value_origin", "observed"), ("nominal_sample_rate_hz", 0)):
        invalid = copy.deepcopy(recording)
        invalid["channels"][0][field] = value
        expect_rejection(validate_record, invalid)
    invalid = copy.deepcopy(recording)
    invalid["participant_id"] = "person01"
    expect_rejection(validate_record, invalid)
    checks.append("synthetic_recording_rejects_observed_origin_nonpositive_sampling_and_unnamespaced_identity")
    invalid = copy.deepcopy(recording)
    invalid["clocks"][0]["timing_uncertainty_seconds"] = 0
    expect_rejection(validate_record, invalid)
    invalid = copy.deepcopy(recording)
    invalid["clocks"][0]["uncertainty_disposition"] = "documented"
    expect_rejection(validate_record, invalid)
    checks.append("unknown_clock_uncertainty_is_not_zero_and_documented_uncertainty_is_numeric")

    programme = json.loads((ROOT / "conductor/work-packages.json").read_text())
    packages = {item["id"]: item for item in programme["work_packages"]}
    readiness = json.loads((ROOT / "conductor/readiness.json").read_text())
    assert set(packages) == {item["id"] for item in readiness["work_packages"]}
    complete = set()
    while len(complete) != len(packages):
        ready = {key for key, item in packages.items() if set(item["depends_on"]) <= complete}
        assert ready - complete, "Unknown dependency or package cycle"
        complete |= ready
    checks.append("programme_dependencies_are_acyclic_and_readiness_has_matching_package_ids")
    renderer = load_module("render_diagrams", ROOT / "conductor/render_diagrams.py")
    for path, expected in renderer.render().items():
        assert (ROOT / path).read_text() == expected, f"Stale generated diagram: {path}"
    bpmn = ET.parse(ROOT / "docs/pipeline.bpmn")
    ns = shared.NS
    assert bpmn.find(".//bpmn:process", ns).attrib["isExecutable"] == "false"
    graph = json.loads((ROOT / "conductor/pipeline.json").read_text())
    actual = {(f.attrib["sourceRef"], f.attrib["targetRef"]) for f in bpmn.findall(".//bpmn:sequenceFlow", ns)}
    assert {(edge["from"], edge["to"]) for edge in graph["edges"]} <= actual
    checks.append("diagrams_match_canonical_stage_graph_and_bpmn_is_nonexecutable")
    return {"status": "passed", "checks": checks,
            "scope": "Local synthetic software and source-identity verification only",
            "research_execution": False, "scientific_qualification": False}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
