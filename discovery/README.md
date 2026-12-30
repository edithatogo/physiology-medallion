# Bounded public-source discovery

This is the metadata-discovery boundary for the physiology census. It invokes
the existing SearchRight CLI at the exact pin in `plan.json`. SearchRight owns
provider transport, pagination, rate limits, response validation and redacted
errors. This consumer owns the search protocol, original export retention,
exact-identifier candidate grouping and subsequent source-specific review.

The current plan combines ten modality/population groups with PubMed and Europe
PMC reference queries and DataCite Dataset queries. The native strategies are
explicit and versioned; similar wording does not establish equivalent search
semantics or comprehensive recall. A source query may complete while the census
remains incomplete. Query budgets are reported and never silently increased.

Direct PhysioNet, Crossref, Zenodo, Figshare, IEEE DataPort, Hugging Face, GitHub
and institutional repository review remains complementary work. DataCite may
find their registered dataset DOIs but does not replace reading their actual
release objects and terms. No second HTTP client or dataset downloader is added.

## Execution

Build the pinned provider using its own lock and toolchain:

```sh
cargo build --manifest-path /path/to/searchright/Cargo.toml --locked \
  -p searchright-cli --features searchright/live
python scripts/source_census.py --provider-checkout /path/to/searchright \
  --searchright-bin /path/to/searchright/target/debug/searchright \
  --output /path/to/new-output
```

Without `--live` the wrapper only runs provider previews; it obtains no source
records. Live operation additionally requires GitHub Actions for the canonical
repository, an exact clean consumer and provider checkout, valid original run
identity, and the explicit `--live` option. The dedicated workflow owns scheduling
and build/execution permissions. No paid or credentialled source is used.

Use `--partition references` or `--partition datasets` for independent units.
Repeated `--request-id ID` arguments select a declared subset; this selection is
part of the immutable run definition. A new attempt always uses a new directory.
There is no hidden cache, persisted pagination cursor or deletion inference.
Re-running a subset is a new observation, not exact replay of an earlier index.

Every attempt retains the original plan, native manifests, provider previews,
original stdout/stderr, bounded query outcomes, run/attempt identity, hashes,
candidate projection and an HTML review report. Provider failure, partial
pagination, empty successful queries and wrapper contract failure are distinct.
Exit status is 0 for preview/complete, 2 for partial queries, and 1 for any failed
process/query/contract. Workflows should retain attempt files even on nonzero exit.

## Candidate semantics

Candidates have metadata-only `candidate` status. Acquisition, analysis and
publication are all `not_admitted`. Exact namespaced identifiers are grouped;
DOIs are case-normalised. Source observations, query/receipt identity and original
export location remain attached to every grouped candidate. Missing identifiers
remain distinct unresolved observations. Related publication/version identifiers
are not used to merge datasets, and no title similarity or inferred study/person
link is created. The full original SearchRight exports retain typed relationships.

The candidate count is neither a dataset count nor a count of independent
studies, people or cohorts. No result is automatically excluded. A complete
query, valid manifest, successful workflow, source-provided licence label or
public identifier establishes no source rights or scientific eligibility.

## Preservation and review

Workflow artifacts are transient review material until independently archived
at an eligible immutable destination and read back. The wrapper records this
preservation hold. It does not write to the source catalogue, Conductor readiness,
Hugging Face, a default branch or any publication endpoint. Source-specific rights,
privacy, clinical semantics, release-object inspection and methodological review
remain separate gates.

Run local synthetic verification with:

```sh
python -m unittest discover -s tests -p test_source_census.py -v
```

Synthetic tests validate software contracts only; no local research search or
physiological analysis is represented as executed evidence.
