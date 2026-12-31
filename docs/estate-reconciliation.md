# Physiological platform standards reconciliation

Observed 30 December 2026 (Australia/Brisbane). This is read-only source reconciliation, not implementation acceptance, data admission, scientific qualification, or an estate write.

## Verified baseline

- Repository Standards: `edithatogo/repository-standards`, public and active, default branch `main`, observed head `6874349bd7089e488f40b107d9d3417fb01d1788`. The branch endpoint reported protected. The complete Git tree contained 2,965 entries and `truncated: false`. Individual current settings and consumer protections must still be re-observed by the integrating agent.
- Dataset Estate Registry: public, ungated, card licence `cc0-1.0`, commit `15be17e7d05ef184cc0b2078bfae29dbdca3f8f6`. Its `catalog.json` contains 110 dataset records and has a generated timestamp of 26 December 2026. No record matched the nine text stems `physiol`, `radar`, `mmwave`, `contactless`, `vital`, `neocam`, `rppg`, `sleep`, or `waveform`. This bounded metadata inspection does not prove that no physiological dataset exists elsewhere in the estate.
- GitHub and Hugging Face connectors provided the source reads. Local `gh auth status` reported no authenticated hosts. A Git mirror read failed TLS certificate validation; verification was not disabled and the connector was used instead.

