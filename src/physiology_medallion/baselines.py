"""Fixed window-end rate baselines and participant-cluster summaries.

No fitting, calibration, clinical thresholds, or source acquisition occurs here.
The whole window is available when an estimate is emitted; this is not a
sample-by-sample real-time detector. Quality scores are not probabilities.
"""
from collections import defaultdict
import math
from numbers import Integral, Real
import numpy as np
from scipy import signal


def window_values(time_s, values, start_s, duration_s, fs):
    """Return an exact, finite, regular half-open window or an explicit abstention."""
    time_s, values = np.asarray(time_s), np.asarray(values)
    mask = (time_s >= start_s) & (time_s < start_s + duration_s)
    t, x = time_s[mask], values[mask]
    if len(x) != round(duration_s * fs):
        return None, "missing_samples"
    if not np.isfinite(t).all() or not np.isfinite(x).all():
        return None, "nonfinite_samples"
    if abs(t[0] - start_s) > 0.51 / fs or not np.allclose(np.diff(t), 1 / fs, rtol=0, atol=1e-6):
        return None, "irregular_timestamps"
    # Exact representable constancy has no arbitrary physical-amplitude floor.
    if np.min(x) == np.max(x):
        return None, "constant_signal"
    return x.astype(float), None


def estimate_rates(values, fs, band_bpm):
    """Spectral and autocorrelation rates with independently available quality scores."""
    x = np.asarray(values, dtype=float)
    low, high = map(float, band_bpm)
    if x.ndim != 1 or len(x) < 32 or not np.isfinite(x).all():
        raise ValueError("a finite one-dimensional window is required")
    if not 0 < low < high < 30 * fs:
        raise ValueError("rate band must lie within the Nyquist interval")
    scale = float(np.max(np.abs(x)))
    if scale == 0 or np.min(x) == np.max(x):
        return {name: {"rate_bpm": None, "quality_score": None, "reason": "constant_signal"}
                for name in ("spectral", "autocorrelation")}
    # Unknown waveform units must not set a signal-quality threshold. Both
    # normalizations are dimensionless and use only this completed window.
    x = signal.detrend(x / scale, type="linear")
    residual_scale = float(np.max(np.abs(x)))
    if residual_scale <= 32 * np.finfo(float).eps:
        return {name: {"rate_bpm": None, "quality_score": None, "reason": "constant_signal"}
                for name in ("spectral", "autocorrelation")}
    x /= residual_scale
    sos = signal.butter(3, [low / 60, high / 60], btype="bandpass", fs=fs, output="sos")
    # Both passes use only this completed window; declared emission latency is 60 s.
    filtered = signal.sosfiltfilt(sos, x)
    frequency, power = signal.periodogram(filtered, fs=fs, window="hann", detrend="constant",
        nfft=2 ** math.ceil(math.log2(len(x) * 4)), scaling="density")
    allowed = (frequency >= low / 60) & (frequency <= high / 60)
    freq, density = frequency[allowed], power[allowed]
    peak = int(np.argmax(density))
    neighbourhood = abs(freq - freq[peak]) <= 1 / (len(x) / fs)
    concentration = float(density[neighbourhood].sum() / density.sum()) if density.sum() > 0 else 0.0
    result = {"spectral": {"rate_bpm": float(60 * freq[peak]),
                            "quality_score": concentration, "reason": None}}
    acf = signal.correlate(filtered, filtered, mode="full", method="fft")[len(x) - 1:]
    acf /= acf[0]
    peaks, _ = signal.find_peaks(acf)
    peaks = peaks[(peaks >= math.ceil(60 * fs / high)) &
                  (peaks <= min(len(acf) - 1, math.floor(60 * fs / low)))]
    if len(peaks):
        lag = int(peaks[np.argmax(acf[peaks])])
        curvature = acf[lag - 1] - 2 * acf[lag] + acf[lag + 1]
        offset = 0.5 * (acf[lag - 1] - acf[lag + 1]) / curvature if curvature < 0 else 0.0
        refined = lag + offset
        if abs(offset) > 1 or not 60 * fs / high <= refined <= 60 * fs / low:
            refined = float(lag)
        result["autocorrelation"] = {"rate_bpm": float(60 * fs / refined),
                                     "quality_score": float(acf[lag]), "reason": None}
    else:
        result["autocorrelation"] = {"rate_bpm": None, "quality_score": None,
                                     "reason": "no_periodic_peak"}
    return result


