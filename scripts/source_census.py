#!/usr/bin/env python3
"""Invoke pinned SearchRight for bounded metadata; never admit source data."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import html
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
PROVIDERS = {"pubmed", "europe-pmc", "datacite", "geo", "omicsdi"}
ADMISSION = {"metadata": "candidate", "acquisition": "not_admitted",
             "analysis": "not_admitted", "publication": "not_admitted"}
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
SAFE_ID = re.compile(r"[A-Za-z0-9_.-]{1,128}\Z")
MAX_EXPORT_BYTES = 64 * 1024 * 1024


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, ensure_ascii=True, allow_nan=False) + "\n")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_plan(path):
    raw = Path(path).read_bytes()
    require(len(raw) <= 1_048_576, "Plan exceeds one MiB")
    plan = json.loads(raw)
    require(plan.get("schema_version") == 1, "Unsupported plan version")
    require(SAFE_ID.fullmatch(plan.get("protocol_id", "")), "Invalid protocol identity")
    require(HEX40.fullmatch(plan.get("provider_revision", ""))
            and set(plan["provider_revision"]) != {"0"}, "Provider must be pinned")
    require(plan.get("provider_repository") == "https://github.com/edithatogo/searchright",
            "Unexpected provider repository")
    policy = plan.get("policy", {})
    expected = {"live_enabled", "max_records", "max_pages", "timeout_seconds",
                "total_timeout_seconds", "max_retries", "min_interval_ms",
                "retry_base_delay_ms", "retry_max_delay_ms", "max_response_bytes",
                "replay_enabled", "cache_write_enabled"}
    require(set(policy) == expected, "Policy fields must be explicit and known")
    for key, low, high in (("max_records", 1, 300), ("max_pages", 1, 6),
                          ("timeout_seconds", 1, 15), ("total_timeout_seconds", 1, 30),
                          ("max_retries", 0, 1), ("min_interval_ms", 1000, 30000),
                          ("max_response_bytes", 1, 2097152),
                          ("retry_base_delay_ms", 1, 5000), ("retry_max_delay_ms", 1, 5000)):
        require(type(policy[key]) is int and low <= policy[key] <= high,
                f"Policy outside bounded range: {key}")
    require(all(policy[key] is False for key in
                ("live_enabled", "replay_enabled", "cache_write_enabled")),
            "Stored plan must deny implicit live execution, replay and cache writes")
    require(type(plan.get("page_size")) is int and 1 <= plan["page_size"] <= 50,
            "Invalid page size")
    require(plan.get("admission") == ADMISSION, "Discovery cannot grant admission")
    requests = plan.get("requests", [])
    require(isinstance(requests, list) and 1 <= len(requests) <= 64, "Invalid request count")
    seen = set()
    for row in requests:
        rid, provider, kind = row.get("request_id", ""), row.get("provider_id"), row.get("kind")
        require(SAFE_ID.fullmatch(rid) and rid not in seen, "Invalid/repeated request ID")
        seen.add(rid)
        require(provider in PROVIDERS and kind in {"references", "datasets"}, "Unsupported route")
        require(kind != "datasets" or provider in {"datacite", "geo", "omicsdi"},
                "Unsupported dataset provider")
        query = row.get("native_query", "")
        require(isinstance(query, str) and 0 < len(query) <= 1024
                and not any(ord(c) < 32 or ord(c) == 127 for c in query), "Invalid native query")
    require(all(sum(r["kind"] == kind for r in requests) <= 32
                for kind in ("references", "datasets")), "Provider request cap exceeded")
    return plan, raw


def materialize(plan, protocol_sha256, source_revision, live, partition="all", request_ids=()):
    require(HEX40.fullmatch(source_revision) and set(source_revision) != {"0"},
            "Consumer revision must be an actual full Git identity")
    require(HEX64.fullmatch(protocol_sha256), "Protocol identity must be SHA-256")
    require(partition in {"all", "references", "datasets"}, "Unknown partition")
    selected = [r for r in plan["requests"] if partition in {"all", r["kind"]}]
    requested = set(request_ids)
    require(not requested - {r["request_id"] for r in selected}, "Unknown request selection")
    if requested:
        selected = [r for r in selected if r["request_id"] in requested]
    require(selected, "Empty request selection")
    policy = {**plan["policy"], "live_enabled": bool(live)}
    output = {}
    for kind in ("references", "datasets"):
        rows = [r for r in selected if r["kind"] == kind]
        if not rows:
            continue
        wire_kind = "reference" if kind == "references" else "dataset"
        manifest = {"schema_version": f"org.searchright.{wire_kind}-collection-manifest.v1",
                    "profile_id": plan["protocol_id"], "policy": policy, "requests": []}
        if kind == "references":
            manifest.update(source_revision=source_revision, protocol_sha256=protocol_sha256,
                            page_size=plan["page_size"])
        else:
            identity = sha(canonical({"protocol": protocol_sha256, "source": source_revision,
                                      "requests": rows, "live": bool(live)}))[:24]
            manifest["collection_id"] = "physiology-" + identity
        for row in rows:
            request = {k: row[k] for k in ("request_id", "provider_id", "native_query")}
            if kind == "references":
                request["counts_only"] = False
            else:
                request.update(source_label=row["provider_id"], page_size=plan["page_size"])
            manifest["requests"].append(request)
        output[kind] = manifest
    return output


def exact_identifier(value):
    if not isinstance(value, str):
        return None
    if re.fullmatch(r"pmid:[1-9][0-9]{0,11}|pmcid:PMC[1-9][0-9]{0,11}|geo:GSE[1-9][0-9]{0,11}", value):
        return value
    if re.fullmatch(r"doi:10\.[0-9]{4,9}/[^\s\x00-\x1f\x7f]{1,128}", value):
        return value.lower()
    return None


def validate_export(kind, document, manifest, manifest_digest, producer_revision):
    """Check consumer bindings; upstream owns its full source-output schema."""
    require(document.get("producer_revision") == producer_revision, "Wrong producer revision")
    require(document.get("scientific_admission") is False, "Unexpected admission claim")
    requests = {r["request_id"]: r for r in manifest["requests"]}
    outcomes, observations, seen = [], [], set()
    if kind == "references":
        require(document.get("schema_version") == "org.searchright.reference-collection.v1"
                and document.get("mode") == "live", "Wrong reference export mode/version")
        require(document.get("manifest_sha256") == manifest_digest
                and document.get("protocol_sha256") == manifest["protocol_sha256"]
                and document.get("source_revision") == manifest["source_revision"],
                "Reference export does not bind frozen input")
        for row in document.get("outcomes", []):
            rid = row.get("id")
            require(rid in requests and rid not in seen, "Unknown/repeated reference outcome")
            seen.add(rid)
            request, result = requests[rid], row.get("result", {})
            query_hash = sha(request["native_query"].encode())
            # result.query_hash is a different producer digest; do not equate it.
            require(row.get("query_sha256") == query_hash, "Reference query digest mismatch")
            status = result.get("status")
            require(status in {"complete", "partial", "failed"}, "Unknown query outcome")
            outcome = {"request_id": rid, "provider_id": request["provider_id"],
                       "status": status, "query_sha256": query_hash}
            if status == "failed":
                require(isinstance(result.get("error"), str), "Missing provider error")
                outcome["error_code"] = result["error"]
            else:
                require(result.get("provider_id") == request["provider_id"]
                        and result.get("mode") == "live"
                        and result.get("strategy_id") == rid
                        and result.get("review_id") == manifest["profile_id"]
                        and result.get("run_id") == manifest["source_revision"]
                        and isinstance(result.get("receipt_id"), str), "Reference receipt mismatch")
                references = result.get("references")
                require(isinstance(references, list) and result.get("records") == len(references)
                        and len(references) <= manifest["policy"]["max_records"],
                        "Reference observation count mismatch")
                require(type(result.get("pages")) is int
                        and 0 <= result["pages"] <= manifest["policy"]["max_pages"],
                        "Reference page count outside bound")
                outcome.update(records=result["records"], pages=result["pages"],
                               warnings=result.get("warnings"), receipt_id=result["receipt_id"])
                for index, value in enumerate(references):
                    require(value is None or exact_identifier(value) is not None,
                            "Unexpected reference identifier")
                    observations.append({"identifier": exact_identifier(value), "kind":
                        "dataset" if request["provider_id"] in {"datacite", "geo", "omicsdi"}
                        else "publication", "request_id": rid, "provider_id": request["provider_id"],
                        "receipt_id": result["receipt_id"], "query_sha256": query_hash,
                        "observation_index": index, "status": status})
            outcomes.append(outcome)
    else:
        require(document.get("schema_version") == "org.searchright.dataset-collection.v1"
                and document.get("collection_id") == manifest["collection_id"]
                and document.get("profile_id") == manifest["profile_id"], "Wrong dataset identity")
        receipts = {}
        for row in document.get("sources", []):
            rid = row.get("request_id")
            require(rid in requests and rid not in seen, "Unknown/repeated dataset outcome")
            seen.add(rid)
            request, status = requests[rid], row.get("status")
            require(status in {"complete", "partial", "failed"}, "Unknown query outcome")
            bound_request = row.get("request", {})
            require(row.get("provider_id") == request["provider_id"]
                    and row.get("source_label") == request["source_label"]
                    and row.get("native_query") == request["native_query"]
                    and bound_request.get("policy") == manifest["policy"]
                    and bound_request.get("page_size") == request["page_size"]
                    and bound_request.get("cursor") is None
                    and bound_request.get("run_id") == manifest["collection_id"]
                    and bound_request.get("review_id") == manifest["profile_id"]
                    and bound_request.get("strategy", {}).get("query") == request["native_query"]
                    and bound_request.get("strategy", {}).get("strategy_id") == rid,
                    "Dataset request does not match frozen manifest")
            outcome = {"request_id": rid, "provider_id": request["provider_id"], "status": status,
                       "query_sha256": sha(request["native_query"].encode())}
            if status == "failed":
                require(row.get("receipt") is None and isinstance(row.get("error_code"), str),
                        "Failed source must retain only failure evidence")
                outcome["error_code"] = row["error_code"]
            else:
                receipt = row.get("receipt") or {}
                require(receipt.get("provider_id") == request["provider_id"]
                        and receipt.get("source_label") == request["source_label"]
                        and receipt.get("strategy_id") == rid
                        and receipt.get("run_id") == manifest["collection_id"]
                        and receipt.get("review_id") == manifest["profile_id"]
                        and receipt.get("policy") == manifest["policy"]
                        and receipt.get("execution_mode") == "live", "Dataset receipt mismatch")
                receipt_id = receipt.get("receipt_id")
                require(isinstance(receipt_id, str) and receipt_id not in receipts,
                        "Missing/repeated dataset receipt")
                count, pages = receipt.get("records_retrieved"), receipt.get("pages_retrieved")
                require(type(count) is int and 0 <= count <= manifest["policy"]["max_records"]
                        and type(pages) is int and 0 <= pages <= manifest["policy"]["max_pages"],
                        "Dataset count outside bound")
                outcome.update(records=count, pages=pages, receipt_id=receipt_id,
                               warnings=len(receipt.get("warnings", [])))
                receipts[receipt_id] = (outcome, count)
            outcomes.append(outcome)
        observed, record_keys = Counter(), set()
        for index, record in enumerate(document.get("records", [])):
            receipt_id = record.get("source_receipt_id")
            require(receipt_id in receipts, "Dataset observation has no successful receipt")
            key = (receipt_id, record.get("record_id"))
            require(isinstance(key[1], str) and key not in record_keys, "Repeated/missing source record")
            record_keys.add(key)
            observed[receipt_id] += 1
            outcome, _ = receipts[receipt_id]
            identifier, metadata = None, record.get("provider_metadata", {})
            if record.get("kind") == "dataset":
                if outcome["provider_id"] == "datacite":
                    doi = record.get("identifiers", {}).get("doi")
                    if doi and record.get("native_id") == doi:
                        identifier = exact_identifier("doi:" + doi)
                elif metadata.get("source") == "geo" and metadata.get("accession") == record.get("native_id"):
                    identifier = exact_identifier("geo:" + record.get("native_id", ""))
            observations.append({"identifier": identifier, "kind": record.get("kind", "unresolved"),
                "request_id": outcome["request_id"], "provider_id": outcome["provider_id"],
                "receipt_id": receipt_id, "query_sha256": outcome["query_sha256"],
                "source_record_id": record["record_id"], "observation_index": index,
                "status": outcome["status"], "title": record.get("title")})
        require(all(observed[rid] == count for rid, (_, count) in receipts.items()),
                "Dataset observations differ from receipt counts")
    require(seen == set(requests), "Missing requested source outcome")
    return outcomes, observations


def group_candidates(observations):
    grouped = {}
    for item in observations:
        key = (item["kind"] + "|" + item["identifier"] if item["identifier"] else
               "unresolved|" + item["export_sha256"] + "|" + item["request_id"]
               + "|" + str(item["observation_index"]))
        candidate = grouped.setdefault(key, {"candidate_id": "lead-" + sha(key.encode())[:24],
            "identifier": item["identifier"], "kind": item["kind"],
            "admission": dict(ADMISSION), "observations": []})
        candidate["observations"].append(item)
    return [grouped[key] for key in sorted(grouped)]


def render_report(attempt, candidates):
    esc = lambda value: html.escape(str(value))
    rows = "".join("<tr>" + "".join(f"<td>{esc(row.get(k, 'unknown'))}</td>" for k in
        ("request_id", "provider_id", "status", "records", "pages", "error_code")) + "</tr>"
        for row in attempt["query_outcomes"])
    leads = "".join(f"<tr><td>{esc(c['identifier'] or 'Unresolved observation')}</td>"
        f"<td>{esc(c['kind'])}</td><td>{len(c['observations'])}</td></tr>" for c in candidates)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Physiology public-source discovery review</title>
<style>body{{font:16px system-ui;max-width:1100px;margin:2rem auto;padding:1rem;line-height:1.5}}
table{{border-collapse:collapse;width:100%;overflow-wrap:anywhere}}th,td{{border:1px solid #bbb;padding:.5rem;text-align:left}}
code{{overflow-wrap:anywhere}}caption{{text-align:left;font-weight:bold;padding:1rem 0}}</style>
<main><h1>Public-source discovery review</h1><p>Status: <strong>{esc(attempt['execution_status'])}</strong>.</p>
<p>This is bounded metadata discovery. Every lead requires primary source, exact-object,
rights and scientific eligibility review. Query completion is not census completeness.</p>
<p>Run: <code>{esc(attempt['run_id'])}</code><br>Attempt: <code>{esc(attempt['attempt_id'])}</code></p>
<p>Observed reference/record slots: {attempt['observation_count']}; distinct identified leads:
{sum(c['identifier'] is not None for c in candidates)}; unresolved slots:
{sum(len(c['observations']) for c in candidates if c['identifier'] is None)}.
These are not counts of independent datasets, studies or participants.</p>
<p><a href="attempt.json">Original attempt receipt</a> · <a href="candidates.json">Candidate projection</a> ·
<a href="definition.json">Frozen definition</a> · <a href="artifacts.json">Artifact digests</a></p>
<table><caption>Observed query outcomes</caption><thead><tr><th>Request</th><th>Provider</th><th>Status</th>
<th>Retrieved observations</th><th>Pages</th><th>Failure code</th></tr></thead><tbody>{rows}</tbody></table>
<table><caption>Metadata-only leads</caption><thead><tr><th>Exact identifier</th><th>Source kind</th>
<th>Observations retained</th></tr></thead><tbody>{leads}</tbody></table>
<h2>Open gates</h2><p>Source-object admission, data acquisition, analytical eligibility,
publication eligibility, independent methodological review and durable preservation remain open.
Workflow artifacts are transient until an eligible archive and exact readback are verified.</p></main></html>"""


