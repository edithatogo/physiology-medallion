# Public metadata publication

The `Public metadata Pages` workflow builds the existing catalogue and readiness
dashboard with `scripts/build_site.py`. It does not run research, download source
data or accept experiment-result artifacts.

## Publication boundary

The generator runs without its optional `--results` argument. The workflow admits
exactly these four generated files before adding its build receipt:

| File | Authoritative input or role |
|---|---|
| `index.html` | Generated presentation of catalogue and readiness metadata |
| `sources.json` | Exact copy of `catalogue/sources.json` |
| `readiness.json` | Exact copy of `conductor/readiness.json` |
| `build-manifest.json` | Generator and input hashes, plus the generated HTML hash |
| `publication-receipt.json` | Workflow execution identity and hashes of the four files above |

The boundary check rejects extra files or directories, links, changed metadata
copies, unexpected generator inputs and digest mismatches. The generator input
set must contain only the catalogue, readiness register and generator itself.
The existing missing-results notice must remain visible. No participant table,
native waveform, video, image, acoustic recording, model weight or benchmark
artifact is an input to this publication workflow. Source-level participant
counts already described in the catalogue are dataset metadata.

The existing catalogue validator runs before generation. This check does not
replace privacy review of future catalogue changes: canonical public metadata
must remain suitable for publication through the normal protected review route.

Source admissions and failed, held or unassessed research states are rendered
from the canonical records. The workflow does not rewrite those records or
promote readiness after a successful build or deployment. Missing benchmark
results remain missing; they do not become a successful result. The public
readiness snapshot can therefore lag newer attempts until reviewed evidence
updates the register.

Publishing actual aggregate research results later requires a separate reviewed
change with an exact eligible input receipt, source and derived-result rights,
privacy disposition, original run and artifact identity, independent result
review and immutable result hashes. Merely supplying `--results`, copying a
research job's `site/` directory or reusing an Actions artifact is not an approved
extension of this workflow.

## Events and trust

Pull requests targeting `main` build and validate a preview artifact only. The
checkout is the exact event SHA, including GitHub's merge revision for a pull
request. The build receipt records the checked-out revision, event reference,
separate PR head and base revisions, workflow run and attempt, Python version,
environment-input hashes and generated-file hashes. It is evidence of a build;
it does not claim deployment or scientific qualification.

A separate deployment job requires the successful build from the same run.
Deployment is restricted to the canonical
`edithatogo/physiology-medallion` repository, `refs/heads/main`, and either a push
or manual dispatch. Pull-request and other-branch runs do not deploy. The build
has only `contents: read`; only the deployment job receives `pages: write` and
`id-token: write`, and it targets the `github-pages` environment. Checkout does
not persist credentials. There are no external credentials or user-supplied
artifact inputs.

The workflow uses the existing exact Python version in `.python-version` and
installs `requirements.lock` with required package hashes and binary wheels.
The boundary check confirms the running Python version matches the version file.
There are no new site, graph, JavaScript or dependency-lock requirements.

Runs on the same ref are serialized without cancelling an in-progress run.
A failed build cannot enter deployment. Build or deployment failures remain
visible in the Actions run; a failed new deployment is not evidence that the
previously published site represents the new revision.

## Enablement and receiving

This candidate does not configure or enable Pages. After independent review,
receiving CI and ordinary protected integration, the repository owner must:

1. Select GitHub Actions as the Pages publishing source.
2. Restrict the `github-pages` environment to the protected `main` branch,
   preserving any existing required environment review.
3. Run this workflow from `main` and inspect the deployment job and returned
   page URL.
4. Read back the public `publication-receipt.json` and compare its run identity
   and file hashes with that exact Actions build before recording operation.

If Pages is not configured when a trusted-main run reaches deployment, record
the failed deployment and rerun after the setting is configured. Do not bypass
branch or environment protections to receive the site. The workflow intentionally
omits automatic Pages configuration; the generated site uses relative asset
links and does not need framework-specific base-path configuration.

Pages serves the current publication. Its uploaded artifact has seven-day
retention and is not a durable research archive. Neither a successful Pages
deployment nor its build receipt establishes durable preservation of source
objects, research results or original attempts.

## Official action pins

Release tags and source action manifests were checked against the official
`actions` repositories on 2026-12-30. Tags are evidence of the selected release;
the workflow executes the full pinned commit.

| Action | Verified release | Pinned commit and source |
|---|---|---|
| Checkout | [v7.0.1](https://github.com/actions/checkout/releases/tag/v7.0.1) | [`3d3c42e5aac5ba805825da76410c181273ba90b1`](https://github.com/actions/checkout/blob/3d3c42e5aac5ba805825da76410c181273ba90b1/action.yml) |
| Setup Python | [v7.1.0](https://github.com/actions/setup-python/releases/tag/v7.1.0) | [`6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`](https://github.com/actions/setup-python/blob/6d4fd22b20465ccc0f7354476588e8df7c9ca0e0/action.yml) |
| Upload Pages artifact | [v5.0.1](https://github.com/actions/upload-pages-artifact/releases/tag/v5.0.1) | [`184611a949513b20f61dfa428290541c8711cfdf`](https://github.com/actions/upload-pages-artifact/blob/184611a949513b20f61dfa428290541c8711cfdf/action.yml) |
| Deploy Pages | [v5.0.1](https://github.com/actions/deploy-pages/releases/tag/v5.0.1) | [`368f82528645a54fb793d4d04e342629a3f51346`](https://github.com/actions/deploy-pages/blob/368f82528645a54fb793d4d04e342629a3f51346/action.yml) |

The official upload-pages composite itself pins
[`actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a`](https://github.com/actions/upload-artifact/blob/043fb46d1a93c77aae656e7c1c64a875d1fc6a0a/action.yml),
corresponding to its official [v7.0.1 tag](https://api.github.com/repos/actions/upload-artifact/git/ref/tags/v7.0.1).
No floating action reference is introduced by the workflow or that composite.

GitHub's [custom Pages workflow documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)
describes the build-to-deploy dependency, job permissions and Pages environment.
The pinned [deploy-pages documentation](https://github.com/actions/deploy-pages/blob/368f82528645a54fb793d4d04e342629a3f51346/README.md)
describes the artifact and environment requirements. These sources describe
platform behavior; they do not establish that this repository has been deployed.