def annotated_rate(events_s, start_s, duration_s):
    """Inverse mean inter-event interval; at least three events inside the window."""
    events = np.asarray(events_s, dtype=float)
    events = events[(events >= start_s) & (events < start_s + duration_s)]
    if len(events) < 3:
        return None
    if not np.isfinite(events).all() or np.any(np.diff(events) <= 0):
        raise ValueError("annotation events must be finite and strictly ordered")
    return float(60 * (len(events) - 1) / (events[-1] - events[0]))


def participant_split(participant_id, seed):
    """Stable prospective reservation; current unfitted baselines use all groups."""
    import hashlib
    value = int(hashlib.sha256(f"{seed}:{participant_id}".encode()).hexdigest()[:8], 16) % 10
    return "train" if value < 6 else "validation" if value < 8 else "test"


def _validate_summary_rows(rows, bootstrap_replicates):
    """Require a coherent endpoint and finite values; missingness is explicit None."""
    if not rows:
        raise ValueError("cannot summarize an empty cohort")
    if (isinstance(bootstrap_replicates, (bool, np.bool_))
            or not isinstance(bootstrap_replicates, Integral) or bootstrap_replicates < 1):
        raise ValueError("bootstrap_replicates must be a positive integer")
    required = {"participant_id", "reference_bpm", "estimate_bpm", "quality_score", "start_s", "unit"}
    for row in rows:
        if not required <= row.keys():
            raise ValueError("summary row is missing a required field")
        if not isinstance(row["participant_id"], str) or not row["participant_id"].strip():
            raise ValueError("summary row requires a participant identity")
        if not isinstance(row["unit"], str) or not row["unit"].strip():
            raise ValueError("summary row requires an endpoint unit")
        for field in ("reference_bpm", "estimate_bpm", "quality_score", "start_s"):
            value = row[field]
            if value is None and field != "start_s":
                continue
            if (isinstance(value, (bool, np.bool_)) or not isinstance(value, Real)
                    or not math.isfinite(value)):
                raise ValueError(f"{field} must be finite numeric data or explicit missingness")
    if len({row["unit"] for row in rows}) != 1:
        raise ValueError("cannot combine endpoint units in one summary")
    if any("endpoint" in row for row in rows):
        if (not all(isinstance(row.get("endpoint"), str) and row["endpoint"].strip() for row in rows)
                or len({row["endpoint"] for row in rows}) != 1):
            raise ValueError("cannot combine endpoint identities in one summary")


