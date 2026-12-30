# Independent preservation review

Fixed Hugging Face revision: [`056a039f4be2a2c71fc4791e222904b55d057015`](https://huggingface.co/datasets/edithatogo/physiology-medallion/tree/056a039f4be2a2c71fc4791e222904b55d057015).

## Result

The original BIDMC failure archive from run 52747252860, attempt 1, artifact 18241140741 was independently read back in full at this revision. All three files exactly match their local original counterparts.

| File | Bytes | SHA-256 |
|---|---:|---|
| `bidmc-failed-run-52747252860.zip` | 76,477 | `cd8f65e7a8ad590831591616f7714980112dafc2a84fc53c6c81968c99e45b29` |
| `preservation-manifest.json` | 1,720 | `29fd56070ff091008be23c351dfc8e2b5e6622842808d342d8dfe37d5fc9231c` |
| `README.md` | 804 | `c81e440b141c5ddd328f3e9aa01800ff7e8d7a0e7887b87c7902e58d5171be16` |

The two regular text objects also match their listed Git blob identifiers. The ZIP's LFS pointer identifier was not confused with its payload SHA-256.

The original ZIP remains incomplete for replay: 18 of 19 declared inventory entries are present and hash verified, with no mismatches among those present. `frozen/.python-version` is absent. There are 26 ZIP members in total because inventory and final control/site objects are separate from the declared input inventory. The original execution receipt records acquisition failure before analysis, zero source objects, zero processed records and zero comparison rows. Successful archive readback does not change those outcomes.

## Existing archive work

The complete fixed-revision tree has 22 files and 19 directories. Bronze lists four CORA 1.3 source files totaling 697,316 bytes: `README.txt`, `Subject Information.xlsx`, `VS01/VS01_Apnea.mat` and `VS01/VS01_Apnea_Mindray.mat`. All four were introduced at commit `4fb5244a3fc97411b56849772368266dbb048d56`. Their paths and listed sizes match the frozen source manifest, which describes 98 objects and 32,448,215 native bytes.

No CORA preservation manifest or immutable source-byte verification receipt was located in this fixed-revision tree. No CORA native object was downloaded or parsed in this review. The four listings therefore establish existing archive entries, not independent payload checksum verification or cohort completeness. Continue the existing archive transfer and its receipt work without uploading another copy of these entries unnecessarily.

The older BIDMC failure from run 52740064312 appears under both `research/bidmc-rates-v1/runs/52740064312/attempt-1/` and `receiving/original-failures/bidmc-52740064312-attempt-1/`. Both manifests identify artifact 18237346150, 75,407 bytes and SHA-256 `3d18dcfc202136fc72591274d10975e0acaa453c7d47769d40306af0874ffaed`; both archive paths have the same LFS pointer Git object. They are one original attempt. Its research manifest says independent readback is pending; the receiving addendum separately reports byte preservation verified and replay inventory incomplete at 17 of 18 entries. This review did not download that older ZIP again.

The root dataset card does not describe these existing entries. Reconcile its current-state description with formal receiving evidence while retaining the distinction between listed, independently verified and scientifically qualified material.

## Evidence binding and limits

Machine-readable review: `hf-preservation-056a039f-independent-review.json`, SHA-256 `3ffa09d74d7043f1398853922f8797538c56671bc79c294a136c738372f32eee`.

Complete file-list and inspected metadata evidence: `hf-preservation-056a039f-tree-evidence.json`, SHA-256 `e32c3d05beec5e4939b9e3c2ca55377c5db52492387672b790fa5f5e2c4ee7e7`.

The review records actual UTC readback timestamps and immutable source URLs. No remote writes, archive changes, physiological payload downloads or physiological analyses occurred. It does not grant new source rights, scientific admission, clinical validity or preservation beyond the fixed revision.
