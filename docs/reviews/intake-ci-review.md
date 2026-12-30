# Independent intake, CI and presentation review

Assessed: 2026-12-30 (Australia/Brisbane). Reviewer: `standards_recon`.

## Verdict and scope

**No remaining blocking issue identified in this bounded review after the dashboard availability-key correction.** The code is suitable to attempt the declared CORA original-object acquisition and MAT metadata inspection in Actions. This verdict does not qualify physiological measurements, timing, the optional reader against actual source files, the forthcoming BIDMC pipeline, durable preservation, or protected integration.

Reviewed `src/physiology_medallion/radar.py`, `.github/workflows/research.yml` and `scripts/build_site.py`. Read supporting synthetic tests, the pinned CORA object/primary metadata manifests and format contract, the current summary keys, and repository/conductor instructions. The reviewer made no implementation edits, remote writes, real waveform acquisitions or physiological analyses. Only this review document was written; test fixtures used temporary directories.

Working-tree files, rather than an assumed clean commit, identify the reviewed implementation. Observed local Git HEAD was `731ae18a658877f236f7c71dbe3153b82eeb2ef8`.

| Reviewed file | SHA-256 |
| --- | --- |
| `src/physiology_medallion/radar.py` | `3b5ef8e2a6209c047bd2e3edb3e882269b6a5bd225dcd37e332606429368f759` |
| `.github/workflows/research.yml` | `fdcdfbd46b17e6e08f158e8f5b2600c1cb176e6897992851e295818b0508962b` |
| `scripts/build_site.py` after correction | `167dce8282f6e931c1de9c61f8aea51cc4cbdb70a4b728d3fe28d38c6bb55cb9` |
| `tests/test_radar.py` | `c4ad47de2d98c1272f0810700daa7e5b64974cc6babb05373afd56fd4c851ce8` |
| `tests/test_site.py` | `53b2f5b940d5120562e3e1a52b92bac792e894248d1cb4ff6857847a8e04e79d` |
| `catalogue/cora120-format-contract.json` | `9ba4498c800cb411fd0612f2632c071fafe971fcb00f31cfb7470d8d5a7491d0` |

## Findings

### ICI-01 — Required correction, resolved: dashboard hid available output availability

`build_site.benchmark()` originally requested `prediction_availability`, while `baselines.summarize()` emits `output_availability`. The table would therefore display “Not established” for an existing metric. The integrator changed the key during this review and added a synthetic presentation test. The final source hash above is for the corrected version.

Verification: `test_summary_availability_is_displayed_and_missing_result_is_explicit` passes. It checks that output availability `0.625` and evaluable coverage `0.75` appear as table cells, and that a missing result has an explicit absent-result message. The pipeline author confirmed the intended `gold/summary.json` top-level `results` list; final pipeline-to-view integration is outside this review.

### ICI-02 — Optional, narrowly scoped provenance test improvement

The existing CLI test verifies the local-execution guard and a preserved failed transport attempt. It executes the new freeze-writing path, but does not assert its central identity guarantees: checked-out HEAD versus trigger SHA, original manifest/metadata digests, definition-ID recomputation, freeze existence before the mocked transport, or refusal to reuse an existing output directory.

Preserve the current thirteen tests. Extending the existing CLI test with these few assertions would cover the newly added behavior without introducing real data or a large new test suite. This is a coverage recommendation, not an observed source-binding failure: inspection shows `main()` takes `source_commit` from `git rev-parse HEAD`, keeps `GITHUB_SHA` separately as `trigger_commit`, hashes the actual input bytes and implementation files, and writes the freeze before calling acquisition.

### ICI-03 — Optional robustness: bootstrap failures precede attempt recording

In `radar.main()`, Git revision discovery and package-version lookup occur before the `try` that writes `attempt.json` on failure. An error at that early stage can leave a fresh directory with no attempt receipt; the workflow log still records the failure. The current workflow checks out the repository and installs dependencies before invocation, so no failure was observed here.

If uniform failed-attempt receipts are required even for bootstrap failure, initialise a minimal receipt before those operations and run them inside the guarded block, allowing source identity to remain explicitly unknown on failure. Also pass the resolved repository directory to Git rather than depending on the caller's working directory. Recording the actual Python version alongside NumPy/SciPy would make the intake receipt more self-contained; the workflow currently pins the requested Python version separately.

## Source binding, rights and representation assessment