Pinned sources: [Repository Standards](https://github.com/edithatogo/repository-standards/tree/6874349bd7089e488f40b107d9d3417fb01d1788) and [dataset registry](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/tree/15be17e7d05ef184cc0b2078bfae29dbdca3f8f6). `source-index.json` contains exact file/blob references, local SHA-256 and whether each local snapshot equals its Git blob; the Voiage README is a bounded excerpt. Snapshot source files are evidence for the integrator and need not be copied wholesale into a public consumer repository.

## Required integration decisions

| Area | Verified requirement and application |
|---|---|
| Ownership | Inspect the chosen consumer's actual head, AGENTS, Conductor, open PRs and overlapping paths. Use one coherent package, one integrator and one writer for each path. Reviewers remain read-only. Active, review and held packages reserve paths. Existing Conductor readiness remains the sole mutable milestone authority. |
| Research evidence | Reuse the central research envelope and verifier at the exact pin. Freeze protocol, eligibility, inputs, participant split, seed, parameters, source code, executable stages and environment before scientific execution. Run ID is SHA-256 of canonical JSON definition; a changed definition produces a new ID and repeat execution a separate attempt. |
| Results | Keep execution, convergence, identification, prediction and causal assumptions distinct. Separate measurement, structural, parameter, simulation and numerical uncertainty. Do not infer scientific or clinical validity from successful tests. Apply only relevant invariants; generic game-specific result fields are not a new physiology schema. |
| Durable preservation | Hugging Face is the default for eligible inputs and outputs. Reuse existing canonical objects by immutable revision and original-byte digest. Preserve source rights, source edition, per-file identity, expected parent and independent readback receipt. Transient CI artifacts alone do not complete preservation. Explicit holds are valid when rights/access/storage prevent a transfer. |
| Dataset catalogue | Existing discovery reconciles public Hub identities and GitHub candidate files. It does not establish source rights, actual data payload presence or scientific eligibility. Registry additions belong to the existing reviewed metadata publisher. |
| FAIR software | Opt-in and advisory. Missing declaration means disabled. An automated score is neither scientific qualification nor a release gate. If opted in, retain separate hosted checker, ARDC assessment, rights, citation and reproducibility evidence. |
| Native implementations | Reuse the consumer-qualified interpreter and existing numerical libraries. A new or replacement native candidate needs build, numerical, installed-consumer, resource and applicable security evidence. No central policy automatically qualifies a runtime or forces a new Rust rewrite of an adequate pipeline. |
| Publication | Generate outputs from canonical manifests and accepted result records. Keep current Astro documentation; Typst is the candidate for suitable academic outputs. Native Typst HTML remains optional pending relevant parity. PR review artifacts do not authorize publication or rerun experiments. Retain claim-to-attempt-to-output lineage. |
| Neurosymbolic methods | Optional at a named domain boundary. Compare rule-only, learned-only and hybrid alternatives if used. Keep source assertions, model proposals and derived conclusions distinct; graph reachability is not causal inference. No LLM/database infrastructure is required for deterministic physiology processing. |
| Protection and receiving | Do not push the default branch, bypass required checks, or create human-review dependencies absent from existing policy. Exact-candidate tests, fresh independent review, ordinary protected integration and receiving evidence are separate from source implementation. |

## Medallion status

The current default-branch tree has no filename containing `medallion`, and code searches for `medallion`, `Iceberg` and `medallion-profiles` did not locate a standalone RS-MEDALLION-PROFILES document. The related issue/PR searches did not resolve one. Therefore the remembered revision-3 medallion rubric is **not verified as received central source** in this observation. Do not cite it as a retrieved normative file or claim central rollout.

The verified research-evidence standard nevertheless explicitly requires Bronze source bytes, Silver qualified derived tables/transformation manifests, Gold approved analytical results, immutable Hub preservation and source-specific rights. The user's current task independently supplies the proportionate storage and serving rules: immutable native objects plus Arrow/Parquet/manifests first; Iceberg only for an evidenced transactional need; graphs/vector/LLM only for an evaluated task. These can be implemented as the current package's explicit design choices while the missing central rubric is reconciled separately.

## Concrete reuse points

1. [Research envelope schema](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/schemas/research-evidence-run.schema.json), [verifier and diagram renderer](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/scripts/research_evidence.py), and [evidence standard](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/docs/research-experiment-evidence-standard.md). The standard requires editable BPMN 2.0 XML with DI geometry, Mermaid flowchart and an ER description; missing/not-applicable references need reasons. Structural validation does not authenticate provenance or establish clinical validity.
2. [Dataset catalogue](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/docs/dataset-catalogue.md) and [scheduled read-only workflow](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/.github/workflows/dataset-catalogue.yml). The existing Unity Catalog 0.8.0 pilot is an optional single-operator local read test, not production multiuser infrastructure or an admission service. Its daily run retains metadata for 14 days, which does not satisfy durable waveform preservation.
3. [Registry OIDC publisher](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/.github/workflows/huggingface-registry.yml). It is scoped to the registry and three reviewed metadata paths. Its documented trust does not authorize an unrelated consumer's waveform publishing. The consumer needs its own authorized destination and verified transfer evidence.
4. [Continuous publication profile](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/docs/research-publication-profile.md) and [canary workflow](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/.github/workflows/continuous-publication-canary.yml). Reuse builders/projections after consumer qualification; do not add a separate hand-maintained dashboard ledger.
5. [Work-package contract](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/docs/work-package-standard.md). The offline resolver supports bounded conflict/context/evidence checks but explicitly grants no source, writer, scientific or remote-state authority.

## Related providers and boundaries

| Provider | Observed main | Reusable capability and limit |
|---|---|---|
| [SearchRight](https://github.com/edithatogo/searchright/tree/631703abf3313c4bd2608c3c67fe0c90942dfc64) | `631703abf3313c4bd2608c3c67fe0c90942dfc64` | Rust-core systematic-search planning, provider observations, conservative deduplication, canonical CSL-JSON with versioned sidecars, update lineage and export receipts. README explicitly calls it technical alpha and says a complete live multisource search-to-consumer workflow is not established. Reuse contracts and record actual source queries; do not claim live SearchRight execution from connector research. |
| [Voiage](https://github.com/edithatogo/voiage/tree/cbe2af5bf092d0a2e03dba7b49dcdce0bb7d3c58) | `cbe2af5bf092d0a2e03dba7b49dcdce0bb7d3c58` | Owns generic decision uncertainty and EVPI/EVPPI/EVSI/ENBS. Python orchestration, selected Rust kernels, Polars/Arrow interchange. Consumer qualification and a defined decision/utility model are required. Accuracy scores are not economic utility. |
| [Kairos](https://github.com/edithatogo/kairos/tree/a022f0be7380025b53a5f35933aa944ebfd11a76) | `a022f0be7380025b53a5f35933aa944ebfd11a76` | Owns Rust simulation time/events/state/resources/RNG and replay. Domain physiology models remain with the application. Alpha capability status; no host-language replacement simulation core. Sensor simulation alone does not establish a validated physiological digital twin. |

Provider metadata and README reads are source observations only. No provider build, live search, economic analysis or simulation was executed in this workstream.

## Minimum first-slice receiving checklist

1. Freeze one small eligible dataset edition and exact source objects after rights/privacy review; record source-native versus author-processed bytes and reference measurement semantics.
2. Use a typed source-specific adapter and preserve participant/session keys, timing, quality and missingness. Keep unpaired sources unjoined.
3. Freeze the initial task, participant grouping, preprocessing, endpoints and declared comparison before Actions analysis; identify the pipeline as reference-only if it contains no contactless signal.
4. Execute meaningful synthetic/contract and numerical-reference tests separately from the actual research run. Preserve the original Actions run/job/attempt, environment and terminal result.
5. Build the existing central evidence envelope, generated diagrams, QC and outputs; retain failed/held attempts. Keep source code identity separate from generated evidence identity to avoid self-hashes.
6. Verify eligible Bronze/Silver/Gold objects at the canonical immutable destination, or leave preservation explicitly held. A passing test or dataset card does not close that gate.
7. Obtain independent read-only methodological and implementation review, repair on the same candidate branch, run ordinary receiving CI, and update the single Conductor readiness record only to the state supported by evidence.

## Remaining uncertainties

- Consumer repository choice, current consumer AGENTS/open-PR ownership and its actual writer reservations are root-owned work and were not changed here.
- The standalone revision-3 medallion policy remains unlocated; its receipt cannot be asserted.
- New consumer Hub publisher authorization, destination identity and source-specific transfer rights are not established by the central registry's publisher.
- The standards documentation contains differing Python candidate/tooling references (3.15.1, 3.15.2 and one 3.15.3 sentence). Use the selected consumer's explicitly qualified runtime and actual lock; do not bulk upgrade from those prose references.
- No experiment, clinical validity, received consumer integration, production schedule or actual preserved physiology bytes is established by this read-only reconciliation.
