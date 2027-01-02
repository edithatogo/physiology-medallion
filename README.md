# Physiological medallion research

[![fair-software.eu](https://img.shields.io/badge/fair--software.eu-%E2%97%8F%20%20%E2%97%8F%20%20%E2%97%8F%20%20%E2%97%8F%20%20%E2%97%8B-yellow)](https://fair-software.eu)

A public-data research programme for physiological measurement, contactless
sensing and carefully qualified clinical translation. **Research only.**

The repository preserves original eligible data, harmonises measured quantities
without inventing relationships, and executes frozen research definitions in
GitHub Actions. The working Git repository uses SHA-1 for current estate tooling
compatibility. Data objects and research definitions retain SHA-256 identities.
Code is Apache-2.0; each dataset retains its own source licence.

## Current scope

The [source catalogue](catalogue/sources.json) and
[single readiness register](conductor/readiness.json) are authoritative.
The catalogue includes open, conditional, restricted and unavailable sources;
being listed does not grant acquisition or analysis admission.

The first executed package is designed around BIDMC 1.0.0: source-native ECG,
PPG, impedance respiration, monitor numerics and two manual breath annotations.
It is a **clinical reference-only benchmark** and cannot establish contactless
performance. The separate CORA120 1.3 intake verifies original objects and their
MATLAB fields before any contactless analytical admission. A voluntary breath
hold in a healthy adult is not labelled as a clinical apnoea event.

Implementation, execution, technical qualification, scientific qualification,
independent review, protected receiving and operational use are distinct states.
Read the register and exact attempt receipts for observed status; this README
does not certify an experiment or a clinical capability.

## Structure

| Location | Responsibility |
|---|---|
| `catalogue/` | Source metadata, primary evidence, rights and separate admission stages |
| `experiments/bidmc-rates-v1/` | Frozen protocol, exact source inputs, admission and parameters |
| `src/physiology_medallion/` | Bounded acquisition, native-time readers and numerical pipeline |
| `schemas/` | Typed recording semantics, clocks, origins, pairing and lineage |
| `conductor/` | Work packages, dependencies and the single readiness register |
| `vendor/repository_standards/` | Unmodified pinned shared research envelope and verifier |
| `docs/` | Source review, standards reconciliation and editable pipeline/domain diagrams |
| `scripts/` | Deterministic catalogue validation, site generation and metadata discovery |

Bronze preserves original bytes and source documents. Silver uses immutable
Parquet plus source-specific typed manifests, preserving native sampling and
unknown clock uncertainty. Gold contains task-specific windows, measurements
and participant-grouped estimates of error. Platinum remains held until a
capability has its own reviewed evidence and scope contract.

NumPy, SciPy and Arrow are reused. The first slice does not require a database
server, transactional lakehouse, model inference service or numerical rewrite.
The static research site is generated directly from canonical JSON and actual
results, with no manually maintained numerical summaries.

## Reproduce software checks

Use Python 3.12.16 in an isolated environment:

```sh
python -m venv .venv
.venv/bin/python -m pip install --require-hashes --only-binary=:all: -r requirements.lock
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python conductor/verify_infrastructure.py
.venv/bin/python scripts/validate_catalogue.py
.venv/bin/python scripts/build_site.py --output site
```

These checks use synthetic software fixtures. They do not establish scientific
performance. All substantive research acquisition and analysis runs in the
[research workflow](.github/workflows/research.yml), on a pinned source commit
with a hash-locked environment. Reruns create separate attempts. Original source
objects in the cache are rehashed before use. Failed attempts remain visible.

GitHub Actions artifacts expire and do not establish durable preservation.
Eligible original objects and results require an immutable archive revision,
original-byte digest verification and a recorded receiving receipt. Until that
receipt exists, the preservation gate remains held.

## Interpretation and next gates

See the [frozen reference protocol](experiments/bidmc-rates-v1/protocol.md),
[source census](docs/source-census.md), [standards](docs/standards.md) and
[programme](conductor/work-packages.json). Rate comparisons distinguish electrical
activity, peripheral pulse and respiratory effort. Monitor numerics are not
independent ground truth. Participant identity is taken from source subject
metadata before windows are generated; unrelated datasets are never joined by
record number. More complex models require genuinely untouched participant and
external evaluation data, meaningful conventional comparators and calibrated
uncertainty before promotion.

The initial catalogue is a documented, bounded search, not a completed systematic
review. Scheduled metadata discovery can propose candidates or flag changed
source editions. It cannot admit them, alter historical rights or start training.
Publications, prospective ICU recording and clinical deployment have separate
scientific, institutional and regulatory gates.
