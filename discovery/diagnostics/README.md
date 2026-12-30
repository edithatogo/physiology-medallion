# DataCite diagnostic, 30 December 2026

`datacite-20261230.json` is a separate diagnostic protocol for an authorised
GitHub Actions attempt through the existing consumer and pinned SearchRight
provider. It is not a census replacement or a demonstrated repair. Creating and
checking this definition does not execute its queries.

## Frozen requests and resources

The requests execute in the following order within one existing `source collect`
manifest. The provider creates a fresh total timeout for each query. No new
process isolation, HTTP implementation or validation exception is introduced.

| Request | Native query | Purpose |
|---|---|---|
| `datacite.control-mobivital` | `prefix:"10.5281" AND suffix:"zenodo.15022885"` | Exact DOI positive control backed by preserved DataCite metadata |
| `datacite.radar` | Byte-identical to the original plan's radar query | Observe the earlier parser-rejected search with reduced retrieval bounds |
| `datacite.optical` | Byte-identical to the original plan's optical query | Observe one earlier timed-out search with reduced retrieval bounds |

MobiVital is used because an original DataCite response is already preserved at
`discovery/primary-evidence/mobivital-datacite-metadata.json`. It identifies the
exact DOI as a findable Dataset. This is a stronger source basis for a positive
control than relying solely on a DOI displayed by a different repository.
Control success requires the exact expected DOI in a successful original export
bound to the control request. Empty success, a related DOI, another query's hit
or process exit code zero does not satisfy that criterion. The unchanged
consumer does not automatically evaluate or promote this diagnostic conclusion;
the original exports require review.

The native control syntax was checked against primary documentation on
30 December 2026. DataCite's [query construction guide](https://support.datacite.org/docs/queries)
documents `prefix` and `suffix` as searchable fields, quotations for exact
matches, and the `AND` operator. Its [REST API query guide](https://support.datacite.org/docs/api-queries)
links the API's `query` parameter to that syntax. The construction guide does
not enumerate a `doi` query field, so this definition uses the documented
prefix/suffix conjunction. This verifies the stated syntax basis; actual
retrieval of the expected DOI remains an Actions execution gate. Only
documentation pages were read during this check.

| Resource | Each diagnostic request | Original census request |
|---|---:|---:|
| Page size | 5 | 50 |
| Maximum records | 5 | 300 |
| Maximum pages | 1 | 6 |
| Per-operation timeout | 15 seconds | 15 seconds |
| Total query timeout | 30 seconds | 30 seconds |
| Maximum retries | 1 | 1 |
| Minimum request interval | 1,000 ms | 1,000 ms |
| Retry base / maximum delay | 1,500 / 5,000 ms | 1,500 / 5,000 ms |
| Response-byte ceiling | 2,097,152 bytes | 2,097,152 bytes |
| Replay and cache writes | Disabled | Disabled |

The three-query process retains the consumer's existing 135-second subprocess
ceiling: three times the 30-second query budget plus five seconds allowance,
then 30 seconds process allowance. SearchRight owns admission, pagination,
transport, retries, source validation and redacted failures. The stored plan has
live execution disabled. The canonical Actions workflow must explicitly opt in
and bind the tracked plan, consumer revision and provider revision to the new
attempt. Acquisition, analysis and publication admission remain denied.

## What the original evidence establishes

The [first census run](https://github.com/edithatogo/physiology-medallion/actions/runs/52740074289)
retained one `invalid_response.datacite.metadata_text` outcome followed by nine
`budget_exceeded.total_timeout_seconds` outcomes. Its dataset process lasted
278.912201 seconds and retained zero dataset observations. The pinned
`ProviderRegistry::execute` starts a fresh timer per query, so these observations
do not establish a shared-budget defect.

The failure code maps to SearchRight's string-field shape and byte-budget checks.
The original failed export does not retain the offending page, record or field,
so the rejected value cannot be identified from that export. The timeout codes
also do not identify how much time was spent in transport, retries, admission
waits or pagination. The plan binds the original protocol, attempt and export
hashes without rewriting those original artifacts.

## Review of already preserved metadata

Two original DataCite objects were inspected against the pinned parser's string
expectations. These checks were limited to metadata; no source signal arrays or
new remote responses were acquired.

| Preserved object | Exact DOI | Checked strings | Observed mismatch |
|---|---|---:|---|
| `mobivital-datacite-metadata.json` | `10.5281/zenodo.15022885` | 5 | None |
| `smcs-datacite-metadata.json` | `10.5281/zenodo.17176531` | 11 | None |

The checked strings comprise the record ID, first title and every declared
related identifier's relation type, identifier type and identifier. The guards
require a nonempty string, no Unicode control characters and UTF-8 byte lengths
within the pinned limits: 2,048 for record IDs and related identifiers, 16,384 for
titles, and 128 for each relation/type field. Both objects also identify
themselves as `dois`, `findable` and `Dataset`. This is a direct review of those
fields, not execution of the complete upstream page parser. It neither
establishes that either object was in the failed radar response nor clears
unobserved records. No evidenced string-shape mismatch was found in this scope.

The preserved object hashes are:

- MobiVital: `9012ade06625add7398ff06fceb37d2ef002b4f736db97c975990eec93c6d512`.
- Smart Mattress: `7a5e704cb6e1aeef934b1849af354361139ff77dc7060af22468b9836e09ca5c`.

The relevant implementation is pinned at
[`631703abf3313c4bd2608c3c67fe0c90942dfc64`](https://github.com/edithatogo/searchright/tree/631703abf3313c4bd2608c3c67fe0c90942dfc64):
`crates/searchright-connectors/src/datasets.rs` (`string_field`,
`related_identifiers`, `parse_datacite_page`),
`crates/searchright/src/collection.rs` (`append_source`, failure-code mapping),
and `crates/evidence-search-core/src/provider.rs` (`execute`, rate admission).

## Interpretation and execution boundary

Page size, page count, record cap, query selection and observation time change
together. A successful diagnostic cannot isolate which change mattered, prove
that the original fault was fixed, or establish that later pages and other
queries would succeed. In particular, a successful control only demonstrates
retrieval and validation of that exact record within this attempt. The failed
attempt remains part of the evidence.

The existing consumer accepts this plan without modification:

```sh
python scripts/source_census.py \
  --plan discovery/diagnostics/datacite-20261230.json \
  --partition datasets \
  --provider-checkout /path/to/pinned-searchright \
  --searchright-bin /path/to/pinned-searchright/target/debug/searchright \
  --output /path/to/new-attempt
```

Without `--live` this command requests previews only. Live execution belongs to
the authorised canonical GitHub Actions workflow, with original receipts and
exports retained even if every query fails. A partial page remains partial;
successful execution, candidate projection or archive preservation grants no
source rights, scientific qualification or clinical capability.
