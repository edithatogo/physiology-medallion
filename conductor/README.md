# Research work programme

Start with [`readiness.json`](readiness.json). It is the only mutable record of
programme readiness. [`work-packages.json`](work-packages.json) declares scope,
dependencies, acceptance and bounded writing assignments. Historical attempts
remain immutable evidence; dashboards must derive current state from the register.

The first coherent delivery package is `WP-P0-FIRST-SLICE`: BIDMC version 1.0.0,
53 source records, participant grouping by the documented original subject
identifier, immutable source intake, typed waveform metadata and a frozen HR/RR
benchmark. This is a **clinical reference-only** pipeline. It cannot establish
radar, optical-remote or other contactless performance. Full source discovery
continues independently in `WP-P0-CENSUS`.

## Scientific and delivery states

Source implementation, execution, technical qualification, scientific
qualification, independent review, protected receipt and operation are separate
observations. A completed workflow changes only what its actual receipts support.
Keep unknown, failed, partial and held states visible. No manuscript, biometric
material, model weights, clinical claims or prospective recording becomes
publishable merely because code or an artifact exists.

Use one integrator and one writer per assigned path. Review agents are read-only.
Repair a compatible candidate on the same branch; split packages only for a
distinct receiving, ownership, permission or rollback boundary. Re-observe open
PRs, candidate and receiving head before integration. Do not bypass protections.

## Evidence and pipeline

The versioned stage graph is [`pipeline.json`](pipeline.json). It describes the
source-to-result process, including independent review and preservation branches;
it does not assert those stages executed. Every failed/unknown prerequisite must
retain a held or failed attempt instead of promoting the dependent capability.

The unmodified shared research envelope and verifier are in
[`../vendor/repository_standards/`](../vendor/repository_standards/).
Freeze protocol, source objects, participants/splits, parameters, pipeline and
environment before scientific execution. Compute the run ID from the definition;
give repeat execution a new attempt ID. Bind the real source commit externally
when known; never put a file's own digest inside that file.

All substantive research execution belongs in GitHub Actions. Local verification
uses explicitly synthetic metadata and software-contract cases. Such checks do
not establish source rights, scientific performance or clinical validity.

Regenerate the descriptive diagrams with the same installed environment:

```sh
python conductor/render_diagrams.py
python conductor/verify_infrastructure.py
```

The renderer delegates to the pinned shared generator, changes presentation to
top-down layout and records the stage-graph digest. It does not implement or run a
workflow. The domain ER diagram describes the recording schema's actual entity
references; adapters must additionally verify foreign keys, source-namespaced
identities, clocks and non-overlapping participant groups.

## Durable preservation

Prefer a canonical, source-eligible Hugging Face destination with exact revision,
path, original-byte SHA-256, expected-parent write and independent readback.
OIDC is preferred when configured; an existing authorized connector is another
credential route. A dataset card, local file or expiring Actions artifact is not
proof of preservation. Record an explicit hold when a permitted durable transfer
is unavailable, retain small eligible summaries/manifests in Git, and continue
independent work. Registry publication does not broaden the source licence.
