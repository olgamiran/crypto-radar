from crypto_radar.research_change_detector import detect_research_changes


def apr(day, value, stamp):
    return {
        "card_name": "USDC lending", "protocol": "Example", "asset": "USDC",
        "method": "lending", "observed_on": day, "observed_at": stamp,
        "apr_pct": value, "source_url": "https://example.com",
    }


def apy(day, value):
    return {
        "pool_id": "pool-1", "protocol": "Example", "symbol": "USDC",
        "observed_on": day, "apy_pct": value, "source_url": "https://provider.test",
    }


def test_detects_apr_and_apy_separately():
    rows = detect_research_changes(
        apr_observations=[apr("2026-12-01", 4, "2026-12-01T10:00:00+00:00"),
                          apr("2026-12-02", 7, "2026-12-02T10:00:00+00:00")],
        apy_observations=[apy("2026-12-01", 5), apy("2026-12-02", 2)],
        min_rate_change_pp=1, min_rate_relative_change_pct=20,
    )
    assert {row["metric"] for row in rows} == {"APR", "APY"}
    assert {row["change_type"] for row in rows} == {"Rate increase", "Rate decrease"}


def test_same_day_apr_uses_latest_recorded_observation():
    rows = detect_research_changes(
        apr_observations=[
            apr("2026-12-01", 2, "2026-12-01T10:00:00+00:00"),
            apr("2026-12-02", 3, "2026-12-02T10:00:00+00:00"),
            apr("2026-12-02", 8, "2026-12-02T12:00:00+00:00"),
        ],
        min_rate_change_pp=1, min_rate_relative_change_pct=1000,
    )
    assert len(rows) == 1
    assert rows[0]["latest_value"] == 8


def test_apr_identity_does_not_mix_asset_or_mechanism():
    rows = detect_research_changes(
        apr_observations=[
            apr("2026-12-01", 2, "2026-12-01T10:00:00+00:00"),
            {**apr("2026-12-02", 9, "2026-12-02T10:00:00+00:00"), "asset": "ETH"},
        ],
    )
    assert rows == []


def test_tvl_drop_is_compared_only_within_same_pool():
    base = {"pool_id": "pool-1", "protocol": "Example", "symbol": "USDC",
            "source_url": "https://provider.test"}
    rows = detect_research_changes(pool_snapshots=[
        {**base, "observed_at": "2026-12-01T10:00:00+00:00", "tvl_usd": 1000},
        {**base, "observed_at": "2026-12-02T10:00:00+00:00", "tvl_usd": 700},
    ], min_tvl_drop_pct=20)
    assert len(rows) == 1
    assert rows[0]["metric"] == "TVL"
    assert rows[0]["relative_change_pct"] == -30


def test_manual_review_notes_are_separate_from_detected_metrics():
    rows = detect_research_changes(review_notes=[
        {"reviewed_on": "2026-12-20", "change_type": "Withdrawal / lock-up change",
         "protocol": "Example", "opportunity": "Lending", "asset": "USDC",
         "summary": "Queue changed", "source_url": "https://example.com"},
        {"reviewed_on": "2026-12-21", "change_type": "No material change",
         "protocol": "Example", "summary": "Nothing changed"},
    ])
    assert len(rows) == 1
    assert rows[0]["origin"] == "Manual review note"
    assert rows[0]["metric"] == "Research note"


def test_thresholds_and_empty_or_insufficient_history():
    assert detect_research_changes(apr_observations=[
        apr("2026-12-01", 2, "2026-12-01T10:00:00+00:00"),
    ]) == []
    assert detect_research_changes(
        apr_observations=[apr("2026-12-01", 2, "2026-12-01T10:00:00+00:00"),
                          apr("2026-12-02", 2.2, "2026-12-02T10:00:00+00:00")],
        min_rate_change_pp=1, min_rate_relative_change_pct=20,
    ) == []


def test_invalid_inputs_are_rejected():
    import pytest
    with pytest.raises(ValueError):
        detect_research_changes(apr_observations="not a list")
    with pytest.raises(ValueError):
        detect_research_changes(min_rate_change_pp=-1)
