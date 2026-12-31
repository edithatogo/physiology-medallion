# CORA120 original intake: source and task-gate review

**Decision: implement the frozen contactless rate baseline next, with execution gated on per-record timing and reference QC. No measurement capability is scientifically qualified by this intake.**

Reviewed original [Actions run 52740064312](https://github.com/edithatogo/physiology-medallion/actions/runs/52740064312), attempt 1, source commit `36c643f254608abc9daac1ea901b36a2dc9e5916` and its six metadata JSONs. The artifact ZIP was independently rehashed and matches `ee12a96d7a624502a5c9ab993c3845b6e656d293a87b1788d3b5192d33304303`. No signal arrays were opened and no physiological analysis was performed locally.

## What the original evidence establishes

The receipt binds **98 objects / 32,448,215 native bytes** to expected source checksums. The frozen definition digest and metadata/manifest bindings reconcile. All source objects are unrestricted in the preserved CORA **v1.3** metadata; its explicit licence is **CC0-1.0**. The README licence field is an unfinished template, so the versioned repository licence remains the rights evidence. The workbook uses the uploaded XLSX representation, not the default converted TSV.

There are **48 radar/reference pairs across 24 participants and two scenarios**, with **96 MAT inspections and zero reported inspection issues**. Every radar VitalSig has 40,000 samples at declared 333.3333333333333 Hz; ECG leads have 60,000 at 500 Hz and pleth 7,200 at 60 Hz. These are metadata findings, not waveform-quality or accuracy results. The inspected implementation checks required variables, positive sampling scalars, radar time/value counts and period consistency. Its full waveform/clock reader was not called by the intake CLI.

## Findings requiring explicit handling

1. **Reference extent differs:** `VS24/VS24_Resting_Mindray.mat` contains 30,600 respiration samples; the other 47 contain 30,720, all declaring 256 Hz. Do not stretch the short vector to 120 seconds, assume a missing tail, or discard its otherwise eligible ECG task. Determine whether this reflects truncation, gaps or sampling-metadata disagreement in the next Actions QC pass.
2. **Author correlation field is defective:** [TechValidation.m](https://github.com/Rc-W024/VS_DATASET/blob/main/TechValidation.m), verified against frozen blob `c3a62d384570e9b582f275dd78790f12c2db88de`, stores a lag in `results.maxCorr`. Do not use that field as correlation or signal-quality evidence. The script was read, never executed.
3. **Timing remains unqualified:** the [primary publication](https://pmc.ncbi.nlm.nih.gov/articles/PMC13184033/) reports NTP residual deviations before author alignment. Its retrospective cross-correlation and 2 kHz resampling do not establish independent timing accuracy. Preserve source-applied corrections separately from new transformations; do not optimise test-window alignment against the target.
4. **References need task contracts:** ECG supports an electrical heart-rate reference after detector/QC qualification. Impedance supports respiratory effort-rate, not airflow or gas exchange. Pleth is peripheral pulse. The 120-element monitor HR/RR fields have unverified update/averaging latency. `BPM` denotes mean blood pressure in this source, and cuff fields are scalar measurements.

## Required next gates

- Reconcile MeasurementInfo identity/timestamps with filenames; keep both scenarios from each participant in the same split before windowing.
- In Actions, inspect actual radar time values, gaps, duplicates, jitter and origin; preserve derived reference clocks and unknown interdevice timing. Establish usable common support per task, including the short respiratory reference.
- Freeze reference-only QC and ECG lead/event-selection rules. No lead, window or lag selection may use radar prediction error.
- Freeze a proportionate **Resting-only primary HR / respiratory effort-rate** benchmark: fixed windows, conventional estimators, explicit abstention and reference-validity denominators, participant-level uncertainty, and negative controls. Treat breath-hold recordings as a separate secondary challenge.
- Publish the per-record/task eligibility table and timing-sensitivity results. Any assumed offset range is a sensitivity scenario, not a measured bound.
- Preserve inputs/results durably, then obtain independent numerical/method review and receiving CI. The original attempt still records benchmark held, publication not admitted and durable preservation not received.

This supports the next implementation step. It does not establish clinical validity, sensor-frequency superiority, event timing, clinical apnoea detection or a qualified contactless estimator.
