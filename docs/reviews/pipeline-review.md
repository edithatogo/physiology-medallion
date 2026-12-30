# Independent BIDMC pipeline review

Assessed: 2026-12-30 (Australia/Brisbane). Reviewer: `standards_recon`.

## Verdict

**Scoped acceptance for the first declared GitHub Actions execution. No remaining blocking defect identified in the reviewed pipeline after the two corrections recorded below.** This is acceptance of a bounded, non-fitted, clinical-reference-only experiment implementation. It is not scientific qualification, actual-source execution evidence, protected receiving, publication approval or durable preservation.

Reviewed `src/physiology_medallion/pipeline.py` and `tests/test_pipeline.py` in full. Supporting reads covered the actual frozen protocol/parameters/admission, the relevant source reader contracts, recording schema, and original shared evidence verifier. The reviewer made no implementation changes and performed no real-data acquisition or analysis. The integrator authored the corrections. Only this review was written.

## Exact reviewed identities

| File | SHA-256 |
| --- | --- |
| `src/physiology_medallion/pipeline.py`, final reviewed version | `2d671d349bd64e9d45cd474fd3aa6ca86072330a4fce1040afc16a70c185c941` |
| `tests/test_pipeline.py`, final seven-test version | `fcc9770b7bb5f80fff0b5baf43e0ff240f800ad7d10cb531063d76b1c213f792` |
| `schemas/recording.schema.json`, supporting metadata contract | `dc2f5cfad5a3b75db39ab061259cad8e154835c3ec8ce332415f9d7b77b7837c` |
| `experiments/bidmc-rates-v1/parameters.json` | `26c2ee311e548193e33156320bf5dac29e33c1aabddcafc4643d549b3c7cc641` |
| `experiments/bidmc-rates-v1/protocol.md` | `78bcd549a54ba57a709753f8d471fe6a77743ba5603d279c0d0d87ea92fafb09` |

The initial reviewed pipeline hash was `8762ae3e50f56fc8767b35234c0e5791473894f484a2f9e636cb0d4cc3c26b94`; its initial six-test file hash was `885fec7409711032870f29d7a8cebde61b2fcf70bfd6067210df401f235f8292`. Acceptance applies to the final identities above, not an unspecified later working tree.

## Findings and resolutions

### PIPE-01 — Required before execution, resolved: completed Gold rows were lost on a later-record failure

Initially, `run_pipeline()` held all evaluated windows in memory and wrote `gold/windows.json` only after every source record completed. A failure on a later record therefore retained earlier Silver files and QC counts but lost their completed numerical window results.

The integrator changed the loop to write `gold/by_record/bidmc_XX.json` immediately after evaluation and before aggregation. Each file identifies its record and participant, labels scientific status unassessed, and distinguishes a completed record from aggregate experiment completion. A subsequent failure leaves these files in the output inventory. Aggregate `gold/summary.json` is written only after the complete record loop succeeds.

The added regression injects failure on the second mocked record. It verifies one completed record, 96 retained comparison rows, presence of the per-record JSON in the digest inventory, absence of an aggregate summary, and a verified failed-attempt receipt. The reviewer inspected the changed lines and independently ran the regression as part of the final seven-test suite.

### PIPE-02 — Metadata correction reported by the author/integrator, resolved: PLETH was labelled as direct flow

During review the integrator replaced `peripheral_pulsatile_blood_flow` with `contact_photoplethysmogram` for the PLETH waveform and added that explicit schema value. This preserves the distinction between an optical pulsatile-volume surrogate and directly measured blood flow. The final source and schema hashes above include the correction. It does not change numerical estimates.

No additional implementation changes are requested by this review.

## Source to Silver assessment

The execution gate checks an Actions run/attempt/repository identity before creating output or invoking acquisition. The source freeze takes the checked-out Git revision from the declared repository, accepts immutable 40- or 64-character identities, rejects tracked differences from that revision, and hashes the numerical implementation plus unmodified shared envelope/verifier sources. It freezes the protocol, inputs, source admission, parameter file, pipeline graph, package/lock/Python declarations, recording schema, diagrams and vendor provenance before acquisition.

The environment check compares actual Python and declared dependency versions to the frozen declarations and records the runtime, platform, machine and runner image metadata. The canonical shared definition function gives the same definition a stable run ID; separate executions receive separate attempt identities. The integration tests exercise 64-character revision handling and stable definition identity across different attempts. Source/parameter changes remain identity changes rather than silent reuse of an old definition.

Bronze copies are rehashed against admitted source identities and must exactly cover the complete source inventory. The existing reader requires original subject and session metadata before it exposes a record for analysis; record number is not treated as a unique person. Repeated source subjects therefore remain one participant group.

Silver preserves native waveform/numeric timestamps, retains the extra 480-second endpoint sample, represents parsed missing values as Arrow nulls, and performs no interpolation or resampling. Raw breath sample labels remain alongside explicitly provisional origin-zero event times. Sidecars preserve source object hashes, transformation identities, source roles, group/session identities and unknown timing uncertainty. Channel/sensor/clock references are checked against the schema and the instantiated metadata.

