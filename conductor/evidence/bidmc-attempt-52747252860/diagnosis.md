# Second BIDMC acquisition failure: original-evidence diagnosis

**The first source object, LICENSE, timed out on all three permitted attempts. No physiological source object was requested or verified, and no benchmark result exists.**

## Bound execution

- [Run 52747252860](https://github.com/edithatogo/physiology-medallion/actions/runs/52747252860), attempt 1; [job 163260641729](https://github.com/edithatogo/physiology-medallion/actions/runs/52747252860/job/163260641729).
- Source: `b4b9dce9a770d6c58e1376cd503f6fd2a2b5525f`.
- Original [artifact 18241140741](https://github.com/edithatogo/physiology-medallion/actions/runs/52747252860/artifacts/18241140741): **76,477 bytes**, SHA-256 `cd8f65e7a8ad590831591616f7714980112dafc2a84fc53c6c81968c99e45b29`. Downloaded bytes match both provider size and digest.
- Exact object: `https://physionet.org/files/bidmc/1.0.0/LICENSE`.
- Expected object SHA-256: `76576a17b505dce71773415a18e965982bc8c0c9a60da71f1adb9df7644332a0`; no returned bytes were verified against it.

## Observed request sequence

The object started at **2026-12-30 12:29:14.525280 UTC**. Retry events occurred at 12:30:14.719253 and 12:31:16.774155 UTC. Final failure occurred at **12:32:20.849269 UTC**.

| Attempt | Approximate request elapsed seconds | Preceding backoff seconds | Observed outcome |
| --- | ---: | ---: | --- |
| 1 | 60.193973 | 0 | No HTTP status; timeout |
| 2 | 60.054902 | 2 | No HTTP status; timeout |
| 3 | 60.075114 | 4 | No HTTP status; timeout |

Request durations above are derived from journal event intervals after subtracting the declared preceding backoff. They are not independently instrumented socket durations. Total journal duration is **186.323989 seconds**; final execution receipt duration is **186.463747 seconds**.

The first two errors were `URLError: <urlopen error timed out>`. The final `AcquisitionError` explicitly reports three failed download attempts. The frozen caller uses the intake default of 60 seconds and at most three attempts, with 2- and 4-second waits. The original endpoint, redirect refusal, byte bounds and checksum guards remained intact.

## Attribution and limits

The evidence establishes a **hosted transport timeout before any verified acquisition**. It records no HTTP status, denial, redirect, checksum mismatch, malformed source object or admission exception. The journal does not distinguish DNS, connection, TLS, server response or intermediary delay; attributing the failure specifically to the source server would exceed the evidence.

The frozen intake SHA-256 (`66011d4c33b51a4e81842694b93b2f79297edb4e2cd2ba6d6d7ff0cebdc16e6d`) and pipeline SHA-256 (`4d55b5e5f59bd91091763b5f2abfeb914ac193e63992434c69a0afba9c688184`) match their pinned source bytes. Current `be9eec1ac675b56d8c57081d5f2b82351daa1a2a` intake is byte-identical. No acquisition-code defect is established here.

Acquisition admission and the explicit reference-benchmark disposition were present. The first permitted object was reached, so the failure was not an admission refusal. Participant linkage, waveform format/QC, Silver/Gold transformation and numerical evaluation were not reached. Counts remain **zero verified objects, zero verified bytes, zero records and zero comparisons**.

Cache restoration was a miss. The save step uploaded a 261-byte cache archive, but zero verified objects means this demonstrates only that the save step ran, not successful recovery of a verified object on a later attempt.

## Separate bundle issue

The original ZIP has 26 members. **18 of 19 declared artifact-manifest members are present with correct size and SHA-256; `frozen/.python-version` is missing.** All four execution control-receipt hashes match. The upload log used `include-hidden-files:false`.

This repeats the already identified upload omission and is independent of the transport failure. The parent reports its declaration correction at current `be9eec`; a future complete uploaded inventory still needs readback. Original in-run verification passed before packaging and cannot establish completeness of this later ZIP.

## Proportionate next action

Do not change source identity, rights, hashes, endpoints, credentials, timeout or retry limits on this evidence. Use any already-running current-head attempt before creating a duplicate. If no diagnostic attempt is active, one bounded documentation-only hosted check of the same pinned LICENSE and README URLs, using the unchanged downloader guards, can determine whether this source path currently returns verifiable documentation. Preserve whether an HTTP response is reached.

Resume the benchmark once that path can retrieve and verify the approved documents. If it still times out, keep this source-access dependency blocked and continue independent eligible work. Preserve this original ZIP unchanged and require full inventory readback from the corrected upload.

This diagnosis performed metadata/hash inspection only: **no local physiological payload download or analysis, no code execution from the archive, no source request, no repository change and no workflow dispatch**.
