# Independent follow-up review of BIDMC baseline fixes

Date: 2026-12-30 (Australia/Brisbane). Reviewer: source_census agent. Scope: read-only review of the stable baseline implementation, synthetic tests and frozen protocol/parameters after the standards review fixes. No physiological recordings were acquired or analysed locally.

## Reviewed identities

| File | SHA-256 |
| --- | --- |
| src/physiology_medallion/baselines.py | 13038e97bcac62d1dc42ecee6ca0897863288425ec8310457bb170dcc3c4b998 |
| tests/test_baselines.py | 9db72bb8848fa098353cc4d0237b129e8af0185d98465829e564032f68ec48fa |
| experiments/bidmc-rates-v1/parameters.json | 26c2ee311e548193e33156320bf5dac29e33c1aabddcafc4643d549b3c7cc641 |
| experiments/bidmc-rates-v1/protocol.md | 78bcd549a54ba57a709753f8d471fe6a77743ba5603d279c0d0d87ea92fafb09 |

## Verification actually performed

Executed from the physiology-medallion repository:

```sh
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -p 'test_baselines.py' -v
```

Result: 9 synthetic software tests passed, exit code 0, reported test duration 0.067 seconds. All four file digests matched the stable identities supplied by the editing reviewer. No scientific execution is implied by these synthetic cases.

Read the finite and coherent summary-row checks against the frozen protocol. Nonmissing values must be finite numeric data; booleans and numeric strings are rejected; missingness is explicit None; units and any supplied endpoint identity must be coherent. Read both dimensionless normalization steps and the relative numerical-flatline floor against parameters.json and protocol.md. The tests exercise positive and negative amplitude scaling from 1e-200 through 1e200. No physical amplitude threshold is inferred from unknown source units.

Reviewed the selective-quality diagnostic: all ties at a cutoff are retained, achieved coverage is reported, missing quality is unranked and counted, and such pairs remain in the primary error statistics. The result remains an uncalibrated retrospective diagnostic.

The suite includes an independently stated balanced random-intercept variance example, an exact discrete comparison for the participant bootstrap, half-open windows, no dependency on a future window, abstention denominators, and group stability. Separately checked a hand-computable synthetic example with errors [0,2], [4,6], [8,10]: participant-equal MAE and bias are 5, within-person variance is 2, between-person variance is 15, and RMSE is sqrt(110/3). Additional synthetic missing-reference and missing-estimate rows gave output availability 7/8, reference coverage 7/8 and evaluable coverage 6/7; both people without pairs remained disclosed. These additional calculations were performed before the three-fix revision; the changed validation/normalization/selection sections were reviewed and the full nine-test suite was rerun after that revision.

## Scoped disposition

No new blocking issue was found in the reviewed three fixes. They are suitable for the bounded, unfitted, reference-only research execution described by this protocol, subject to the separate integration and execution gates. The code and protocol correctly distinguish annotation agreement on the same impedance trace from independent airflow accuracy, PPG pulse rate from electrical heart rate, and window-end forward/backward processing from sample-by-sample real-time operation. Unbalanced repeated-measures agreement limits remain withheld.

The previously identified annotated_rate precondition remains relevant for other callers: the function masks events to the requested window before its finite-value check. For this source path, the intake reader validates source annotation arrays before calling it. The root integrator confirmed that this upstream precondition is enforced and will be documented. It is not a new blocker for the reviewed source path. No further testing was added for that already resolved condition.

This review does not qualify physiological performance, the integrated pipeline or source timing; does not establish independence of monitor references; does not accept a clinical endpoint; and does not constitute a receiving, preservation or publication receipt. Actual source execution and resulting evidence remain separate.
