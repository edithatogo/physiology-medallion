"""Bounded metadata-only discovery. --self-test never performs network calls.

Real API execution belongs in Actions. Outputs are candidate evidence, with no
automatic rights, acquisition, analytical or publication admission.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_HOSTS = {"api.crossref.org", "api.datacite.org", "physionet.org", "dataverse.csuc.cat"}
DOI = re.compile(r"10\.\d{4,9}/\S+\Z", re.IGNORECASE)


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def dump(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def identifier(value):
    """Exact normalization; retain URL queries and DOI punctuation."""
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    if value.lower().startswith("doi:"):
        value = value[4:].strip()
    parts = urlsplit(value)
    if parts.hostname in {"doi.org", "dx.doi.org"}:
        value = unquote(parts.path.lstrip("/"))
    if DOI.fullmatch(value):
        return "doi:" + value.lower()
    if parts.scheme in {"http", "https"} and parts.hostname:
        return "url:" + urlunsplit((parts.scheme.lower(), parts.netloc.lower(),
                                    parts.path.rstrip("/"), parts.query, ""))
    return "id:" + value


def catalogue_keys(catalogue):
    known = {}
    for source in catalogue["sources"]:
        for value in [source.get("canonical_url"), source.get("id"), source.get("dataset_id"),
                      *source.get("identifiers", [])]:
            key = identifier(value)
            if key:
                known.setdefault(key, set()).add(source["id"])
    return known


def validate_config(config):
    if config.get("schema_version") != "0.1.0" or not config.get("plan_id"):
        raise ValueError("Unsupported discovery plan")
    limits = config["limits"]
    bounds = {"max_requests": (1, 24), "max_response_bytes": (1, 2000000),
              "max_total_bytes": (1, 20000000), "timeout_seconds": (1, 30),
              "max_elapsed_seconds": (1, 600), "minimum_interval_seconds": (1, 5)}
    for key, (low, high) in bounds.items():
        if type(limits.get(key)) is not int or not low <= limits[key] <= high:
            raise ValueError(f"Invalid bounded setting: {key}")
    queries = config["queries"]
    if not 1 <= len(queries) <= 8 or len({q["id"] for q in queries}) != len(queries):
        raise ValueError("Query IDs must be unique within the bounded plan")
    for query in queries:
        if (query["provider"] not in {"crossref", "datacite"}
                or not isinstance(query["query"], str) or not 1 <= len(query["query"]) <= 500
                or type(query["pages"]) is not int or not 1 <= query["pages"] <= 3
                or type(query["results_per_page"]) is not int
                or not 1 <= query["results_per_page"] <= 25):
            raise ValueError("Query exceeds provider or pagination bounds")
    if config.get("rechecks") != ["physionet:bidmc:1.0.0", "cora:vitalsense120:1.3"]:
        raise ValueError("Pinned metadata rechecks must be explicit")
    if 2 + sum(q["pages"] for q in queries) > limits["max_requests"]:
        raise ValueError("Request budget cannot cover the plan")


def query_url(query, page):
    size = query["results_per_page"]
    if query["provider"] == "crossref":
        params = {"query": query["query"], "rows": size, "offset": (page - 1) * size,
                  "sort": "published", "order": "desc", "select": "DOI,title,URL,type,published"}
        return "https://api.crossref.org/works?" + urlencode(params)
    params = {"query": query["query"], "page[size]": size, "page[number]": page,
              "resource-type-id": "dataset", "sort": "-updated",
              "fields[dois]": "doi,titles,url,types,publicationYear,rightsList"}
    return "https://api.datacite.org/dois?" + urlencode(params)


def candidates_from_response(provider, raw, limit):
    data = json.loads(raw)
    records = data["message"]["items"] if provider == "crossref" else data["data"]
    if not isinstance(records, list) or len(records) > limit:
        raise ValueError("Provider exceeded result bound or changed response shape")
    candidates = []
    for index, record in enumerate(records):
        item = record if provider == "crossref" else record["attributes"]
        doi = item.get("DOI") if provider == "crossref" else item.get("doi", record.get("id"))
        url = item.get("URL") if provider == "crossref" else item.get("url")
        key = identifier(doi) or identifier(url)
        if key is None:
            candidates.append({"status": "unkeyed_metadata_record", "result_index": index})
            continue
        title = ((item.get("title") or [""])[0] if provider == "crossref"
                 else (item.get("titles") or [{}])[0].get("title", ""))
        candidates.append({
            "canonical_key": key, "doi": doi, "canonical_url": url, "title": title,
            "provider": provider, "result_index": index,
            "resource_type": item.get("type") if provider == "crossref" else item.get("types"),
            "status": "candidate_only", "acquisition": "not_admitted",
            "analysis": "not_admitted", "publication": "not_admitted",
            "rights": "unverified; metadata availability is not source-data permission",
        })
    return candidates


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class MetadataFetcher:
    def __init__(self, output, limits, opener=None):
        self.output, self.limits = Path(output), limits
        self.live = opener is None
        self.opener = opener or build_opener(NoRedirect()).open
        self.started, self.last_request = time.monotonic(), None
        self.requests, self.bytes = [], 0

    def fetch(self, url, context):
        if self.live and os.environ.get("GITHUB_ACTIONS") != "true":
            raise ValueError("Real metadata requests must run in GitHub Actions")
        parts = urlsplit(url)
        paths = {"api.crossref.org": {"/works"}, "api.datacite.org": {"/dois"},
                 "physionet.org": {"/files/bidmc/1.0.0/SHA256SUMS.txt"},
                 "dataverse.csuc.cat": {"/api/datasets/:persistentId/"}}
        if (parts.scheme != "https" or parts.netloc not in ALLOWED_HOSTS
                or parts.path not in paths.get(parts.netloc, set()) or parts.fragment):
            raise ValueError("URL is outside the primary metadata endpoint allowlist")
        limits = self.limits
        if len(self.requests) >= limits["max_requests"]:
            raise ValueError("Request budget exhausted")
        if self.last_request is not None:
            time.sleep(max(0, limits["minimum_interval_seconds"] - (time.monotonic() - self.last_request)))
        elapsed = time.monotonic() - self.started
        if elapsed >= limits["max_elapsed_seconds"]:
            raise ValueError("Discovery time budget exhausted")
        request_id = f"request-{len(self.requests) + 1:03d}"
        receipt = {"request_id": request_id, "url": url, "requested_utc": now(), **context}
        chunks, complete = [], False
        self.last_request = time.monotonic()
        try:
            request = Request(url, headers={"User-Agent": "physiology-medallion-metadata/1",
                                           "Accept-Encoding": "identity"})
            try:
                response = self.opener(request, timeout=min(limits["timeout_seconds"], limits["max_elapsed_seconds"] - elapsed))
            except HTTPError as error:
                response = error
            with response:
                receipt.update(http_status=response.status, final_url=response.geturl(),
                               content_type=response.headers.get("Content-Type"),
                               etag=response.headers.get("ETag"))
                if response.geturl() != url:
                    raise ValueError("Metadata redirects are not admitted")
                budget = min(limits["max_response_bytes"], limits["max_total_bytes"] - self.bytes)
                if budget <= 0:
                    raise ValueError("Total response-byte budget exhausted")
                size = 0
                while True:
                    chunk = response.read(min(65536, budget - size + 1))
                    if not chunk:
                        break
                    self.bytes += len(chunk)
                    chunks.append(chunk[:max(0, budget - size)])
                    size += len(chunk)
                    if size > budget or time.monotonic() - self.started > limits["max_elapsed_seconds"]:
                        raise ValueError("Metadata response exceeded byte or time budget")
                complete = True
                receipt["status"] = "received" if response.status == 200 else "http_error"
        except Exception as error:
            receipt.update(status="failed", error_type=type(error).__name__, error=str(error))
        raw = b"".join(chunks)
        response_path = f"responses/{request_id}.bin"
        (self.output / response_path).write_bytes(raw)
        receipt.update(response_path=response_path, response_bytes=len(raw),
                       response_sha256=digest(raw), response_complete=complete, finished_utc=now())
        self.requests.append(receipt)
        with (self.output / "requests.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(receipt, sort_keys=True) + "\n")
        return (raw if receipt["status"] == "received" else None), receipt


def pinned_checks():
    bidmc = json.loads((ROOT / "experiments/bidmc-rates-v1/inputs.json").read_text())
    cora = json.loads((ROOT / "catalogue/cora120-objects-1.3.json").read_text())
    if (bidmc["dataset_id"] != "physionet:bidmc" or bidmc["source_version"] != "1.0.0"
            or cora["dataset_id"] != "cora:vitalsense120" or cora["source_version"] != "1.3"):
        raise ValueError("The pinned source edition identities changed")
    return [
        {"id": "physionet:bidmc:1.0.0", "url": bidmc["upstream_manifest"]["url"],
         "expected_sha256": bidmc["upstream_manifest"]["sha256"], "kind": "checksum_manifest"},
        {"id": "cora:vitalsense120:1.3", "url": cora["source_metadata_url"],
         "expected_sha256": cora["source_metadata_sha256"], "kind": "dataset_metadata",
         "expected_edition": "1.3"},
    ]


def reconcile(check, raw, receipt):
    result = {**check, "request_id": receipt["request_id"], "admission_modified": False}
    if raw is None:
        return {**result, "status": "unavailable", "current_edition": None}
    matches = digest(raw) == check["expected_sha256"]
    result.update(observed_sha256=digest(raw), exact_snapshot_match=matches,
                  status="unchanged_snapshot" if matches else "changed_metadata_review_required")
    if check["kind"] == "dataset_metadata":
        try:
            version = json.loads(raw)["data"]["latestVersion"]
            edition = f'{version["versionNumber"]}.{version["versionMinorNumber"]}'
            result.update(current_edition=edition, edition_match=edition == check["expected_edition"],
                          observed_license=version.get("license"), observed_file_count=len(version["files"]))
        except (ValueError, TypeError, KeyError) as error:
            result.update(status="unparsed_metadata_review_required", parse_error=str(error))
    return result


def merge_candidate(candidate, evidence, known, fresh, matched, unkeyed):
    key = candidate.get("canonical_key")
    if key is None:
        unkeyed.append({**candidate, "evidence": evidence})
        return
    source_matches = set()
    for value in (candidate.get("doi"), candidate.get("canonical_url")):
        source_matches.update(known.get(identifier(value), set()))
    if source_matches and key in fresh:
        matched[key] = fresh.pop(key)
    destination = matched if source_matches or key in matched else fresh
    if key not in destination:
        destination[key] = {**candidate, "evidence": []}
    if source_matches:
        existing = set(destination[key].get("matching_source_ids", []))
        destination[key].update(status="exact_identifier_already_catalogued",
                                matching_source_ids=sorted(existing | source_matches))
    destination[key]["evidence"].append(evidence)


def run(config_path, catalogue_path, output):
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise ValueError("Real metadata discovery must run in GitHub Actions")
    config_bytes, catalogue_bytes = config_path.read_bytes(), catalogue_path.read_bytes()
    config, catalogue = json.loads(config_bytes), json.loads(catalogue_bytes)
    validate_config(config)
    checks = pinned_checks()
    output.mkdir(parents=True, exist_ok=False)
    (output / "responses").mkdir()
    (output / "queries.json").write_bytes(config_bytes)
    plan = {"plan_id": config["plan_id"], "started_utc": now(),
            "query_config_sha256": digest(config_bytes), "catalogue_sha256": digest(catalogue_bytes),
            "adapter_sha256": digest(Path(__file__).read_bytes()), "pinned_checks": checks,
            "source_commit": os.environ.get("GITHUB_SHA"), "github_run_id": os.environ.get("GITHUB_RUN_ID"),
            "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
            "searchright_executed": False, "searchright_compatibility": config["searchright_compatibility"]}
    dump(output / "plan.json", plan)
    fetcher = MetadataFetcher(output, config["limits"])
    fresh, matched, unkeyed, query_results, reconciliations = {}, {}, [], [], []
    known = catalogue_keys(catalogue)
    failure = None
    try:
        for check in checks:
            raw, receipt = fetcher.fetch(check["url"], {"purpose": "pinned_metadata_recheck", "source_id": check["id"]})
            reconciliations.append(reconcile(check, raw, receipt))
        for query in config["queries"]:
            for page in range(1, query["pages"] + 1):
                raw, receipt = fetcher.fetch(query_url(query, page), {
                    "purpose": "candidate_metadata_query", "query_id": query["id"],
                    "provider": query["provider"], "query": query["query"], "page": page,
                    "results_per_page": query["results_per_page"],
                })
                result = {"query_id": query["id"], "page": page, "request_id": receipt["request_id"],
                          "status": "unavailable"}
                query_results.append(result)
                if raw is None:
                    break
                try:
                    found = candidates_from_response(query["provider"], raw, query["results_per_page"])
                    for candidate in found:
                        evidence = {"request_id": receipt["request_id"], "query_id": query["id"],
                                    "provider": query["provider"], "result_index": candidate["result_index"],
                                    "response_sha256": receipt["response_sha256"]}
                        merge_candidate(candidate, evidence, known, fresh, matched, unkeyed)
                    result.update(status="parsed", records_received=len(found),
                                  continuation="short_page" if len(found) < query["results_per_page"]
                                  else "bounded_next_page_or_unsearched_remainder")
                except (ValueError, KeyError, TypeError, IndexError) as error:
                    result.update(status="parse_failed", error_type=type(error).__name__, error=str(error))
                    break
                if len(found) < query["results_per_page"]:
                    break
    except Exception as error:
        failure = {"type": type(error).__name__, "message": str(error)}
    partial = failure is not None or any(x["status"] != "received" for x in fetcher.requests)
    partial |= any(x["status"] != "parsed" for x in query_results)
    dump(output / "candidates.json", {"status": "candidate_only", "sources": list(fresh.values()),
                                     "exact_known_matches": list(matched.values()), "unkeyed_records": unkeyed})
    dump(output / "reconciliation.json", {"admission_modified": False, "sources": reconciliations})
    dump(output / "query-results.json", {"results": query_results})
    summary = {"plan_id": config["plan_id"], "finished_utc": now(),
               "status": "partial" if partial else "executed_metadata_only",
               "request_count": len(fetcher.requests), "received_bytes": fetcher.bytes,
               "candidate_count": len(fresh), "exact_known_identifier_count": len(matched),
               "metadata_changes_requiring_review": sum(x["status"] != "unchanged_snapshot" for x in reconciliations),
               "systematic_census_complete": False, "searchright_executed": False,
               "source_recordings_acquired": 0, "catalogue_modified": False,
               "acquisition_admission_modified": False, "analytical_promotion": False,
               "publication_admission_modified": False, "durable_preservation_status": "not_received",
               "artifact_retention": "90 days; ephemeral", "failure": failure,
               "limitations": ["Only bounded Crossref and DataCite metadata pages searched",
                               "Source objects, cohort, pairing and rights need separate primary verification",
                               "SearchRight executor and receiving-schema compatibility not qualified"]}
    dump(output / "attempt.json", summary)
    print(json.dumps(summary, sort_keys=True))
    return 2 if partial else 0


def self_test():
    """Small synthetic contracts; no HTTP calls or source-data inspection."""
    config = json.loads((ROOT / "catalogue/discovery-queries.json").read_text())
    validate_config(config)
    assert identifier("https://doi.org/10.1234/EXAMPLE") == identifier("doi:10.1234/example")
    assert identifier("https://example.org/data?id=1") != identifier("https://example.org/data?id=2")
    crossref = json.dumps({"message": {"items": [{"DOI": "10.1234/SYNTHETIC", "title": ["Synthetic fixture"],
                                                 "URL": "https://example.org/synthetic"}]}}).encode()
    datacite = json.dumps({"data": [{"id": "10.1234/synthetic", "attributes": {
        "doi": "10.1234/synthetic", "titles": [{"title": "Synthetic fixture"}]}}]}).encode()
    fresh, matched, unkeyed = {}, {}, []
    for provider, raw in [("crossref", crossref), ("datacite", datacite)]:
        candidate = candidates_from_response(provider, raw, 10)[0]
        merge_candidate(candidate, {"synthetic": True}, {}, fresh, matched, unkeyed)
    assert len(fresh) == 1 and len(next(iter(fresh.values()))["evidence"]) == 2
    known = catalogue_keys({"sources": [{"id": "synthetic-source", "identifiers": ["10.1234/SYNTHETIC"]}]})
    merge_candidate(candidate, {"synthetic": True}, known, fresh, matched, unkeyed)
    assert not fresh and len(matched) == 1
    assert next(iter(matched.values()))["acquisition"] == "not_admitted"

    class Response(io.BytesIO):
        status = 200
        headers = {}

        def geturl(self):
            return "https://api.crossref.org/works"

    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory)
        (output / "responses").mkdir()
        limits = {**config["limits"], "max_requests": 1, "max_response_bytes": 8}
        fetcher = MetadataFetcher(output, limits, opener=lambda *_args, **_kw: Response(b"123456789"))
        raw, receipt = fetcher.fetch("https://api.crossref.org/works", {"purpose": "synthetic_test"})
        assert raw is None and receipt["status"] == "failed" and not receipt["response_complete"]
        assert (output / receipt["response_path"]).read_bytes() == b"12345678"
        assert receipt["response_sha256"] == digest(b"12345678")
        try:
            fetcher.fetch("https://api.crossref.org/works", {})
        except ValueError:
            pass
        else:
            raise AssertionError("Request budget was not enforced")
    check = {"id": "synthetic", "expected_sha256": digest(b"synthetic"), "kind": "checksum_manifest"}
    assert reconcile(check, b"synthetic", {"request_id": "synthetic"})["status"] == "unchanged_snapshot"
    assert reconcile(check, b"changed", {"request_id": "synthetic"})["admission_modified"] is False
    result = {"status": "passed", "scope": "synthetic metadata contracts only", "network_requests": 0,
              "adapter_sha256": digest(Path(__file__).read_bytes()),
              "query_config_sha256": digest((ROOT / "catalogue/discovery-queries.json").read_bytes()),
              "contracts": ["bounded config", "exact DOI deduplication", "query-preserving URL identity",
                            "candidate-only admission", "bounded response prefix and receipt",
                            "request budget", "pinned metadata reconciliation without promotion"]}
    print(json.dumps(result, indent=2))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--execute", action="store_true")
    parser.add_argument("--config", type=Path, default=ROOT / "catalogue/discovery-queries.json")
    parser.add_argument("--catalogue", type=Path, default=ROOT / "catalogue/sources.json")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/discovery")
    args = parser.parse_args(argv)
    return self_test() if args.self_test else run(args.config, args.catalogue, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
