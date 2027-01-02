# Standards and source semantics

This consumer adopts the research-evidence interface from Repository Standards
at `6874349bd7089e488f40b107d9d3417fb01d1788`. The original code/schema/licence and
byte-level provenance are retained under `vendor/repository_standards/`.

## Applied boundaries

| Standard | Application here |
|---|---|
| [Work-package contract](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/docs/work-package-standard.md) | Coherent receiving unit, one integrator and one writer per path, single mutable Conductor readiness, fresh read-only review and protected integration. |
| [Research evidence](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/docs/research-experiment-evidence-standard.md) | Frozen definition, original attempts, separate scientific/publication status, exact input/output identities, editable diagrams and durable eligible source/result preservation. |
| [Scientific results](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/docs/scientific-result-contracts.md) | Execution, identification, prediction and causality remain distinct. Keep measurement, structural, parameter, simulation and numerical uncertainty separate. Economic information value requires an explicit decision/utility model. |
| [Scientific/native](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/docs/scientific-native.md) | Existing NumPy/SciPy numerical baseline, consumer-qualified interpreter and locks. Any future Rust replacement needs an independent oracle and its own installed-consumer/resource evidence. |
| [Dataset catalogue](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/docs/dataset-catalogue.md) | Reconcile canonical identities and immutable revisions. Metadata visibility is not acquisition, analysis or publication permission. Unity Catalog is optional. |
| [Publication profile](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/docs/research-publication-profile.md) | Generate data-derived tables and views from canonical inputs and actual results. Keep review artifacts, accepted results and released outputs distinct. Preserve claim-to-result lineage. |
| [FAIR software](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/docs/fair-research-software-standard.md) | Opt-in advisory assessment; no new mandatory score or release gate. |
| [Neurosymbolic standard](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/docs/neurosymbolic-standard.md) | No new model/graph engine for the initial deterministic pipeline. Future named tasks must compare suitable simpler alternatives and keep assertions, proposals and conclusions distinct. |

The inspected default-branch tree did not contain a standalone
`RS-MEDALLION-PROFILES` document. Its historical revision-3 description is not
claimed as a retrieved/received central source. The verified evidence standard
does specify Bronze source bytes, Silver qualified transformations and Gold
analytical outputs. The current task independently requires proportionate storage:
immutable native objects and Parquet/manifests first, with transactional or graph
infrastructure added only after a demonstrated requirement.

## Domain schema

[`recording.schema.json`](../schemas/recording.schema.json) defines metadata
beside waveform objects and Silver tables. It preserves dataset/version/source
role, participant and grouping identity, session/recording, sensors, channel
measurement semantics, origin, units and native sampling, clocks and timing
uncertainty, genuine pairing, missing intervals, source objects, transformations
and a source-specific rights reference.

Participant and group identifiers must be namespaced by source. BIDMC groups use
the documented original MIMIC-II subject identifier, for example
`physionet:bidmc:subject:s01182`. A BIDMC record number is not silently promoted
to a unique person. The adapter must verify cross-field namespace and foreign-key
relationships; JSON Schema shape alone cannot establish the true linkage.

RESP is a respiratory-impedance effort surrogate. It is not airflow, tidal
volume or gas exchange. Contact PPG is an optical surrogate of peripheral
pulsatile blood volume, not a direct flow measurement or ECG. ECG represents
electrical cardiac activity. Breath-event
annotations are manually annotated; rates calculated from them are derived.
Instrument-provided numeric rates retain their source semantics and cannot be
treated as independently adjudicated events.
Silver labels these as `instrument_estimated`, distinguishing their known device
origin from measured waveforms and from models fitted by this programme. The
release does not specify their algorithm family or whether it is deterministic.

Native timestamps and clock domains are retained. Unknown synchronisation
uncertainty is `null` with an explicit unknown disposition, never zero. An applied
offset of zero means no correction was applied; it does not establish accurate
inter-sensor alignment. A shared file/time column establishes a declared source
timebase, while instrument latency and absolute timing uncertainty can remain
unknown. Missing intervals are explicit.

Observed, derived, annotated, estimated and simulated values are separate origins.
The schema prevents synthetic source records from labelling their channels as
observed. Generated channels remain generated even if a waveform looks plausible.
Unrelated datasets cannot be joined as a simultaneous participant recording.

## Initial scope and preservation

BIDMC version 1.0.0 is the initial clinical reference-only source, with 53 declared
records. Observed acquisition counts belong in the run receipts and readiness
register. No contactless performance, clinical alarm validity, paediatric or
neonatal validity, biomarker qualification or model efficacy follows from this
slice. Full census and source-specific admission remain ongoing.

The estate registry was observed at
[`15be17e7d05ef184cc0b2078bfae29dbdca3f8f6`](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/tree/15be17e7d05ef184cc0b2078bfae29dbdca3f8f6).
No suitable physiology archive was identified by the registry and complete public
Hub metadata inspection. A new canonical destination, if created, must preserve
eligible bytes and source rights; an OIDC configuration for the separate registry
does not confer publishing authority here. Use immutable revisions, expected
parents and verified readback; keep preservation held until actual receipts exist.
## Manual agent setup preview

The [`agent-fleet-caller.yml`](../.github/workflows/agent-fleet-caller.yml) workflow runs on `workflow_dispatch` in the default branch. Both modes (`setup-preview` and `docs-repair-preview`) fix `dry_run: true`, disable automatic wakeups, and disable mutation publication. The setup-preview mode requests `contents: write` and `pull-requests: write` interface permissions despite the dry-run flag; the docs-repair-preview mode similarly requests `contents: write` plus `issues: read` and `pull-requests: read`. No `GH_PAT` is passed to either mode.

The canonical execution/qualification record is `infrastructure.agent_setup_preview` in [`../conductor/readiness.json`](../conductor/readiness.json). This preview does not establish scientific qualification or independently accepted repairs. Current status is supported only by the record in readiness.json.
