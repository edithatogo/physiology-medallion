"""Explicit synthetic checks; they do not qualify physiological accuracy."""
import unittest
import copy
import math
import numpy as np
from physiology_medallion.baselines import annotated_rate, estimate_rates, participant_split, summarize, window_values


class BaselinesTest(unittest.TestCase):
    @staticmethod
    def _row(person="p1", reference=20.0, estimate=21.0, quality=.8, start=0.0):
        return dict(participant_id=person, reference_bpm=reference, estimate_bpm=estimate,
                    quality_score=quality, start_s=start, unit="breaths/min")

    def test_rates_and_independent_direct_autocorrelation(self):
        fs = 125
        t = np.arange(7500) / fs
        for bpm, band in [(12, [4, 60]), (21, [4, 60]), (72, [30, 210]), (120, [30, 210])]:
            x = np.sin(2 * np.pi * bpm / 60 * t)
            for method, item in estimate_rates(x, fs, band).items():
                self.assertAlmostEqual(item["rate_bpm"], bpm, delta=0.6, msg=method)
        from scipy.signal import correlate
        x = np.sin(np.arange(100) / 4)
        expected = np.array([sum(x[i] * x[i + lag] for i in range(len(x) - lag)) for lag in range(len(x))])
        np.testing.assert_allclose(correlate(x, x, mode="full", method="fft")[99:], expected, atol=1e-12)

    def test_window_boundaries_and_no_future_dependency(self):
        t = np.arange(15001) / 125
        x = np.sin(t)
        first, reason = window_values(t, x, 0, 60, 125)
        self.assertIsNone(reason)
        self.assertEqual(len(first), 7500)
        x[t >= 60] = 1e99
        same, _ = window_values(t, x, 0, 60, 125)
        np.testing.assert_array_equal(first, same)
        x[10] = np.nan
        self.assertEqual(window_values(t, x, 0, 60, 125)[1], "nonfinite_samples")
        self.assertEqual(window_values(t[:-8000], x[:-8000], 0, 60, 125)[1], "missing_samples")

    def test_reference_units_and_group_stability(self):
        self.assertEqual(annotated_rate(np.arange(0, 61, 5), 0, 60), 12)
        self.assertIsNone(annotated_rate([2, 5], 0, 60))
        self.assertEqual(participant_split("source:study:p1", 7), participant_split("source:study:p1", 7))
        self.assertEqual(annotated_rate(np.arange(0.008, 60, 5), 0, 60), 12)

    def test_metrics_keep_abstentions_and_equal_person_weight(self):
        rows = []
        for person, error, n in [("p1", 0, 10), ("p2", 10, 2)]:
            rows.extend(dict(participant_id=person, reference_bpm=20.0, estimate_bpm=20.0 + error,
                quality_score=.8, start_s=float(i * 60), unit="breaths/min") for i in range(n))
        rows.append(dict(participant_id="p3", reference_bpm=20.0, estimate_bpm=None, quality_score=None, start_s=0., unit="breaths/min"))
        report = summarize(rows, bootstrap_replicates=50)
        self.assertEqual(report["participant_equal_mae"], 5.0)
        self.assertEqual(report["evaluable_coverage"], 12 / 13)
        self.assertIsNone(report["participant_cluster_mae_ci95"])
        self.assertIsNone(report["repeated_measures_agreement"]["limits"])


    def test_summary_rejects_nonfinite_and_incoherent_endpoint_values(self):
        for field in ("reference_bpm", "estimate_bpm", "quality_score", "start_s"):
            for invalid in (float("nan"), float("inf"), -float("inf"), True, "12"):
                row = self._row()
                row[field] = invalid
                with self.subTest(field=field, invalid=invalid), self.assertRaises(ValueError):
                    summarize([row], bootstrap_replicates=20)
        rows = [self._row("p1"), self._row("p2")]
        rows[1]["unit"] = "beats/min"
        with self.assertRaises(ValueError):
            summarize(rows)
        rows[1]["unit"] = rows[0]["unit"]
        rows[0]["endpoint"], rows[1]["endpoint"] = "reference_a", "reference_b"
        with self.assertRaises(ValueError):
            summarize(rows)
        for count in (0, -1, 1.5, True):
            with self.subTest(count=count), self.assertRaises(ValueError):
                summarize([self._row()], bootstrap_replicates=count)

    def test_rates_are_invariant_to_arbitrary_waveform_scale(self):
        fs = 125
        t = np.arange(7500) / fs
        waveform = np.sin(2 * np.pi * 12 / 60 * t)
        expected = estimate_rates(waveform, fs, [4, 60])
        for scale in (1e-200, 1e-10, 1e-7, 1e8, 1e200, -1e-10):
            window, reason = window_values(t, waveform * scale, 0, 60, fs)
            self.assertIsNone(reason)
            actual = estimate_rates(window, fs, [4, 60])
            for method in expected:
                self.assertAlmostEqual(actual[method]["rate_bpm"], expected[method]["rate_bpm"], places=8)
                self.assertAlmostEqual(actual[method]["quality_score"], expected[method]["quality_score"], places=8)
        for constant in (0.0, 1e-200, 1e200):
            values = np.full(7500, constant)
            self.assertEqual(window_values(t, values, 0, 60, fs)[1], "constant_signal")
            self.assertTrue(all(x["rate_bpm"] is None for x in estimate_rates(values, fs, [4, 60]).values()))

    def test_selective_thresholds_keep_ties_and_do_not_rank_missing_quality(self):
        rows = [self._row("p1", estimate=20.0), self._row("p2", estimate=30.0)]
        diagnostic = summarize(rows, bootstrap_replicates=20)["selective_prediction_diagnostic"]
        renamed = copy.deepcopy(rows)
        renamed[0]["participant_id"], renamed[1]["participant_id"] = "z", "a"
        other = summarize(list(reversed(renamed)), bootstrap_replicates=20)["selective_prediction_diagnostic"]
        self.assertEqual(diagnostic, other)
        self.assertTrue(all(point["retained_fraction_of_pairs"] == 1.0 for point in diagnostic["curve"]))
        self.assertTrue(all(point["window_weighted_mae"] == 5.0 for point in diagnostic["curve"]))
        rows = [self._row("p1", estimate=20.0, quality=None),
                self._row("p2", estimate=30.0, quality=-.1)]
        diagnostic = summarize(rows, bootstrap_replicates=20)["selective_prediction_diagnostic"]
        self.assertEqual((diagnostic["ranked_pairs"], diagnostic["unranked_pairs"]), (1, 1))
        self.assertTrue(all(point["window_weighted_mae"] == 10.0 for point in diagnostic["curve"]))
        self.assertTrue(all(point["retained_fraction_of_pairs"] == .5 for point in diagnostic["curve"]))
        rows[1]["quality_score"] = None
        diagnostic = summarize(rows, bootstrap_replicates=20)["selective_prediction_diagnostic"]
        self.assertEqual(diagnostic["curve"], [])
        self.assertEqual(diagnostic["unranked_pairs"], 2)

    def test_balanced_agreement_matches_independent_analytical_example(self):
        rows = [self._row(f"p{person}", estimate=20.0 + error, start=float(index * 60))
                for person, errors in enumerate(([-1, 1], [1, 3], [3, 5]))
                for index, error in enumerate(errors)]
        result = summarize(rows, bootstrap_replicates=20)["repeated_measures_agreement"]
        self.assertEqual(result["bias"], 2.0)
        self.assertEqual(result["within_person_variance"], 2.0)
        self.assertEqual(result["between_person_variance"], 3.0)
        np.testing.assert_allclose(result["limits"], [2 - 1.96 * math.sqrt(5), 2 + 1.96 * math.sqrt(5)], atol=1e-12)

    def test_cluster_ci_matches_exact_discrete_reference_and_is_order_invariant(self):
        rows = [self._row(f"p{person:02}", estimate=20.0 + person)
                for person in range(1, 11)]
        result = summarize(rows, seed=7, bootstrap_replicates=2000)
        # Independent exact distribution of the mean of ten draws from 1..10.
        counts = np.ones(10, dtype=np.int64)
        for _ in range(9):
            counts = np.convolve(counts, np.ones(10, dtype=np.int64))
        cdf = np.cumsum(counts) / 10 ** 10
        reference = [1 + np.searchsorted(cdf, q) / 10 for q in (.025, .975)]
        np.testing.assert_allclose(result["participant_cluster_mae_ci95"], reference, atol=.2)
        self.assertEqual(result["participant_equal_mae"], 5.5)
        self.assertEqual(result["ci_disposition"], "participant_cluster_bootstrap")
        reversed_result = summarize(list(reversed(rows)), seed=7, bootstrap_replicates=2000)
        self.assertEqual(result["participant_cluster_mae_ci95"], reversed_result["participant_cluster_mae_ci95"])


if __name__ == "__main__":
    unittest.main()
