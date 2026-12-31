# Reference-only benchmark: scientific methods and source review

This workstream verifies source metadata and proposes a first benchmark. It has not acquired complete waveform objects or executed a scientific analysis. All substantive analysis is to run in GitHub Actions. The first single-record slice establishes acquisition, parsing and execution only; it cannot establish generalisation or scientific qualification.

## First source and rights

Use BIDMC PPG and Respiration 1.0.0, DOI 10.13026/C2208R. The [source](https://physionet.org/content/bidmc/1.0.0/) releases 53 eight-minute records with 125 Hz ECG/contact PPG/impedance waveforms, 1 Hz device numerics and two annotators' manual breaths. CSVs are author-exported representations, not untouched acquisition buffers. The current database license is ODC-By 1.0. The original LICENSE additionally points to [legacy copying conditions](https://archive.physionet.org/copying.shtml#data): preserve attribution and originals, and rename modified files with source/change notices. Preserve both editions. Broad reuse does not establish that every possible model release is privacy-cleared.

The pinned smoke and all-53 manifests contain 4 and 212 CSV/fixed-metadata objects with upstream SHA256 values. Hashes were read from the source manifest; full object byte verification remains for acquisition. Only the first signal CSV header was read here: Time [s], RESP, PLETH, V, AVR, II. Its HTTP Content-Length is 2,678,552 bytes. The WFDB header reports 60,001 samples: evaluate half-open windows within [0, 480) and preserve the terminal timestamp.

The source README does not establish whether manual breath sample labels are zero-based or one-based. Preserve their original values. The reader's provisional conversion uses the published waveform timestamps and records that the origin is unverified. One index corresponds to 8 ms at the nominal rate, but a gap can make its timing displacement larger. Even a constant shift can change event membership at a window boundary. Freeze the selected convention and a sensitivity check before scientific evaluation; precise event timing remains unqualified until the source convention is established.

## Frozen initial evaluation proposal

Freeze the object manifest, code revision, algorithm parameters, endpoint specification and analysis plan before inspecting any result. Use conventional spectral and autocorrelation RR baselines from impedance. Label this agreement with manual annotation of the same impedance trace. It does not test contactless sensing or establish equivalence with measured airflow. A PPG pulse-rate baseline may be compared with monitor ECG-derived HR, but discordance is not necessarily estimator error; the electrical/mechanical distinction matters.

Use 60-second non-overlapping windows initially, with all missingness and failures retained. Preserve native timestamps and return no estimate for malformed, discontinuous or inadequately observed windows. Fix respiratory search bounds before execution. Count all eligible windows in coverage denominators, including estimator abstention. Do not choose reference intervals after observing algorithm error.

For each annotator, define the window rate from event intervals: `60 * (n - 1) / (last_event - first_event)`, requiring at least 3 events inside the window. Keep both individual reference rates. A prespecified consensus can average those rates where their absolute difference is at most 2 breaths/min; report disagreements and exclusions, plus sensitivity against each annotator. This 2 breaths/min threshold is an analyst-selected eligibility rule, not a validated clinical criterion. It must never be used as a deployment-time quality feature.

A non-fitted baseline can be evaluated on the full source without inventing a train split. If any parameters, thresholds, calibrators or models are fitted, partition by original subject identity before windows and keep every session together. Derive the grouping key from the documented MIMIC-II source ID in Fix/header; fail admission if unavailable. Record IDs alone do not establish independent participants. Source-namespaced IDs must not create cross-dataset person joins. BIDMC and other MIMIC derivatives can overlap; avoid calling them independent test cohorts until documented linkage/exclusion proves independence.

Report participant-equal MAE as primary, with median error, RMSE, bias, 95th-percentile absolute error, per-participant results and monitoring coverage. Use participant-cluster bootstrap for confidence intervals, with a fixed seed and replicate count. Record-weighted metrics may be secondary. A repeated-measures agreement model must separate between-person and within-person variance; pooled window standard deviation alone does not account for clustering. If there are too few verified subjects, label uncertainty descriptive and do not report a nominal population CI.

Spectral prominence or autocorrelation peak strength is a quality score. It is not calibrated predictive uncertainty. Error-versus-coverage curves are exploratory unless a held-out-participant calibration and testing procedure is frozen. Retrospective reference-informed oracle selection must be labelled as an upper bound. Window-based causal processing at the end of a window incurs that window latency; whole-record zero-phase filtering cannot support real-time claims.

## Verification targets

Use explicit synthetic fixtures locally to check units, time ordering, missing-value handling, subject extraction, annotation conversion, download bounds, hashes, cache reuse and corruption rejection. These test software behavior only. Perform real acquisition/QC and benchmarks through Actions, preserve failed attempts, and archive outputs with exact inputs, execution receipts and environment versions. Independent review must distinguish technically passing pipelines from scientifically valid estimators.

## Source corrections and external evaluation

[CapnoBase](https://borealisdata.ca/api/datasets/:persistentId/?persistentId=doi:10.5683/SP2/NLB8IT) is current Dataverse V1.1, released 2025-11-18. Its 337 unrestricted metadata-listed objects include 42 MATLAB cases; full file-size sum is 133,323,425 bytes. It uses a custom download agreement, and its benchmark documentation explicitly excludes training/tuning. Keep it as a candidate external test, pending terms admission and participant/clock review.

[VitalDB](https://physionet.org/content/vitaldb/1.0.0/) is CC-BY 4.0 and has 6,388 surgical cases/6,090 subjects: split by subject ID. [MIMIC-IV waveforms](https://physionet.org/content/mimic4wdb/0.1.0/) and [MIMIC-III matched waveforms](https://physionet.org/content/mimic3wdb-matched/1.0/) are open ODbL modules; linked clinical records have separate access controls. [Barcelona SICU](https://physionet.org/content/barcelona-sicu-signals/1.0.0/) is open CC-BY 4.0, but removes patient identity, preventing verified patient-level splits. Its pressure numerics merge invasive and non-invasive origins. Do not treat recording count as independent people.

[Paediatric acoustic paper](https://www.mdpi.com/1424-8220/25/16/5093): six children; 91.16% concerns four sound classes, not EEG-defined sleep staging, despite a misleading comparison-table label. Data are available only on request. [ICU study PMID 42126775](https://pubmed.ncbi.nlm.nih.gov/42126775/) covers 35 adults with intended 24-hour recordings. Its [full text](https://link.springer.com/article/10.1007/s10877-026-01440-0) explicitly withholds identifiable recordings. HR limits of agreement are −33.6 to 37.7 bpm and RR −14.3 to 9.5 breaths/min; this motivates robust uncertainty/coverage evaluation. Neither study supplies an admitted open dataset.

## Remaining limits

This is a targeted reference-source census, not an exhaustive systematic review or a novelty assessment. No contactless estimator, paired sensor fusion, new biomarker, clinical prediction, sensor optimisation or prospective protocol is qualified by this evidence. Source admission, actual experiment execution, independent review, durable preservation and receiving remain separate gates.
