# Primary-source evidence extension

Assessed on 30 December 2026 (Australia/Brisbane). This directory contains a
bounded, independently researched extension to the initial physiological census:
12 additional sources, 40 targeted web queries, source-specific rights and
scientific eligibility notes, native public metadata/terms, and SHA-256 receipts.
It is complementary to the SearchRight consumer in the parent directory. It is
not a completed systematic review, a physiological experiment, or an authoritative
readiness register. The receiving integrator owns catalogue admission and status.

## Findings that affect implementation

| Source | Verified disposition | Appropriate next research scope |
|---|---|---|
| CEBS | PhysioNet ODC-BY-1.0; 20 volunteers, 60 ECG/effort/SCG records | Mechanical/electrical timing and reliability; group repeated phases |
| PICS | PhysioNet ODC-BY-1.0; 10 preterm infants | Neonatal reference-only signal research; selected room-air cohort |
| PSG-IPA | CC-BY-4.0; 20 PSG recordings with multiple scorers | Reference uncertainty and effort/flow events; resolve subject identity |
| PEEP/occlusion | CC-BY-4.0; 80 experimental participants | Respiratory observation models; laboratory perturbations |
| Smart Mattress Cover | CC-BY-4.0; exact 308,317,564-byte archive manifest | Bed-based sensor reliability after intake and reference-semantic QC |
| MobiVital | CC-BY-4.0; exact handheld/tripod archive manifests | UWB respiration and platform-motion robustness |
| Intel Wi-Fi CSI | CC-BY-4.0; ten CSV object manifests | Presence research; quantitative rate reference not established |
| BCG breath-hold release | CC-BY-4.0; exact objects unresolved | ECG/BCG research; manoeuvres are not clinical apnoea |
| PURE and iBVP | Request/EULA access restrictions | Metadata only until authorised access and terms review |
| SCAMPS | R-UDA noncommercial computational research | Synthetic research only; trained Results have commercial restrictions |
| Carlson bed BCG | Primary article verified; data terms unresolved | Metadata only; Finapres-derived quantities retain derived semantics |

These summaries are generated assessments of the primary URLs and evidence
records in `additional-sources.json`. Every analytical/publication status remains
`not_admitted`. Primary repository licence labels alone do not establish privacy,
model-weight publication, actual file integrity, or task qualification.

## OMuSense release boundary

The specified current Zenodo record declares CC-BY-4.0 and one archive of
120,365,332 bytes, with reported MD5 `95b0019a23ca43052ab71b9be091e35e`.
The archive has not been acquired by this work package. Its internal inventory
has not been verified. The pinned author loader describes processed radar,
colour-depth averages, derived CHROM rPPG and protocol-timer CSVs. Expected CSV
headers are documentation evidence, not an observed archive schema.

No independent measured ECG, contact PPG, airflow or SpO2 reference has been
established. Rate-accuracy, clinical apnoea/desaturation, and diagnostic ECG
reconstruction endpoints remain unsupported. A defensible next slice is archive
inventory followed by paired timing/QC or participant-separated protocol
classification. Include a time/order-only baseline, exclude protocol/filename
predictors, and account for firmware/filter latency. Agreement between processed
sensors does not establish either sensor's accuracy.

`omusense-source-contract-evidence.json` pins author code commit
`e5f8959b637e3930beb131bd49e0e7f4b2f57099` and file hashes without vendoring code.
The author repository contains no reviewed code licence. The latest journal
edition, DOI `10.1109/JIOT.2026.3720896`, explicitly excludes raw RGB imagery.
The reported synchronisation tolerance is a source claim, not independently
measured uncertainty or physiological measurement accuracy.

## Contents and validation

`catalogue-reconciliation.json` recommends evidence updates for OMuSense,
age-balanced radar, Figshare radar, ICU video, VITALSENSE cohort boundaries and
BIDMC identity/timing. It does not modify the canonical catalogue.
`systematic-search-log.json` records executed targeted queries, limitations and
unresolved leads. It does not claim SearchRight execution by this reviewer.
`retrieval-receipts.json` preserves successes and failures, original URLs,
byte counts and SHA-256. Source code is represented only by identities; full
scholarly articles, physiological arrays and identifiable images are absent.

Run the metadata schema, scope, evidence-path and hash verification with:

```sh
python -m pip install --require-hashes -r discovery/primary-evidence/requirements.lock
python discovery/primary-evidence/validate.py
```

The validator reuses `fastjsonschema==2.21.2` with the exact SHA-256 pins from
the initial medallion slice and a compatible JSON Schema Draft 7 contract. It performs no
network requests or physiological calculations. Its receipt is software/metadata
evidence only. It cannot qualify clinical claims, source authenticity, participant
consent, waveform timing, or scientific accuracy. Durable Hub preservation,
receiving CI and protected integration remain integrating-work-package gates.

Native licence/README files retain their original bytes and attribution.
Repository licence metadata is preserved per source and must not be replaced by
the platform's code licence. Cite source authors and version DOIs when using data.
