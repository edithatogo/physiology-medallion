#!/usr/bin/env python3
"""Validate catalogue consistency; this does not qualify sources or science."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlparse


def validate_catalogue(document):
    errors = []
    sources = document.get("sources")
    if not isinstance(sources, list) or not sources:
        return ["sources must be a nonempty list"]
    if document.get("total_sources") != len(sources):
        errors.append("total_sources does not match sources")
    if document.get("search_status") not in {"ongoing", "completed_with_scope"}:
        errors.append("missing bounded search status")
    states = {
        "metadata": {"admitted", "candidate", "blocked"},
        "acquisition": {"conditionally_eligible", "eligible", "admitted", "restricted", "blocked"},
        "analysis": {"not_admitted", "admitted", "blocked"},
        "publication": {"not_admitted", "admitted", "blocked"},
    }
    seen = set()
    for index, source in enumerate(sources):
        if not isinstance(source, dict):
            errors.append(f"source[{index}] must be an object")
            continue
        sid = source.get("id", f"source[{index}]")
        if not isinstance(sid, str) or not sid:
            errors.append(f"source[{index}] has no identifier")
            continue
        if sid in seen:
            errors.append(f"{sid}: duplicate identifier")
        seen.add(sid)
        for field in ("title", "canonical_url", "source_version", "modalities", "evidence"):
            if not source.get(field):
                errors.append(f"{sid}: missing {field}")
        if urlparse(source.get("canonical_url", "")).scheme != "https":
            errors.append(f"{sid}: source URL must use HTTPS")
        evidence = source.get("evidence", [])
        if not isinstance(evidence, list) or any(
            not isinstance(e, dict) or not e.get("url") or not e.get("kind")
            for e in evidence
        ):
            errors.append(f"{sid}: evidence needs URLs and evidence kinds")
        admission = source.get("admission", {})
        for stage, allowed in states.items():
            decision = admission.get(stage, {})
            if not isinstance(decision, dict) or decision.get("status") not in allowed:
                errors.append(f"{sid}: invalid {stage} status")
        acquisition = admission.get("acquisition", {})
        rights = source.get("rights_disposition", {})
        if not rights.get("dataset_license"):
            errors.append(f"{sid}: missing dataset rights")
        if acquisition.get("status") in {"eligible", "admitted"}:
            if not rights.get("primary_terms_verified"):
                errors.append(f"{sid}: acquisition needs verified primary terms")
            if not acquisition.get("exact_objects_verified"):
                errors.append(f"{sid}: acquisition needs exact verified objects")
            if not acquisition.get("pinned_preservation_checksum"):
                errors.append(f"{sid}: acquisition needs a pinned checksum")
        for stage in ("analysis", "publication"):
            decision = admission.get(stage, {})
            if decision.get("status") == "admitted" and not decision.get("evidence_receipts"):
                errors.append(f"{sid}: {stage} needs original evidence receipts")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", nargs="?", type=Path,
                        default=Path(__file__).resolve().parents[1] / "catalogue" / "sources.json")
    document = json.loads(parser.parse_args().catalogue.read_text())
    errors = validate_catalogue(document)
    print(json.dumps({
        "validation": "failed" if errors else "passed",
        "sources": len(document.get("sources", [])),
        "scientific_qualification": "not_assessed_by_catalogue_validation",
        "errors": errors,
    }, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
