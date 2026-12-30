"""Validate the bounded metadata package; never acquire or analyse physiology."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
from datetime import datetime, timezone
from pathlib import Path

import fastjsonschema


ROOT = Path(__file__).resolve().parent


def read(name: str):
    return json.loads((ROOT / name).read_text())


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def local_file(name: str) -> Path:
    path = (ROOT / name).resolve()
    if ROOT not in path.parents:
        raise ValueError(f"Evidence path is outside package: {name}")
    if not path.is_file():
        raise ValueError(f"Evidence file missing: {name}")
    return path


def verify_binding(binding: dict, key: str) -> None:
    path = local_file(binding[key])
    if digest(path) != binding["sha256"]:
        raise ValueError(f"Evidence digest mismatch: {binding[key]}")


def main() -> None:
    if importlib.metadata.version("fastjsonschema") != "2.21.2":
        raise ValueError("Use the exact dependency in requirements.lock")
    schema = read("source-census.schema.json")
    catalogue = read("additional-sources.json")
    fastjsonschema.compile(schema, use_default=False)(catalogue)
    sources = catalogue["sources"]
    if len(sources) != catalogue["total_sources"]:
        raise ValueError("Source count differs from actual entries")
    for key in ("id", "canonical_url"):
        if len({s[key] for s in sources}) != len(sources):
            raise ValueError(f"Duplicate source {key}")
    for source in sources:
        for stage in ("analysis", "publication"):
            if source["admission"][stage]["status"] != "not_admitted":
                raise ValueError(f"Unsupported {stage} advancement: {source['id']}")
        for binding in source["evidence"]:
            if "preserved_metadata_path" in binding:
                verify_binding(binding, "preserved_metadata_path")
    receipts = read("retrieval-receipts.json")
    preserved = [r for r in receipts if r["preserved_in_this_package"]]
    for receipt in preserved:
        verify_binding(receipt, "file")
        if local_file(receipt["file"]).stat().st_size != receipt["bytes"]:
            raise ValueError(f"Receipt length mismatch: {receipt['file']}")
        if receipt.get("status") != 200:
            raise ValueError("Non-success marked preserved")
    contract = read("omusense-source-contract-evidence.json")
    verify_binding(contract["source"]["metadata_receipt"], "local_file")
    verify_binding(contract["author_code"]["tree_receipt"], "local_file")
    if contract["source"]["archive_acquired"] or contract["source"]["inner_archive_inventory_verified"]:
        raise ValueError("This package cannot assert OMuSense archive acquisition")
    if contract["author_code"]["public_code_executed"]:
        raise ValueError("This metadata package must not execute author code")
    for r in contract["reference_independence"]:
        if r.startswith("measured_") and contract["reference_independence"][r] != "not_established":
            raise ValueError("Unreviewed OMuSense reference promotion")
    manifest = read("evidence-manifest.json")
    for artifact in manifest["artifacts"]:
        verify_binding(artifact, "path")
        if local_file(artifact["path"]).stat().st_size != artifact["bytes"]:
            raise ValueError("Manifest byte length mismatch")
    log = read("systematic-search-log.json")
    result = {
        "schema_version": "0.1.0",
        "executed_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "source_assessed_on": catalogue["assessed_on"],
        "activity": "metadata_schema_scope_and_hash_verification_only",
        "passed": True,
        "source_count": len(sources),
        "query_count": len(log["queries"]),
        "preserved_original_metadata_receipts": len(preserved),
        "manifest_objects_verified": len(manifest["artifacts"]),
        "catalogue_sha256": digest(ROOT / "additional-sources.json"),
        "schema_sha256": digest(ROOT / "source-census.schema.json"),
        "manifest_sha256": digest(ROOT / "evidence-manifest.json"),
        "validator_sha256": digest(Path(__file__)),
        "schema_validator": "fastjsonschema==2.21.2",
        "physical_source_objects_acquired_by_package": 0,
        "physiological_analysis": "not_executed",
        "scientific_qualification": "none",
        "receiving_ci": "not_established_by_this_receipt",
        "durable_preservation": "not_established_by_this_receipt",
    }
    (ROOT / "validation-receipt.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