`validate_manifest()` restricts intake to the declared dataset, DOI, edition and CC0 disposition. It binds the original metadata bytes to SHA-256 `2130c3c40a112f4fed094ea98a6cbdb5577dccd7ea491f96f5cd956c95b15b52`, then reconciles every object path, file ID, original size, source checksum, restriction flag and access URL against that pinned metadata. Inspection of the preserved metadata confirms edition 1.3, `CC0-1.0`, 98 unrestricted objects including 96 MAT files, total size 32,448,215 bytes, and largest object 1,411,993 bytes. Those objects fit the implemented 2,000,000-byte per-file and 40,000,000-byte total limits.

The workbook mapping correctly pairs its uploaded original representation (`Subject Information.xlsx`, 35,069 bytes, `?format=original`) with the published original-file checksum. It does not pair that checksum with the converted TAB representation. Published MD5 is used as the upstream object-identity check; SHA-256 is separately calculated for the preserved byte store. No cryptographic-hardness claim is made.

The downloader verifies sizes/checksums, rejects unexpected redirects, preserves already verified originals, and journals completed objects before proceeding. A later failure preserves successful acquisition entries and removes incomplete download files. The output directory guard prevents a CLI rerun from overwriting an existing attempt. Raw objects remain source-native.

The CLI does not invoke `read_cora_record()` or any physiological estimator. MAT inspection exports variable names, classes, shapes and sampling metadata, with explicit holds for missing fields and unsupported formats. Every outcome keeps benchmark status held and scientific qualification unassessed. A successful metadata inspection is not proof that all arrays meet a downstream reader or physiological-quality contract; the current wording appropriately limits the claim.

The optional reader preserves documented channel-specific rates and times, participant grouping across scenarios, native reference array dtype, and missing samples. It labels radar displacement as author-derived, keeps unknown reference amplitude calibration and clock uncertainty explicit, and performs no alignment or resampling. Its source-native mapping still needs inspection against the actual admitted MAT files in Actions. Primary-author format claims were assessed through the supplied format contract and references, not newly re-established by downloading author code or waveforms during this review.

## Workflow and dashboard assessment

Both acquisition/research jobs depend on the successful `software` job. That job runs synthetic tests and repository/catalogue checks first. The workflow requests read-only repository contents, disables persisted checkout credentials, pins action references, installs hash-locked binary dependencies, and contains no publishing credentials or deployment action. Its branch/PR event behavior is explicit. This review did not independently re-query remote action tags or branch-protection settings.

The checkout deliberately uses the PR head SHA when present. Radar records that actual checkout separately from the event trigger SHA. Consequently the PR job qualifies the candidate source it checked out; current-receiver integration checks and any required-check registration remain the integrator's separate gate.

Artifact upload is attempted even after the relevant execution step fails. Ninety-day Actions artifacts remain ephemeral: radar receipts explicitly keep durable preservation `not_received` and publication `not_admitted`. The workflow does not claim that artifact creation is durable receiving. Preserve those holds until a qualifying external receipt exists.

The dashboard formats canonical catalogue/readiness files and supplied summaries. It does not analyse physiological data, promote readiness on its own, or infer a passing result from absence. Its build manifest hashes the inputs and produced HTML. Research limitations distinguish contact references, author-derived radar displacement, respiratory effort, electrical cardiac activity and peripheral pulse, and make no clinical or validated-model claim.

## Verification and sufficiency of the existing radar tests

Executed locally with the configured primary Python runtime and `PYTHONPATH=src`:

```text
python -m unittest discover -s tests -p test_radar.py -v
Ran 13 tests in 0.080s — OK

python -m unittest discover -s tests -p test_site.py -v
Ran 1 test in 0.001s — OK
```

The thirteen radar contracts provide useful bounded coverage: original workbook identity; altered metadata and rights; acquisition limits; byte/hash preservation; cached-object integrity; partial failures; response size/hash/redirect behavior; storage-path constraints; local-execution guard; failed-attempt receipt; metadata-only exports; native array/clock mapping; missing fields, invalid sampling and unsupported MAT formats. They are sufficient to retain as the intake software suite. They are not evidence of actual-source execution, timing qualification, calibrated physiological error, scientific validity or clinical suitability.

The existing `catalogue/cora120-software-validation.json` records a different, older radar source hash (`5840075a9fb242653f59c3fa4a36c4f81abdf02ccce06c06fb40b563d34b8886`). It is valid historical evidence for that version and should remain historical; use a new receipt or this review's exact source/test evidence for the changed implementation.

No further broad or real-data tests are requested by this review. The next substantive evidence comes from the explicitly scoped Actions attempt and its observed receipts.
