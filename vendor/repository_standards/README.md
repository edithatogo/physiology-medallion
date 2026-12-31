# Pinned Repository Standards evidence interface

These files are unmodified copies from `edithatogo/repository-standards` commit
`6874349bd7089e488f40b107d9d3417fb01d1788`. Exact paths, source blob identities,
SHA-256 and byte counts are recorded in [`provenance.json`](provenance.json).
The original [Apache-2.0 licence](LICENSE) accompanies the copies.

- `scripts/research_evidence.py`: common offline envelope verifier, local-artifact
  identity checker and descriptive non-executable diagram generator.
- `schemas/research-evidence-run.schema.json`: the unchanged common experiment
  envelope. It already accepts 40- or 64-character hexadecimal source revisions.

This consumer uses Python 3.12.16 and `fastjsonschema` from its own pinned
environment. Source identity is separate from consumer execution qualification.
The script resolves its schema relative to this directory; preserve that layout.
Use it directly or import it through the bounded consumer integration:

```sh
python vendor/repository_standards/scripts/research_evidence.py verify RUN.json
```

Verification checks structure and supplied identities. It does not authenticate
the producing runner, verify external source rights, establish durable retention,
award scientific validity or authorize publication. Read the upstream
[research evidence standard](https://github.com/edithatogo/repository-standards/blob/6874349bd7089e488f40b107d9d3417fb01d1788/docs/research-experiment-evidence-standard.md).