def git(checkout, *args):
    return subprocess.run(["git", "-C", str(checkout), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def live_guard(source_revision, dirty, environment):
    require(environment.get("GITHUB_ACTIONS") == "true"
            and environment.get("GITHUB_REPOSITORY") == "edithatogo/physiology-medallion",
            "Live discovery is restricted to the canonical repository's Actions")
    require(environment.get("GITHUB_SHA") == source_revision and not dirty,
            "Live discovery needs a clean exact Actions checkout")
    require(all(re.fullmatch(r"[1-9][0-9]*", environment.get(k, "")) for k in
                ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")), "Original Actions identity is required")


def execute(args):
    plan, raw_plan = load_plan(args.plan)
    source_revision = git(ROOT, "rev-parse", "HEAD")
    dirty = bool(git(ROOT, "status", "--porcelain", "--untracked-files=no"))
    if args.live:
        live_guard(source_revision, dirty, os.environ)
        for path in (Path(__file__).resolve(), args.plan.resolve()):
            git(ROOT, "ls-files", "--error-unmatch", str(path.relative_to(ROOT)))
    provider = args.provider_checkout.resolve()
    require(git(provider, "rev-parse", "HEAD") == plan["provider_revision"], "Provider pin mismatch")
    require(not git(provider, "status", "--porcelain", "--untracked-files=no"), "Provider checkout is dirty")
    executable = args.searchright_bin.resolve()
    require(executable.is_relative_to(provider) and executable.is_file(),
            "Provider binary must exist inside the pinned checkout")
    manifests = materialize(plan, sha(raw_plan), source_revision, args.live,
                            args.partition, args.request_id)
    manifest_digests = {kind: sha((json.dumps(value, indent=2, ensure_ascii=True,
                        allow_nan=False) + "\n").encode()) for kind, value in manifests.items()}
    definition = {"schema_version": 1, "experiment_id": plan["protocol_id"],
        "source_revision": source_revision, "consumer_dirty": dirty,
        "wrapper_sha256": file_sha(__file__), "protocol_sha256": sha(raw_plan),
        "producer_revision": plan["provider_revision"], "producer_binary_sha256": file_sha(executable),
        "provider_cargo_lock_sha256": file_sha(provider / "Cargo.lock"),
        "mode": "live" if args.live else "preview", "manifests": manifests,
        "manifest_sha256": manifest_digests,
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
        "scope": "Metadata discovery only; no source acquisition or scientific admission"}
    run_id = sha(canonical(definition))
    attempt_id = (f"gh-{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
                  if args.live else "preview-" + uuid.uuid4().hex)
    directory = args.output.resolve() / run_id / attempt_id
    directory.mkdir(parents=True, exist_ok=False)
    write_json(directory / "definition.json", definition)
    (directory / "plan.json").write_bytes(raw_plan)
    start = {"schema_version": 1, "run_id": run_id, "attempt_id": attempt_id,
        "observed_at": now(), "source_revision": source_revision,
        "mode": definition["mode"], "record_mode": "prospective",
        "workflow_url": (f"https://github.com/edithatogo/physiology-medallion/actions/runs/{os.environ['GITHUB_RUN_ID']}"
                         if args.live else None),
        "github_job": os.environ.get("GITHUB_JOB"), "runner_os": os.environ.get("RUNNER_OS"),
        "runner_image": os.environ.get("ImageVersion")}
    write_json(directory / "attempt-start.json", start)
    processes, outcomes, observations = [], [], []
    for kind, manifest in manifests.items():
        manifest_path = directory / f"{kind}.manifest.json"
        write_json(manifest_path, manifest)
        digest = file_sha(manifest_path)
        require(digest == manifest_digests[kind], "Native manifest serialization changed")
        route = "references" if kind == "references" else "collect"
        for mode in (["preview", "live"] if args.live else ["preview"]):
            argv = [str(executable), "source", route, str(manifest_path),
                    "--producer-revision", plan["provider_revision"]]
            if mode == "live":
                argv.append("--live")
            stdout, stderr = directory / f"{kind}.{mode}.json", directory / f"{kind}.{mode}.stderr"
            process = {"kind": kind, "mode": mode, "argv": argv, "started_at": now()}
            try:
                with stdout.open("xb") as out, stderr.open("xb") as err:
                    result = subprocess.run(argv, stdout=out, stderr=err, timeout=
                        len(manifest["requests"]) * (manifest["policy"]["total_timeout_seconds"] + 5) + 30)
                process["returncode"] = result.returncode
                require(result.returncode == 0, "provider_process_failed")
                require(stdout.stat().st_size <= MAX_EXPORT_BYTES, "provider_export_too_large")
                document = json.loads(stdout.read_bytes())
                require(document.get("producer_revision") == plan["provider_revision"]
                        and document.get("scientific_admission") is False, "producer_identity_mismatch")
                if mode == "preview":
                    require(document.get("mode", document.get("execution")) == "preview", "preview_mode_mismatch")
                    if kind == "references":
                        require(document.get("manifest_sha256") == digest
                                and document.get("requests") == len(manifest["requests"]), "preview_binding_mismatch")
                    else:
                        require(document.get("manifest") == manifest, "preview_binding_mismatch")
                else:
                    current, items = validate_export(kind, document, manifest, digest, plan["provider_revision"])
                    outcomes.extend(current)
                    export_digest = file_sha(stdout)
                    for item in items:
                        item.update(export_path=stdout.name, export_sha256=export_digest)
                    observations.extend(items)
                process["status"] = "executed"
            except (ValueError, OSError, subprocess.TimeoutExpired, TypeError, KeyError, AttributeError) as exc:
                process.update(status="failed", error_type=type(exc).__name__, error=str(exc))
            process.update(finished_at=now(), stdout_path=stdout.name, stderr_path=stderr.name)
            for name, path in (("stdout_sha256", stdout), ("stderr_sha256", stderr)):
                if path.exists():
                    process[name] = file_sha(path)
            processes.append(process)
            if process["status"] == "failed":
                for request in manifest["requests"]:
                    outcomes.append({"request_id": request["request_id"], "provider_id": request["provider_id"],
                        "status": "failed", "error_code": "consumer_process_or_export_contract_failed"})
                break
    candidates = group_candidates(observations)
    statuses = Counter(row["status"] for row in outcomes)
    execution_status = ("failed" if statuses["failed"] else "partial" if statuses["partial"]
                        else "complete" if args.live else "preview")
    attempt = {**start, "finished_at": now(), "execution_status": execution_status,
        "processes": processes, "query_outcomes": outcomes, "query_status_counts": dict(statuses),
        "observation_count": len(observations), "candidate_count": len(candidates),
        "scientific_status": "not_assessed", "publication_status": "not_published",
        "preservation_status": "held", "preservation_reason": "No durable archive/readback performed by discovery wrapper",
        "limitations": plan["limits"]}
    write_json(directory / "candidates.json", {"schema_version": 1, "run_id": run_id,
        "attempt_id": attempt_id, "scientific_admission": False, "candidates": candidates})
    write_json(directory / "attempt.json", attempt)
    (directory / "report.html").write_text(render_report(attempt, candidates), encoding="utf-8")
    write_json(directory / "artifacts.json", {"schema_version": 1, "run_id": run_id,
        "attempt_id": attempt_id, "self_hash_excluded": True, "artifacts": [
            {"path": p.name, "bytes": p.stat().st_size, "sha256": file_sha(p)}
            for p in sorted(directory.iterdir()) if p.is_file()]})
    print(json.dumps({"execution_status": execution_status, "attempt_directory": str(directory),
                      "run_id": run_id, "attempt_id": attempt_id,
                      "queries": dict(statuses), "candidate_count": len(candidates)}))
    return 1 if execution_status == "failed" else 2 if execution_status == "partial" else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=ROOT / "discovery/plan.json")
    parser.add_argument("--provider-checkout", type=Path, required=True)
    parser.add_argument("--searchright-bin", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--partition", choices=("all", "references", "datasets"), default="all")
    parser.add_argument("--request-id", action="append", default=[])
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    try:
        return execute(args)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(json.dumps({"status": "refused_before_execution", "error_type": type(exc).__name__,
                          "error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
