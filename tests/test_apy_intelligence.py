import pytest

from crypto_radar.apy_intelligence import analyze_apy_observations, flatten_apy_flags

POOL = "pool-1"

def observations(values):
    return [
        {"pool_id": POOL, "card_name": "USDC pool", "protocol": "aave-v3",
         "asset": "USDC", "method": "lending", "observed_on": f"2026-12-{day:02d}",
         "apy_pct": value}
        for day, value in enumerate(values, start=1)
    ]

def test_reports_descriptive_statistics_and_stable_status():
    report = analyze_apy_observations(observations([5, 5.1, 4.9, 5.0, 5.05]))[0]
    assert report["observations"] == 5
    assert report["median_apy_pct"] == 5.0
    assert report["status"] == "No threshold flags"
    assert report["latest_date"] == "2026-12-05"

def test_flags_large_apr_drop_and_variability():
    report = analyze_apy_observations(observations([10, 10, 9, 6, 4]))[0]
    assert report["status"] == "Review signals"
    assert any("declined materially" in flag for flag in report["flags"])
    assert flatten_apy_flags([report])

def test_marks_short_history_as_insufficient():
    report = analyze_apy_observations(observations([5, 4]))[0]
    assert report["status"] == "Insufficient history"

def test_deduplicates_same_day_using_last_observation():
    rows = observations([5, 4, 3, 2, 1])
    rows.append({**rows[-1], "apy_pct": 1.5})
    report = analyze_apy_observations(rows)[0]
    assert report["observations"] == 5
    assert report["latest_apy_pct"] == 1.5

def test_rejects_bad_inputs():
    with pytest.raises(ValueError):
        analyze_apy_observations({}, min_points=5)
    with pytest.raises(ValueError):
        analyze_apy_observations([], min_points=2)