Electrical ECG activity, contact PPG, impedance respiratory effort, manually annotated events, and monitor numerics remain distinct. PULSE is a pulse-rate reference rather than electrical heart rate. Monitor derivation is marked unknown with its unspecified device algorithm documented. Unknown waveform names map to an unknown sensor and `other` semantics. No generic waveform is silently promoted to an ECG channel.

The Gold calculation consumes the same parsed arrays written to Silver. The synthetic integration test checks actual Parquet time values, endpoint retention, null conversion and sidecars. This is a useful software equivalence check, not an assertion that source measurement calibration or timestamps have been scientifically qualified.

## Frozen parameter and Gold assessment

The current parameter file matches the executed design: 480-second records; eight non-overlapping half-open 60-second windows; fixed respiratory/cardiac bands; two fixed rate methods; at least three events per annotator; consensus only within 2 breaths/min; positive finite monitor numerics with at least 90% nominal coverage; fixed bootstrap seed and 2,000 replicates. The freeze explicitly rejects incompatible window/step/duration and event-minimum settings.

Each record produces six endpoint definitions with two methods per window. The primary comparison uses consensus manual events from the same impedance trace. Individual annotators and the one-sample-origin sensitivity remain separate secondary endpoints. Contact PPG versus monitor PULSE uses pulses/min; ECG II versus monitor HR uses beats/min. No unrelated datasets, participants or devices are joined as paired observations.

Signal estimates are computed once per channel/window and reused across its reference comparisons. Incomplete, irregular, nonfinite or constant signal windows abstain while remaining scheduled rows. Annotation disagreement withholds the consensus reference without discarding the signal estimate or the row. Numeric reference coverage records expected, observed, valid and invalid counts; irregular numeric timestamp grids are explicitly rejected. These behaviors agree with the frozen protocol.

The origin sensitivity uses the preserved source sample labels to construct the alternative index convention. When that convention is unavailable, it remains missing rather than inventing an event. The boundary regression shows why an 8 ms shift can alter half-open-window event membership even though within-window inter-event intervals otherwise remain translation invariant.

Summaries group homogeneous endpoint/method rows and retain participant-equal statistics, availability, eligible-reference coverage, abstentions and limitations from the reviewed baseline API. The fixed-seed permuted-reference diagnostic is explicitly descriptive and is not presented as an inferential null test. No fitted model, untouched test set, deployment selector, calibration claim or independent clinical accuracy is asserted.

The numerical method settings described in parameter strings and the fixed quality fractions match the currently frozen implementation. Those descriptive fields are not a general executable configuration engine; future changes must still update implementation/protocol coherently and receive a new definition identity.

## Failure and evidence integrity assessment

Failures after a successful freeze retain the start receipt, frozen inputs, any written data, an execution receipt, artifact inventory, shared envelope and verification result. Failures during an incomplete freeze cannot claim a valid prospective envelope and instead leave explicit failed verification. The fresh output directory prevents overwriting an earlier attempt.

The final status distinguishes data execution from verification. A failed data run can have a valid, verified failure envelope; that does not turn the data run into a pass. A verification error changes the overall result to failed while retaining the original data-execution status. Scientific and publication statuses remain unassessed/unpublished in both cases.

The output inventory records file sizes and SHA-256 identities for produced data, including preserved per-record Gold, without a self-hash cycle. The original shared verifier checks the envelope, definition identity and the bounded local artifacts directly referenced by that envelope. The large data files are represented by their digest inventory rather than inserted wholesale into the verifier's bounded artifact list. Accordingly, `verification_status=passed` means the stated envelope/control/inventory checks passed; it is not a transitive independent reread of every large data file. The test explicitly reflects this scope. A later receiving/preservation step must verify exact data bytes against the inventory and retain its own receipt.

All current references and artifacts remain explicitly ephemeral. Neither local digest calculation nor an Actions upload is promoted to durable preservation, producer authentication, scientific acceptance or publication. Actual source parsing, complete 53-record execution and remote artifact readback remain outcomes to observe in Actions and subsequent receiving work.

## Independent verification

Executed the final existing integration suite once after the concrete partial-result correction, using the configured primary Python runtime. `PYTHONPATH` included `src` and the existing private validation dependency directory containing the pinned schema validator; no dependencies were changed by this review.

```text
python -m unittest discover -s tests -p test_pipeline.py -v

test_actions_gate_precedes_output_or_acquisition ... ok
test_definition_identity_stable_across_attempts ... ok
test_failed_acquisition_retains_verified_failure_receipt ... ok
test_later_record_failure_retains_completed_record_windows ... ok
test_native_tables_windows_summary_and_shared_verifier ... ok
test_numeric_threshold_invalid_counts_and_irregular_grid ... ok
test_origin_boundary_sensitivity_and_disagreement_retained ... ok

Ran 7 tests in 1.134s
OK
```

The tests use generated fixtures and mocked acquisition only. No exploratory test suite or real-data local analysis was added. The integrator's full-suite run, reviewed PR, current required checks and receiving-branch status remain separate integration evidence.
