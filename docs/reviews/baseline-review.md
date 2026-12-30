# Independent baseline review — 30 December 2026

Reviewer: `standards_recon`, read-only for these implementation and test files.
Scope: the first bounded, unfitted, clinical-reference-only rate benchmark.
Only synthetic software cases were executed. No implementation edits or real
physiological analyses were performed by this reviewer.

## Reviewed identities and disposition

- `src/physiology_medallion/baselines.py`: SHA-256 `b99bd72d514b46e8dbf4f0207cf6273ee17d24d5d4b28d5b36ebbe752641d1cf`.
- `tests/test_baselines.py`: SHA-256 `717672738d03019d6abdc695754e41703271c836c90bbb047f64de5b6e9c2b1c`.

These identify local source bytes, not a commit or receiving receipt. This report
preserves findings for those bytes; subsequent fixes need bounded rechecking.

**Changes requested:** resolve B02–B04 below. B01 was repaired during review and
rechecked successfully. The primary estimands, cluster-bootstrap structure and
window-end timing boundary are reasonable for the narrow declared scope.

## Concrete findings

### B01 — Integer-lag test failure: repaired

The original implementation estimated 119.047619 beats/min for a pure 120-bpm
sinusoid at 125 Hz and failed the existing 0.6-bpm tolerance. The true period is
62.5 samples, so integer-lag estimation cannot achieve that tolerance here.
The implementer added documented three-point parabolic peak refinement constrained
to the fixed band before any real-data execution. The reviewer reran all four
baseline tests: **4 passed**. The initial run was **3 passed, 1 failed**. The
stronger test was retained rather than relaxed.

### B02 — Nonfinite or incompatible rows count as valid pairs

`summarize` treats every non-`None` value as available. A synthetic NaN estimate
reported availability/coverage of 1.0 and NaN errors; an infinite reference
reported complete coverage and Infinity error. Rows with `breaths/min` and
`beats/min` were combined and labelled with the first unit.

Required: reject nonfinite non-`None` numeric rows and mixed units at the summary
boundary, or establish a mandatory tested caller contract. Missing values need
an explicit retained reason. Add NaN, Infinity and mixed-unit regression cases.
A later canonical-JSON serialization failure is not an adequate only guard.

### B03 — Flatline threshold depends on arbitrary amplitude units

The identical synthetic 12-bpm sinusoid produced rates at amplitude `1e-7` but
was classified `constant_signal` at `1e-10`, although both passed the window
extractor. The `dot(x, x) <= epsilon` check uses an absolute energy threshold.
The reader reports unknown waveform amplitude units, so changing a unit scale
alone must not imply physiological loss of signal.

Required: normalize numerical scale or use a justified relative flatline check;
retain an actual constant-signal abstention. Add a rescaling invariant over a
declared finite range. Machine epsilon is not a physiological quality threshold.

### B04 — Equal-score ordering can create an apparent quality benefit

The selective diagnostic sorts by quality, then participant ID/start time, and
takes fractional prefixes even when the cutoff splits equal scores. With equal
quality, IDs determine which errors survive. Two equal-quality rows with errors
0 and 10 can produce half-coverage MAE 0 versus full MAE 5; reversing their ID
order reverses the apparent benefit without changing any quality information.

Required: use score-threshold groups including all ties, allowing actual coverage
fractions to differ, or an explicitly justified averaged tie treatment. Add a
tied-score identifier-permutation regression. Missing quality should remain
unranked rather than become zero, which currently outranks a negative ACF score.
Keep the diagnostic exploratory and uncalibrated, as currently labelled.

### B05 — Annotation validation after selection: minor boundary issue

`annotated_rate([NaN, 0, 5, 10], 0, 60)` returned 12 because the mask discarded
NaN before the finite check. The current intake already removes documented
padding and validates events, so a correctly constrained first pipeline is
protected upstream. Either validate before selection or document this helper's
requirement for the intake's validated finite vector. Preserve intentional
padding semantics in the reader.

