# Research archive receiving: explicit public-release hold

Assessment date: 30 December 2026. Baseline:
`b4b9dce9a770d6c58e1376cd503f6fd2a2b5525f`. This document records a scoped review;
`conductor/readiness.json` remains the programme's readiness authority.

## Observed eligibility

| Source | Evidence-supported source-copying disposition | Full research-attempt ZIP |
|---|---|---|
| BIDMC 1.0.0 | The source-specific [admission](../../experiments/bidmc-rates-v1/admission.json) permits original copies with attribution and original LICENSE. The [PhysioNet copying policy](https://archive.physionet.org/copying.shtml#data) also requires renamed derivative files and source/modification notices, retaining prior notices. | Canonical publication is `not_admitted`. The task admission reserves research-output publication for independent review. A complete ZIP may include source bytes, Silver transformations, Gold results and participant metadata; source copying permission does not establish permission to release this whole bundle. |
| CORA VITALSENSE 1.3 | The pinned [primary metadata](../../catalogue/cora120-primary-metadata-1.3.json) records CC0-1.0 and unrestricted source objects. Copyright permission for source copying is supported. [CC0 limitations](https://creativecommons.org/publicdomain/zero/1.0/legalcode.en) leave rights of other persons and necessary consents unresolved. | Canonical publication is `not_admitted`; source-specific privacy review remains open. Original radar attempt receipts also record `publication_status: not_admitted`. No archive-level admission is inferred from format inspection success. |

Neither full attempt archive is publicly released by this change. It does not
create a new publication override or infer review completion. An exact archive
disposition must be reviewed against canonical source gates, original attempt
evidence, privacy, included derived material and applicable attribution/notices.
Scientific-result qualification, source-preservation eligibility and platform
immutability must remain separately reported.

## Implemented verification boundary

The stdlib-only receiver reuses existing research manifests and the established
GitHub CLI authentication route. A manual run on trusted `main` binds the source
workflow, repository, run, attempt, artifact ID/name, original API SHA-256 and
archive size. The checked-out source revision matches the run API's `head_sha`.
CORA additionally records the original receipt's triggering merge revision; it
need not equal the PR head and its merge parentage is not independently verified.
BIDMC's original context does not record that trigger revision, so it remains
unknown. Current PR objects embedded in old run API responses can reflect later
PR heads; they are not substituted for the historical run head. Failed attempts
are not converted to successes.

The original Actions ZIP is downloaded without extraction or repacking. Its
members are streamed only for byte hashes, with limits of 1 GiB compressed,
3 GiB expanded, 128 MiB per member and 4,096 members. Traversal, duplicate or
ambiguous names, links, encryption, unsupported compression, missing declared
members and mismatched hashes are rejected. No waveform parser, physiological
estimator, source fetch, model or numerical analysis is invoked.

BIDMC verification checks the original artifact inventory, separate control
receipt hashes, definition/attempt bindings, frozen source manifest, acquired
source hashes and the supported post-inventory site files. Missing hidden frozen
files are integrity failures; they are not recreated. CORA verification checks
its frozen definition, exact source-manifest/primary-metadata hashes, acquisition
journal and intake receipt, including both original source-name copies and the
SHA-256 object store, against native MD5 and computed SHA-256. CORA has no general
artifact inventory; its documented control files and source-object members are
handled explicitly, and unexplained extras are rejected. External code references
in frozen implementation manifests remain bound to the source Git revision;
this receiver does not claim to re-run the shared scientific envelope validator.

The receiver writes a metadata-only verification receipt and API snapshots. The
workflow transfers only those JSON files for review. It grants `contents: read`
and, for receiving, `actions: read`. There is no publishing job, contents-write
grant, release creation, external compute, OIDC change or new credential. Original
archives remain transient in this job. Successful verification does not establish
durable preservation, public-archive admission or scientific qualification.

## Later eligible release sequence

Once an exact archival disposition is reviewed and all applicable canonical
gates are admitted, a separately reviewed publishing job may reuse the existing
census release route with only `contents: write` and `actions: read` in that job.
It must refuse an existing run/attempt tag or asset and retain the original ZIP
bytes. Prepare all archive/checksum/prepublication-receipt assets first; create a
unique draft; attach and independently verify every asset; publish last. Record
postpublication readback separately instead of attempting to append an asset to
an immutable release. Do not silently replace or amend a partial prior release.

[GitHub's immutable-release guidance](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases)
requires draft, then assets, then publication. [Enabling immutability](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/establish-provenance-and-integrity/prevent-release-changes)
affects future releases only. The observed existing census release reported
`immutable: false`. Non-expiring release retention with verified byte identity
must not be described as platform-enforced immutability or canonical Hugging Face
receiving. This change neither enables immutability nor alters the census workflow.

## Verification scope

Local tests use only explicit synthetic ZIP/API fixtures. They establish the
receiver's software contracts and refusal behaviour, not real archive completeness,
source eligibility or scientific performance. Actual archives may be checked only
by the authorised Actions workflow. Original attempt evidence is never rewritten.