def summarize(rows, seed=20261230, bootstrap_replicates=2000):
    """Participant-equal errors, cluster intervals and descriptive agreement.

    All rows count in output availability. Only windows with a reference count
    in evaluable coverage. Repeated-measures limits require balanced groups with
    at least two windows; pooled window SD is never substituted for that model.
    """
    _validate_summary_rows(rows, bootstrap_replicates)
    eligible = [r for r in rows if r["reference_bpm"] is not None]
    paired = [r for r in eligible if r["estimate_bpm"] is not None]
    report = {
        "all_windows": len(rows), "reference_eligible_windows": len(eligible),
        "paired_windows": len(paired),
        "all_participants": len({r["participant_id"] for r in rows}),
        "participants_without_evaluable_pairs": sorted({r["participant_id"] for r in rows} - {r["participant_id"] for r in paired}),
        "output_availability": sum(r["estimate_bpm"] is not None for r in rows) / len(rows),
        "reference_coverage": len(eligible) / len(rows),
        "evaluable_coverage": len(paired) / len(eligible) if eligible else None,
        "unit": rows[0]["unit"], "quality_is_calibrated_uncertainty": False,
    }
    if not paired:
        return {**report, "status": "no_evaluable_pairs", "participants": 0}
    by_person = defaultdict(list)
    for row in paired:
        by_person[row["participant_id"]].append(row["estimate_bpm"] - row["reference_bpm"])
    groups = [np.array(by_person[k]) for k in sorted(by_person)]
    per_person = np.array([np.mean(abs(e)) for e in groups])
    errors = np.concatenate(groups)
    rng = np.random.default_rng(seed)
    bootstrap = rng.choice(per_person, (bootstrap_replicates, len(groups)), replace=True).mean(axis=1)
    ci = np.quantile(bootstrap, [0.025, 0.975]).tolist() if len(groups) >= 10 else None
    bias = float(np.mean([np.mean(e) for e in groups]))
    sizes = [len(g) for g in groups]
    agreement = {"status": "held_unbalanced_or_insufficient_groups", "limits": None,
                 "reason": "Balanced random-intercept method only; pooled SD is not substituted."}
    if len(set(sizes)) == 1 and sizes[0] >= 2 and len(groups) >= 3:
        n = sizes[0]
        within = float(sum(np.sum((g - g.mean()) ** 2) for g in groups) / (len(groups) * (n - 1)))
        between_ms = float(n * np.var([g.mean() for g in groups], ddof=1))
        between = max(0.0, (between_ms - within) / n)
        spread = 1.96 * math.sqrt(between + within)
        agreement = {"status": "descriptive_balanced_random_intercept", "bias": bias,
                     "within_person_variance": within, "between_person_variance": between,
                     "limits": [bias - spread, bias + spread], "limits_confidence_intervals": None,
                     "assumptions": "Constant bias, independent people, homoscedastic normal random effects; not clinically qualified."}
    curve = []
    # Retrospective diagnostic, never a tuned or deployable selector. Thresholds
    # retain whole score ties, so participant IDs cannot manufacture selectivity.
    ranked = [row for row in paired if row["quality_score"] is not None]
    scores = sorted((row["quality_score"] for row in ranked), reverse=True)
    for fraction in ((0.25, 0.5, 0.75, 1.0) if ranked else ()):
        threshold = scores[max(1, math.ceil(len(scores) * fraction)) - 1]
        chosen = [row for row in ranked if row["quality_score"] >= threshold]
        curve.append({"target_fraction_of_ranked_pairs": fraction,
                      "quality_threshold": float(threshold),
                      "retained_fraction_of_ranked_pairs": len(chosen) / len(ranked),
                      "retained_fraction_of_pairs": len(chosen) / len(paired),
                      "coverage_of_reference_windows": len(chosen) / len(eligible),
                      "window_weighted_mae": math.fsum(abs(r["estimate_bpm"] - r["reference_bpm"]) for r in chosen) / len(chosen)})
    return {**report, "status": "executed_unreviewed", "participants": len(groups),
            "participant_equal_mae": float(per_person.mean()), "participant_cluster_mae_ci95": ci,
            "ci_disposition": "participant_cluster_bootstrap" if ci else "held_fewer_than_10_participants",
            "participant_equal_bias": bias,
            "participant_equal_rmse": float(np.sqrt(np.mean([np.mean(e ** 2) for e in groups]))),
            "pooled_median_absolute_error": float(np.median(abs(errors))),
            "pooled_p95_absolute_error": float(np.quantile(abs(errors), 0.95)),
            "repeated_measures_agreement": agreement,
            "selective_prediction_diagnostic": {"status": "retrospective_exploratory_uncalibrated",
                "ranked_pairs": len(ranked), "unranked_pairs": len(paired) - len(ranked),
                "selection_rule": "quality_at_or_above_threshold_including_all_ties; missing_quality_unranked",
                "curve": curve},
            "bootstrap_seed": seed, "bootstrap_replicates": bootstrap_replicates}
