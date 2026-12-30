#!/usr/bin/env python3
"""Receive and verify original Actions archives; publication is default-deny.

No waveform parsing, extraction, repacking, source acquisition or scientific
analysis occurs here. Only explicitly synthetic fixtures may run locally.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tempfile
import threading
import zipfile

REPOSITORY = "edithatogo/physiology-medallion"
WORKFLOW = ".github/workflows/research.yml"
ROOT = Path(__file__).resolve().parents[1]
MAX_ARCHIVE = 1024 ** 3
MAX_EXPANDED = 3 * 1024 ** 3
MAX_MEMBER = 128 * 1024 ** 2
MAX_MEMBERS = 4096
MAX_JSON = 4 * 1024 ** 2
CHUNK = 1024 ** 2
SOURCES = {
    "bidmc": ("physionet-bidmc", "experiments/bidmc-rates-v1/inputs.json"),
    "cora120": ("vitalsense_120ghz", "catalogue/cora120-objects-1.3.json"),
}


class Refusal(ValueError):
    """A required identity, integrity or eligibility condition is absent."""


def require(condition, message):
    if not condition:
        raise Refusal(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def digest_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "Duplicate JSON key")
        value[key] = item
    return value


def load_json(data):
    require(len(data) <= MAX_JSON, "JSON metadata exceeds bound")
    def reject(_value):
        raise Refusal("Nonfinite JSON value")
    return json.loads(data, object_pairs_hook=unique_object, parse_constant=reject)


def canonical_id(value):
    return "sha256:" + sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                      ensure_ascii=True, allow_nan=False).encode("ascii"))


def safe_name(name):
    require(isinstance(name, str) and name and "\\" not in name
            and not any(ord(c) < 32 or ord(c) == 127 for c in name), "Unsafe archive name")
    path = PurePosixPath(name)
    require(not path.is_absolute() and all(p not in {"", ".", ".."} for p in name.rstrip("/").split("/"))
            and ":" not in name and str(path) == name.rstrip("/"), "Unsafe archive path")
    return name.rstrip("/")


def verify_api_identity(run, artifact, expected):
    for field in ("run_id", "run_attempt", "artifact_id"):
        require(re.fullmatch(r"[1-9][0-9]*", str(expected[field])) is not None, "Invalid numeric identity")
    require(expected["source"] in SOURCES, "Unrecognised source")
    require(re.fullmatch(r"[0-9a-f]{40}", expected["source_sha"]) is not None, "Source revision must be an exact Git SHA")
    require(re.fullmatch(r"[0-9a-f]{64}", expected["archive_sha256"]) is not None, "Archive SHA-256 is required")
    require(run["id"] == int(expected["run_id"]) and run["run_attempt"] == int(expected["run_attempt"]), "Run/attempt mismatch")
    require(run["status"] == "completed" and run["path"] == WORKFLOW, "Source workflow is not a completed research attempt")
    require(run["event"] in {"pull_request", "push", "workflow_dispatch"}
            and run["head_sha"] == expected["source_sha"], "Run/source revision mismatch")
    require(run["repository"]["full_name"] == REPOSITORY
            and run["head_repository"]["full_name"] == REPOSITORY, "Unexpected source repository")
    require(artifact["id"] == int(expected["artifact_id"]) and artifact["expired"] is False, "Artifact identity/expiry mismatch")
    require(artifact["name"] == f"{expected['source']}-{expected['run_id']}-{expected['run_attempt']}", "Artifact name/attempt mismatch")
    require(artifact["workflow_run"]["id"] == run["id"]
            and artifact["workflow_run"]["head_sha"] == run["head_sha"], "Artifact/run provenance mismatch")
    require(0 < artifact["size_in_bytes"] <= MAX_ARCHIVE, "Archive size exceeds receiver bound")
    require(artifact.get("digest") == "sha256:" + expected["archive_sha256"], "GitHub artifact digest differs from expected original archive")


class Archive:
    """Hash bounded members in place; never extract or parse physiological values."""
    def __init__(self, path, artifact):
        path = Path(path)
        require(not path.is_symlink() and path.is_file(), "Archive must be a regular file")
        require(path.stat().st_size == artifact["size_in_bytes"] <= MAX_ARCHIVE, "Original ZIP size mismatch")
        require("sha256:" + digest_file(path) == artifact["digest"], "Original ZIP digest mismatch")
        self.path, self.hashes, self.sizes, self.md5 = path, {}, {}, {}
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            require(len(entries) <= MAX_MEMBERS, "Too many ZIP members")
            names, total = set(), 0
            for item in entries:
                name = safe_name(item.filename)
                require(item.orig_filename == item.filename and name.casefold() not in names, "Duplicate or ambiguous ZIP member")
                names.add(name.casefold())
                mode = stat.S_IFMT(item.external_attr >> 16)
                require(not item.flag_bits & 1 and item.compress_type in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}, "Unsupported ZIP encoding")
                require(mode in {0, stat.S_IFREG, stat.S_IFDIR} and (not item.is_dir() or mode != stat.S_IFREG), "Nonregular ZIP member")
                require(item.file_size <= MAX_MEMBER, "ZIP member exceeds bound")
                total += item.file_size
                require(total <= MAX_EXPANDED, "Expanded ZIP exceeds bound")
                if item.is_dir():
                    require(item.file_size == 0, "Nonempty directory member")
                    continue
                require(mode != stat.S_IFDIR, "Directory mode on file member")
                actual, h, m = 0, hashlib.sha256(), hashlib.md5(usedforsecurity=False)
                with archive.open(item) as stream:
                    for block in iter(lambda: stream.read(CHUNK), b""):
                        actual += len(block)
                        require(actual <= item.file_size, "ZIP stream exceeds declared size")
                        h.update(block)
                        m.update(block)
                require(actual == item.file_size, "Truncated ZIP member")
                self.hashes[name], self.md5[name], self.sizes[name] = h.hexdigest(), m.hexdigest(), actual
        for name in self.hashes:
            require(not any(str(parent) in self.hashes for parent in PurePosixPath(name).parents), "File/directory path collision")

    def raw(self, name):
        require(name in self.hashes and self.sizes[name] <= MAX_JSON, "Required bounded metadata member missing")
        with zipfile.ZipFile(self.path) as archive:
            return archive.read(name)

    def json(self, name):
        return load_json(self.raw(name))

    def verify(self, name, digest, size=None):
        require(name in self.hashes and self.hashes[name] == digest, f"Missing or mismatched member: {name}")
        require(size is None or self.sizes[name] == size, f"Member size mismatch: {name}")


def verify_references(archive, value):
    if isinstance(value, dict):
        if "locator" in value and "sha256" in value:
            archive.verify(safe_name(value["locator"]), value["sha256"])
        for item in value.values():
            verify_references(archive, item)
    elif isinstance(value, list):
        for item in value:
            verify_references(archive, item)


def verify_bidmc(archive, expected, expected_manifest):
    inventory = archive.json("artifact-manifest.json")
    paths = [entry["path"] for entry in inventory["files"]]
    require(len(paths) == len(set(paths)), "Duplicate declared inventory member")
    require(sum(entry["size_bytes"] for entry in inventory["files"]) == inventory["total_bytes"], "Inventory total mismatch")
    for entry in inventory["files"]:
        archive.verify(safe_name(entry["path"]), entry["sha256"], entry["size_bytes"])
    final, start, definition = (archive.json(p) for p in ("execution.json", "start-receipt.json", "definition.json"))
    envelope = archive.json("envelope.json")
    controls = {"execution-receipt.json", "artifact-manifest.json", "envelope.json", "verification.json"}
    require(set(final["control_receipts"]) == controls, "Incomplete control receipt bindings")
    for name, digest in final["control_receipts"].items():
        archive.verify(name, digest)
    require(start["definition_sha256"] == archive.hashes["definition.json"], "Definition byte identity mismatch")
    require(start["definition_frozen_before_acquisition"] is True, "Missing prospective freeze")
    require(start["run_id"] == final["run_id"] == envelope["run_id"] == canonical_id(definition), "Frozen definition identifier mismatch")
    require(envelope["definition"] == definition, "Envelope definition mismatch")
    require(start["attempt_id"] == final["attempt_id"] == envelope["attempt"]["id"], "Internal attempt mismatch")
    for item in (start, final, archive.json("execution-receipt.json")):
        require(item["source_revision"] == expected["source_sha"], "Checked-out source revision mismatch")
        context = item["execution"]
        require(context["repository"] == REPOSITORY
                and context["github_run_id"] == str(expected["run_id"])
                and context["github_run_attempt"] == str(expected["run_attempt"]), "Recorded execution context mismatch")
    require(definition["source_revision"] == expected["source_sha"], "Definition source mismatch")
    verify_references(archive, envelope)
    manifest_name = "frozen/experiments/bidmc-rates-v1/inputs.json"
    archive.verify(manifest_name, sha256(expected_manifest))
    inputs = load_json(expected_manifest)
    entries = [*inputs["documents"], *inputs["objects"], {"path": "SHA256SUMS.txt", **inputs["upstream_manifest"]}]
    prefix = "bronze/physionet-bidmc/1.0.0/"
    allowed = {prefix + entry["path"]: entry["sha256"] for entry in entries}
    observed = {name for name in archive.hashes if name.startswith("bronze/")}
    require(observed <= set(allowed), "Unrecognised Bronze object")
    for name in observed:
        archive.verify(name, allowed[name])
    require(not final["source_acquisition_completed"] or observed == set(allowed), "Completed acquisition has missing source objects")
    if "source_objects_preserved" in final:
        require(final["source_objects_preserved"] == len(observed), "Source count differs from original receipt")
    extras = set(archive.hashes) - set(paths) - controls - {"execution.json"}
    site_files = {"site/index.html", "site/sources.json", "site/readiness.json", "site/build-manifest.json"}
    require(not extras or extras == site_files, "Unexplained extra archive members")
    external_git_inputs = []
    if extras:
        site = archive.json("site/build-manifest.json")
        archive.verify("site/index.html", site["index_sha256"])
        input_names = [item["path"] for item in site["inputs"]]
        require(len(input_names) == len(set(input_names))
                and {"catalogue/sources.json", "conductor/readiness.json", "scripts/build_site.py"} <= set(input_names), "Incomplete/duplicate site input bindings")
        for item in site["inputs"]:
            target = {"catalogue/sources.json": "site/sources.json", "conductor/readiness.json": "site/readiness.json",
                      "summary.json": "gold/summary.json", "gold/summary.json": "gold/summary.json",
                      "outputs/bidmc/gold/summary.json": "gold/summary.json"}.get(item["path"])
            if target:
                archive.verify(target, item["sha256"])
            else:
                require(item["path"] == "scripts/build_site.py"
                        and re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) is not None, "Unexpected site input reference")
                external_git_inputs.append(item)
    return {"source_objects_verified": len(observed), "declared_inventory_members_verified": len(paths),
            "original_execution_status": final["execution_status"], "attempt_id": final["attempt_id"],
            "definition_id": final["run_id"], "scientific_status": final["scientific_status"],
            "external_site_code_digests_not_reverified": external_git_inputs,
            "recorded_trigger_sha": None, "trigger_sha_binding": "not_recorded_by_original_BIDMC_receipt",
            "original_publication_status": final["publication_status"]}


def verify_cora(archive, expected, expected_manifest):
    attempt, freeze = archive.json("attempt.json"), archive.json("freeze.json")
    require(attempt["source_commit"] == freeze["definition"]["source_commit"] == expected["source_sha"], "Checked-out source revision mismatch")
    require(attempt["github_run_id"] == str(expected["run_id"])
            and attempt["github_run_attempt"] == str(expected["run_attempt"]), "Recorded execution context mismatch")
    require(re.fullmatch(r"[0-9a-f]{40}", attempt["trigger_commit"]) is not None, "Invalid recorded trigger commit")
    if expected["event"] != "pull_request":
        require(attempt["trigger_commit"] == expected["source_sha"], "Non-PR trigger commit mismatch")
    require(freeze["frozen_before_acquisition"] is True
            and freeze["definition_id"] == attempt["definition_id"] == canonical_id(freeze["definition"]), "Frozen definition mismatch")
    archive.verify("source-manifest.json", sha256(expected_manifest))
    manifest = load_json(expected_manifest)
    require(attempt["manifest_sha256"] == freeze["definition"]["manifest_sha256"] == sha256(expected_manifest), "Manifest binding mismatch")
    require(attempt["primary_metadata_sha256"] == freeze["definition"]["primary_metadata_sha256"] == manifest["source_metadata_sha256"], "Primary metadata binding mismatch")
    archive.verify("source-primary-metadata.json", manifest["source_metadata_sha256"])
    require(manifest["dataset_id"] == attempt["dataset_id"] == "cora:vitalsense120"
            and manifest["source_version"] == attempt["source_version"] == "1.3"
            and manifest["rights"] == "CC0-1.0", "Source identity/rights mismatch")
    journal = [load_json(line) for line in archive.raw("acquisition-journal.jsonl").splitlines() if line]
    entries = {entry["path"]: entry for entry in manifest["objects"]}
    seen, object_members = set(), set()
    for entry in journal:
        require(entry["path"] in entries and entry["path"] not in seen, "Unrecognised/repeated acquired object")
        seen.add(entry["path"])
        original = entries[entry["path"]]
        require(all(entry[key] == value for key, value in original.items())
                and entry["status"] == "verified" and original["restricted"] is False, "Source receipt differs from original manifest")
        expected_original = "bronze/sources/cora-vitalsense120/1.3/" + entry["path"]
        expected_object = "bronze/objects/sha256/" + entry["sha256"]
        require(entry["original_path"] == expected_original and entry["object_path"] == expected_object, "Source/object-store location mismatch")
        for name in (expected_original, expected_object):
            archive.verify(name, entry["sha256"], original["size_bytes"])
            require(original["expected_checksum"]["type"] == "MD5"
                    and archive.md5[name] == original["expected_checksum"]["value"] == entry["md5"], "Source-native MD5 mismatch")
            object_members.add(name)
    controls = {"attempt.json", "freeze.json", "source-manifest.json", "source-primary-metadata.json", "acquisition-journal.jsonl"}
    if attempt["execution_status"] in {"executed", "partial"}:
        require("intake-receipt.json" in archive.hashes and attempt.get("acquired_objects") == len(journal), "Executed attempt lacks complete intake evidence")
    if "intake-receipt.json" in archive.hashes:
        intake = archive.json("intake-receipt.json")
        require(intake["objects"] == journal and intake["object_count"] == len(journal)
                and intake["total_size_bytes"] == sum(e["size_bytes"] for e in journal), "Intake/journal mismatch")
        require(seen == set(entries), "Completed intake has missing source objects")
        controls.add("intake-receipt.json")
    if "mat-inspection.json" in archive.hashes:
        inspection = archive.json("mat-inspection.json")
        require(inspection["waveform_values_exported"] is False
                and inspection["dataset_id"] == "cora:vitalsense120"
                and inspection["object_count"] == len(inspection["objects"]), "Inspection metadata/count mismatch")
        controls.add("mat-inspection.json")
    require(set(archive.hashes) == controls | object_members, "Unexplained extra archive members")
    return {"source_objects_verified": len(journal), "declared_inventory_members_verified": len(object_members),
            "original_execution_status": attempt["execution_status"],
            "attempt_id": f"gh-{expected['run_id']}-{expected['run_attempt']}",
            "definition_id": attempt["definition_id"], "scientific_status": attempt["scientific_qualification"],
            "recorded_trigger_sha": attempt["trigger_commit"],
            "trigger_sha_binding": "original_attempt_receipt; PR_merge_parentage_not_independently_verified",
            "original_publication_status": attempt["publication_status"]}


def publication_eligibility(catalogue, source):
    matches = [s for s in catalogue["sources"] if s["id"] == SOURCES[source][0]]
    require(len(matches) == 1, "Canonical source disposition missing/ambiguous")
    decision = matches[0]["admission"]["publication"]
    reasons = []
    if decision.get("status") != "admitted" or not decision.get("evidence_receipts"):
        reasons.append("Canonical source publication gate is not admitted with evidence receipts")
    # This receiver has no authority to grant an exact-archive publication disposition.
    reasons.append("Exact archive rights/privacy/result review has not been received")
    return {"status": "held", "reasons": reasons,
            "published": False, "scientific_qualification_granted": False}


def verify_archive(path, run, artifact, expected, expected_manifest, catalogue):
    verify_api_identity(run, artifact, expected)
    archive = Archive(path, artifact)
    expected = {**expected, "event": run["event"]}
    findings = (verify_bidmc if expected["source"] == "bidmc" else verify_cora)(archive, expected, expected_manifest)
    return {"schema_version": 1, "verified_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "repository": REPOSITORY, "source": expected["source"], "run_id": run["id"],
            "run_attempt": run["run_attempt"], "artifact_id": artifact["id"],
            "source_sha": expected["source_sha"], "run_api_head_sha": run["head_sha"],
            "recorded_trigger_sha": findings["recorded_trigger_sha"],
            "expected_source_manifest_sha256": sha256(expected_manifest),
            "canonical_catalogue_content_id": canonical_id(catalogue),
            "original_archive_sha256": expected["archive_sha256"], "original_archive_size_bytes": artifact["size_in_bytes"],
            "original_archive_repacked": False, "members_hashed": len(archive.hashes),
            "archive_integrity": "verified", "findings": findings,
            "publication": publication_eligibility(catalogue, expected["source"]),
            "durable_preservation": "not_performed", "platform_immutability": "not_assessed",
            "physiological_analysis_performed": False}


def gh_json(endpoint):
    process = subprocess.run(["gh", "api", endpoint], capture_output=True, timeout=45, check=True)
    return load_json(process.stdout)


def receive_original(endpoint, destination, expected_size):
    require(0 < expected_size <= MAX_ARCHIVE, "Archive transfer exceeds bound")
    # gh retains the established GitHub authentication/redirect implementation.
    with destination.open("xb") as output, tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(["gh", "api", endpoint], stdout=subprocess.PIPE, stderr=errors)
        deadline = threading.Timer(180, process.kill)
        deadline.start()
        total = 0
        try:
            while block := process.stdout.read(CHUNK):
                total += len(block)
                require(total <= expected_size, "Archive download exceeds API size")
                output.write(block)
            require(process.wait(timeout=30) == 0 and total == expected_size, "Archive download incomplete")
        finally:
            deadline.cancel()
            if process.poll() is None:
                process.kill()
            process.wait()
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=sorted(SOURCES), required=True)
    for key in ("run-id", "run-attempt", "artifact-id", "source-sha", "archive-sha256"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    require(os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("GITHUB_REPOSITORY") == REPOSITORY
            and os.environ.get("GITHUB_REF") == "refs/heads/main", "Real archive receiving requires the trusted main Actions workflow")
    expected = {key: getattr(args, key) for key in ("source", "run_id", "run_attempt", "artifact_id", "source_sha", "archive_sha256")}
    for key in ("run_id", "run_attempt", "artifact_id"):
        require(re.fullmatch(r"[1-9][0-9]*", expected[key]) is not None, "Invalid numeric identity")
    args.output.mkdir(parents=True, exist_ok=False)
    report = {"archive_integrity": "failed", "publication": {"status": "held", "published": False},
              "durable_preservation": "not_performed", "physiological_analysis_performed": False}
    receiver = {"requested_identity": expected,
                "receiver_started_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                "receiver_source_sha": os.environ.get("GITHUB_SHA"),
                "receiver_script_sha256": digest_file(Path(__file__))}
    try:
        run = gh_json(f"repos/{REPOSITORY}/actions/runs/{args.run_id}/attempts/{args.run_attempt}")
        artifact = gh_json(f"repos/{REPOSITORY}/actions/artifacts/{args.artifact_id}")
        for name, value in (("source-run-api.json", run), ("source-artifact-api.json", artifact)):
            data = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
            (args.output / name).write_bytes(data)
            receiver[name + "_sha256"] = sha256(data)
        verify_api_identity(run, artifact, expected)
        path = receive_original(f"repos/{REPOSITORY}/actions/artifacts/{args.artifact_id}/zip", args.output / "original-actions.zip", artifact["size_in_bytes"])
        report = verify_archive(path, run, artifact, expected, (ROOT / SOURCES[args.source][1]).read_bytes(), load_json((ROOT / "catalogue/sources.json").read_bytes()))
    except Exception as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc)}
    report.update(receiver)
    (args.output / "verification-receipt.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"archive_integrity": report["archive_integrity"], "publication": report["publication"], "durable_preservation": "not_performed"}))
    return 0 if report["archive_integrity"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
