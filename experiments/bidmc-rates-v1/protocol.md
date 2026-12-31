# BIDMC reference-rate benchmark v1

## Question and scope

How do fixed conventional spectral and autocorrelation estimates agree with
the released BIDMC respiratory annotations and monitor rate numerics, including
abstentions, label disagreement and tail errors? This is a reference-only
descriptive benchmark. It does not test contactless sensors, independent airflow,
clinical event detection, cross-domain transfer, fusion or prospective utility.

The immutable input manifest pins all 53 source records and documentation by
upstream SHA-256. It contains author-exported CSVs rather than original hardware
buffers. The separate admission records ODC-By-1.0 and original copying terms.
Original bytes and notices remain unchanged in Bronze. Silver Parquet names are
distinct and preserve the source representation and modification provenance.

## Freeze, grouping and eligibility

Before acquisition/analysis, the runner writes the canonical definition and
start receipt. Its identity binds this protocol, parameters, input inventory,
pipeline graph, requirements lock and exact checked-out source revision. All
analysis runs in GitHub Actions. Repeats have distinct original attempt receipts.

Extract the documented original MIMIC-II subject identifier before windowing.
Namespace it by source and keep repeated records/sessions in the same group.
An absent identifier blocks analytical admission. No train/test split is claimed:
the fixed baselines are not fitted and all admitted groups are described. Future
learned models need a new frozen participant-separated design and genuinely
independent evaluation; these results are not a preserved untouched test set.

Use eight non-overlapping half-open 60-second windows within [0,480) for each
record. Preserve the extra endpoint sample in Silver. An incomplete, nonfinite,
irregular or constant signal window produces an explicit abstention. It remains
in the availability denominator. No interpolation conceals missingness.

## Endpoints and algorithms

The primary endpoint is participant-equal mean absolute respiratory-rate
difference against the consensus of two manual annotations of the **same
impedance trace**. Each annotator's rate is 60(n-1)/(last-first) for at least three
events inside the window. Consensus is their arithmetic mean if their difference
is at most 2 breaths/min. This analyst-selected label rule is not a validated
clinical threshold or deployment-time feature. Preserve individual labels and
report sensitivity against each annotator, including disagreement windows.

The source README does not settle zero- versus one-based breath sample indices.
The reader preserves the original indices, uses waveform timestamps under an
explicit zero-based working convention, and records a possible 8 ms offset.
Reference-rate intervals are translation-invariant except events at window edges.
Run and report a one-sample-shift sensitivity analysis. Exact event-timing,
cardiorespiratory coupling and pulse-arrival inference remain unsupported.

Secondary endpoints compare a contact-PPG pulse-rate estimator with the median
released monitor PULSE numeric, and an ECG rate estimator with monitor HR. These
are device-agreement checks, not independent clinical accuracy or arrhythmia
validation. Preserve electrical versus peripheral-pulse semantics. A numeric
reference needs at least 90% of expected one-second observations, each finite
and positive; invalid reference values are recorded, never imputed.

Parameters are fixed in parameters.json. Normalize each complete window by its
maximum absolute amplitude before linear detrending, then normalize the residual
by its maximum absolute amplitude. Exact constants and a normalized detrended
residual no larger than 32 times float64 machine epsilon abstain. This is a
dimensionless numerical floor, not a physical amplitude or noise threshold.
Amplitude units do not determine rate eligibility within the declared finite
floating-point range. Apply a third-order bandpass with two passes within the
completed window, then use a Hann
periodogram and normalized autocorrelation with three-point parabolic peak-lag
refinement constrained to the fixed band. Fourfold zero padding refines the
frequency grid; it does not increase measurement information or accuracy. Both
passes occur after the window ends: the algorithm uses no later window, but
incurs 60-second availability latency plus measured processing time. No beat
detector or continuous real-time capability is claimed.

## Statistics, quality and controls

Reject nonfinite nonmissing summary values, mixed units, and mixed endpoint
identities. Missing rates or quality use explicit None with the window reason
retained; missing quality does not remove a valid pair from primary errors.
Report participant-equal MAE, bias and RMSE; pooled median and 95th-percentile
absolute errors; all-window output availability; reference availability; and
coverage conditional on eligible reference. Bootstrap participants 2,000 times
with the fixed seed. Nominal population confidence intervals are withheld when
fewer than ten participants contribute paired observations. Report people with
no evaluable windows separately so complete-case error is not mistaken for
all-person performance.

For balanced groups with at least two paired windows, report descriptive
random-intercept repeated-measures agreement limits separating within-person
and between-person variance. Otherwise withhold that interval. This restricted
model assumes constant bias and homoscedastic normal random effects, without
additional serial residual dependence; its limits
are not clinical acceptability thresholds or confidence bounds. A later protocol
may prespecify an independently verified unbalanced agreement model.

Spectral concentration and autocorrelation height are uncalibrated quality
scores. Error-versus-coverage is an explicitly retrospective threshold diagnostic.
For each target fraction of quality-ranked paired windows, include every score
at or above the cutoff, including all ties; report achieved coverage even when
the target fraction is unattainable. Participant or recording identifiers never
break a quality tie. Missing quality remains unranked and its pair count is
reported; it is not assigned a zero score. The diagnostic may therefore stop
below full paired coverage, or contain no curve when all quality is missing.
There is no fitted selective predictor or uncertainty calibrator. Include a
fixed-seed permuted-reference diagnostic; it is not an inferential null test or
proof that physiological information was used. Preserve failures and nulls.

There are no confirmatory model superiority tests or multiplicity-adjusted
biomarker claims in this slice. External validation, sensitivity to clock drift,
missing-modality robustness, subgroup validity and calibrated uncertainty remain
open work. The first run is executed evidence, not scientific qualification.

## Evidence and preservation

Write every window, per-record QC, grouped summary, runtime receipt, native
environment and digest inventory. Validate actual Silver sidecars against the
recording schema and the original shared experiment envelope. A passing verifier
is an integrity/shape check, not producer authentication or scientific approval.
Retain failures and preserve eligible original/derived objects at an immutable
durable destination after scope/rights review. GitHub artifacts are explicitly
ephemeral until their bytes have been archived and independently read back.

Primary source: https://physionet.org/content/bidmc/1.0.0/ (doi:10.13026/C2208R).
