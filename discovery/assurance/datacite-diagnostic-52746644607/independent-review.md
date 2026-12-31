# Independent DataCite diagnostic review

Review: 2026-12-30T12:47:07.559272Z. [Original workflow](https://github.com/edithatogo/physiology-medallion/actions/runs/52746644607), attempt 1,
artifact **18238479886**, source `8cd55fc30834c3a49b0ada436793eca26ea48bf2` and SearchRight
`631703abf3313c4bd2608c3c67fe0c90942dfc64`.

## Conclusion

The original metadata archive and candidate lineage pass the checks in this
review. **The known-DOI positive control failed, and this diagnostic does not
qualify physiological dataset discovery.** No source admission is granted.

| Request | Original status | Observed outcome |
|---|---|---|
| datacite.control-mobivital | failed | budget_exceeded.total_timeout_seconds |
| datacite.radar | failed | budget_exceeded.total_timeout_seconds |
| datacite.optical | partial | 5 records; 1 page; truncated at record cap |

The frozen control requires the exact `doi:10.5281/zenodo.15022885` in a successful
provider result bound to the control request. The control instead has a timeout
outcome and no receipt. Neither a zero process exit code nor another request's
records meets that criterion. This does not establish that MobiVital is absent.

The five optical records retain NorESM1-M CMIP5 climate-output titles:
`10.11582/2014.00005`, `10.11582/2014.00006`, `10.11582/2014.00007`, `10.11582/2014.00008`, `10.11582/2014.00010`. No physiological relevance is established by the retained metadata.
They remain candidate leads, with acquisition, analysis and publication all
`not_admitted`. This is a title-screening observation for five records from a
single partial page; no overall precision or recall estimate is supported.

## Integrity and lineage checked

The **17,050-byte original ZIP**, SHA-256
`425392e6b08c592a8f8386a35d0357a7afdc16280b824ef29af493f922ee7833`, matches the independent GitHub artifact API metadata.
All **11 declared payload members** match their lengths and SHA-256 hashes;
there are **13 ZIP members** including the inventory itself and the separate
workflow terminal-state receipt. The original archive remains unchanged.

The definition ID, protocol and manifest hashes, consumer hash and provider
Cargo lock hash match. Re-materialising the frozen manifest without provider
execution reproduces it exactly. Native queries agree across plan, preview and
live export. Native-query and request-compilation SHA-256 values were recomputed.
The unchanged consumer's pure export validation and candidate projection reproduce
all five original candidates and their receipt/query/export links exactly.
Provider BLAKE3 receipt digests were retained but not independently recomputed;
the executed provider binary was not rebuilt in this review.

Both provider subprocesses exited zero, while the consumer attempt and workflow
correctly retained failure because two requests failed. The optical outcome
remains partial, with its original record-cap warning. Preservation does not
change those execution states.

## Bounded construction review

At the pinned revision, `dataset_search_request` copies `native_query` into
`strategy.query`; the DataCite adapter copies it into `DataCiteRequest`; the
request builder appends it as `query` through the URL library. The fixed endpoint
is `https://api.datacite.org/dois`, with `resource-type-id=dataset`, `page[size]=5`
and initial `page[cursor]=1`. The shared HTTP transport consumes that URL in its
GET call. File hashes and immutable source paths are recorded in the JSON review.

**No request-construction defect is demonstrated in that inspected path.** This
is static source and preserved request-object evidence. The export does not
retain the complete wire request, raw response or matching-field explanation,
so it cannot establish why those five records were returned. The failed queries
do not identify a timeout phase. Retrieval precision and known-source recall
remain unresolved; no guards, budgets, provider code or consumer code were changed.

## Independent durable readback

All three files were fetched at immutable Hugging Face revision
[`35a693e46ae13d62764e27045ec5070b5e634499`](https://huggingface.co/datasets/edithatogo/physiology-medallion/tree/35a693e46ae13d62764e27045ec5070b5e634499/discovery/runs/52746644607/attempt-1).
The original ZIP is byte-identical to the local original. README and preservation
manifest bytes also match their immutable-revision Git object identities. The
[readback receipt](datacite-diagnostic-52746644607-hf-readback.json) records all
three SHA-256 values and actual readback times.

The [GitHub release](https://github.com/edithatogo/physiology-medallion/releases/tag/census-run-52746644607-attempt-1) is
`immutable: false`. Its `source-census.zip` is the existing workflow's **16,936-byte
repacked archive**, SHA-256
`b9e3b27b668998915d5cfc7115df8564e0271b802d09c301c40ba0de40f519ad`;
it is distinct from the original Actions ZIP retained on Hugging Face.

No live discovery query, dataset acquisition, physiological analysis, source
admission or provider mutation occurred in this review. Any further diagnostic
requires a separately frozen definition; this attempt remains negative evidence.
