"""Descriptive intelligence for provider-reported historical APY observations.

This module produces research diagnostics, not safety scores or forecasts.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
import math
import statistics

MAX_OBSERVATIONS = 10000


def analyze_apy_observations(observations: list[dict], min_points: int = 5) -> list[dict]:
    """Summarize APY history per pool and flag unusual changes/variability."""
    if not isinstance(observations, list):
        raise ValueError("APY observations must be a list.")
    if isinstance(min_points, bool) or not isinstance(min_points, int) or min_points < 3:
        raise ValueError("Minimum history points must be an integer of at least 3.")
    if len(observations) > MAX_OBSERVATIONS:
        raise ValueError(f"Analysis is limited to {MAX_OBSERVATIONS} observations.")

    grouped = defaultdict(dict)
    metadata = {}
    for row in observations:
        if not isinstance(row, dict):
            continue
        pool_id = row.get("pool_id")
        if not isinstance(pool_id, str) or not pool_id.strip():
            pool_id = f"label:{row.get('card_name') or row.get('protocol') or 'unknown'}"
        day = row.get("observed_on")
        try:
            parsed_day = date.fromisoformat(str(day)[:10])
        except (TypeError, ValueError):
            continue
        apy = row.get("apy_pct")
        if isinstance(apy, bool) or not isinstance(apy, (int, float)) or not math.isfinite(apy) or not 0 <= apy <= 10000:
            continue
        grouped[pool_id][parsed_day] = float(apy)
        metadata[pool_id] = {
            "pool_id": pool_id,
            "name": str(row.get("card_name") or row.get("protocol") or pool_id)[:160],
            "protocol": str(row.get("protocol") or "Unknown")[:100],
            "asset": str(row.get("asset") or "")[:100],
            "method": str(row.get("method") or "")[:100],
        }

    reports = []
    for pool_id, by_day in grouped.items():
        series = sorted(by_day.items())
        values = [value for _, value in series]
        latest_day, latest = series[-1]
        previous = values[-2] if len(values) >= 2 else None
        delta = latest - previous if previous is not None else None
        delta_pct = (delta / previous * 100) if previous and previous > 0 else None
        mean = statistics.fmean(values)
        median = statistics.median(values)
        stdev = statistics.pstdev(values) if len(values) > 1 else 0.0
        cv_pct = (stdev / mean * 100) if mean > 0 else None
        peak = values[0]
        max_drawdown_pct = 0.0
        for value in values:
            peak = max(peak, value)
            if peak > 0:
                max_drawdown_pct = max(max_drawdown_pct, (peak - value) / peak * 100)
        window_7 = [(d, v) for d, v in series if (latest_day - d).days <= 7]
        window_30 = [(d, v) for d, v in series if (latest_day - d).days <= 30]
        change_7d = window_7[-1][1] - window_7[0][1] if len(window_7) >= 2 else None
        change_30d = window_30[-1][1] - window_30[0][1] if len(window_30) >= 2 else None

        flags = []
        if len(values) < min_points:
            status = "Insufficient history"
            flags.append(f"Only {len(values)} distinct daily observations; at least {min_points} recommended.")
        else:
            if cv_pct is not None and cv_pct >= 50:
                flags.append("High APY variability: standard deviation is at least 50% of the mean.")
            if change_7d is not None and change_7d < -max(1.0, abs(window_7[0][1]) * 0.20):
                flags.append("APY declined materially over the observed 7-day window.")
            if change_30d is not None and change_30d < -max(2.0, abs(window_30[0][1]) * 0.30):
                flags.append("APY declined materially over the observed 30-day window.")
            if delta_pct is not None and abs(delta_pct) >= 50:
                flags.append("Latest daily APY changed by at least 50% versus the prior observation.")
            if not flags:
                flags.append("No configured variability or decline flag was triggered.")
            status = "Review signals" if any("High" in f or "declined" in f or "changed" in f for f in flags) else "No threshold flags"

        reports.append({
            **metadata[pool_id],
            "observations": len(values),
            "first_date": series[0][0].isoformat(),
            "latest_date": latest_day.isoformat(),
            "latest_apy_pct": latest,
            "mean_apy_pct": mean,
            "median_apy_pct": median,
            "stdev_apy_pp": stdev,
            "coefficient_variation_pct": cv_pct,
            "latest_daily_change_pp": delta,
            "latest_daily_change_pct": delta_pct,
            "change_7d_pp": change_7d,
            "change_30d_pp": change_30d,
            "max_peak_to_trough_pct": max_drawdown_pct,
            "status": status,
            "flags": flags,
        })
    return sorted(reports, key=lambda row: (row["status"] == "Review signals", row["latest_apy_pct"]), reverse=True)


def flatten_apy_flags(reports: list[dict]) -> list[dict]:
    """Return one export-friendly row per diagnostic note."""
    return [
        {"name": report["name"], "pool_id": report["pool_id"], "latest_date": report["latest_date"],
         "status": report["status"], "flag": flag}
        for report in reports for flag in report["flags"]
    ]