## Estimands, coverage and bootstrap

Primary MAE averages participant-specific mean absolute errors over evaluable
windows. Bias uses the corresponding equal-participant signed error, with sign
estimate minus reference. RMSE is the square root of the equal-participant mean
within-person MSE, not the average of participant RMSEs. These are coherent
conditional-accuracy estimands.

All-abstention participants are absent from conditional error summaries. The
implementer added `all_participants` and `participants_without_evaluable_pairs`
during review, making their absence explicit. Availability and coverage are
window-weighted; primary errors are participant-weighted. Pooled median/p95 and
the selective curve remain explicitly window-weighted. Preserve these labels.

The caller must retain all planned windows, including abstentions, and disclose
whole-record/source exclusions. Dropping failed records before creating rows
would inflate coverage despite correct arithmetic in this function. Additional
participant-level coverage would be useful but is not necessary for the stated
window-coverage estimand.

Resampling participant-level mean absolute errors is a valid cluster bootstrap
for equal-participant MAE, conditional on observed eligible window summaries.
It preserves within-person dependence by resampling the whole participant. It
does not capture reference uncertainty, population selection or informative
missingness. The CI hold below ten participants is explicit; ten participants
are not thereby scientifically sufficient. A maintained reproducibility and
row-order test for the active CI branch would strengthen verification.

## Repeated-measures agreement

The balanced random-intercept method-of-moments arithmetic is correct within
its declared model. An independent synthetic example with errors `[-1, 1]`,
`[1, 3]`, `[3, 5]` produced bias 2, within-person variance 2, between-person
variance 3 and limits `2 ± 1.96 × sqrt(5)` = `[-2.3826932359, 6.3826932359]`.
The implementation matched those independently calculated values.

Holding agreement for unbalanced or insufficient groups is appropriate; pooled
window SD is not substituted. Confidence intervals for limits are explicitly
absent. Add this positive arithmetic example to maintained tests if claiming
the agreement branch is verified. State that the model does not accommodate
additional serial residual dependence or changing within-person error variance.
When a variance component is truncated at zero, reporting its untruncated value
would improve transparency. A zero estimate is not evidence of no variability.

## Temporal and scientific scope

Detrending and zero-phase filtering use the completed 60-second window. Emission
at window end therefore introduces no samples beyond the declared emission
boundary. This is not a sample-by-sample causal detector. The extractor test
confirms that changing samples at/after the boundary leaves the input window
unchanged. The caller must timestamp results at window end and report processing
latency separately.

The manual reference is inverse mean inter-event interval from at least three
events inside a half-open window, not event count divided by duration. Constant
annotation offsets preserve interval differences only when event membership
does not change; near-boundary membership can change. The planned one-sample
annotation-origin sensitivity check is appropriate.

Maintain endpoint distinctions: RESP versus manually annotated events from the
same impedance waveform; PPG pulse versus monitor PULSE; ECG rate versus monitor
HR. These do not establish an independent airflow reference, adjudicated beat
detection, contactless performance, arrhythmia detection, calibrated uncertainty
or deterioration prediction.

Stable participant split labels do not prove that future subsets remain unseen:
this unfitted baseline evaluates all groups. Later model development needs an
independent evaluation source or explicit accounting for prior label/aggregate
exposure. Nothing in the current non-fitted arithmetic creates train/test leakage
by itself.

## Actual execution and limits

Python 3.12.16, NumPy 2.3.5 and SciPy 1.17.0 were used for:

```sh
PYTHONPATH=src python -m unittest discover -s tests -p test_baselines.py -v
```

Initial result: one failure among four tests. Updated result: four passes.
Additional bounded synthetic probes checked agreement arithmetic, malformed
summary rows, units, missing quality, annotations and amplitude rescaling.
No real source measurements or research estimates were computed.

Full pipeline source admission, complete denominators, prospective freezing,
actual Actions execution, durable preservation, output claims and protected
receiving require their own evidence. This is not a scientific-performance or
clinical-validity qualification.
