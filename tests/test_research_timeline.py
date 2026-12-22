from crypto_radar.research_timeline import build_research_timeline


def test_timeline_combines_dated_sources_without_merging_metrics():
    rows = build_research_timeline(
        [{"name": "Pool A", "protocol": "Protocol A", "asset": "ETH",
          "checked_on": "2026-12-19", "source_url": "https://example.com"}],
        [{"card_name": "Pool A", "protocol": "Protocol A", "asset": "ETH",
          "observed_on": "2026-12-20", "apr_pct": 4.2, "source_url": "https://example.com",
          "observed_at": "2026-12-20T10:00:00+00:00", "notes": "Manual"}],
        [{"card_name": "Pool A", "protocol": "Protocol A", "asset": "ETH",
          "pool_id": "pool-1", "observed_on": "2026-12-21", "apy_pct": 5.1,
          "source_url": "https://api.example.com"}],
        [{"pool_id": "pool-1", "pool": "Protocol A · ETH", "type": "TVL decrease",
          "observed_at": "2026-12-22T10:00:00+00:00", "latest": 800,
          "change": -20.0, "message": "TVL fell by 20%", "event_id": "evt-1"}],
    )
    assert [row["event"] for row in rows] == [
        "TVL decrease", "APY observation", "APR observation", "Source checked"
    ]
    assert {row["metric"] for row in rows} >= {"APR (%)", "APY (%)", "TVL change (%)"}


def test_timeline_skips_invalid_or_undated_observations():
    rows = build_research_timeline(
        [],
        [{"observed_on": "unknown", "apr_pct": 7}],
        [{"observed_on": "2026-12-20", "apy_pct": float("nan")}],
        [{"observed_at": "bad-date", "type": "APY decrease"}],
    )
    assert rows == []


def test_timeline_validates_input_collections_and_limits_cards():
    import pytest
    with pytest.raises(ValueError):
        build_research_timeline([], apr_observations={})
    with pytest.raises(ValueError):
        build_research_timeline([{}] * 51)
