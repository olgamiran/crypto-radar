from datetime import date, timedelta

import pytest

from crypto_radar.apr_history import (
    add_apr_observation, build_apr_observation, filter_apr_observations,
    import_apr_observations, validate_apr_observation,
)


def card():
    return {
        "version": 1, "name": "Pool A", "protocol": "Protocol A",
        "method_id": "defi-lending", "asset": "USDC", "chain": "Ethereum",
        "source_url": "https://example.org/pool", "checked_on": date.today().isoformat(),
        "observed_apr_pct": 5.5, "reward_source": "Borrower interest",
        "withdrawal_terms": "Variable", "risk_notes": "Contract risk",
    }


def observation(apr, day):
    return build_apr_observation(card(), apr, day, "https://example.org/rates", "manual")


def test_build_and_sort_observations():
    today = date.today()
    later = observation(4.0, today.isoformat())
    earlier = observation(6.0, (today - timedelta(days=2)).isoformat())
    history = add_apr_observation([], later)
    history = add_apr_observation(history, earlier)
    assert [row["apr_pct"] for row in history] == [6.0, 4.0]


def test_import_merge_skips_exact_duplicates_and_filters():
    item = observation(5.0, date.today().isoformat())
    payload = {"version": 1, "observations": [item]}
    restored = import_apr_observations(payload)
    merged = import_apr_observations(payload, restored)
    assert len(merged) == 1
    assert filter_apr_observations(merged, protocol="Protocol A")[0]["apr_pct"] == 5.0
    assert filter_apr_observations(merged, protocol="Other") == []


def test_rejects_bad_apr_date_source_and_schema():
    item = observation(5.0, date.today().isoformat())
    with pytest.raises(ValueError, match="APR"):
        validate_apr_observation({**item, "apr_pct": float("nan")})
    future = (date.today() + timedelta(days=1)).isoformat()
    with pytest.raises(ValueError, match="date"):
        validate_apr_observation({**item, "observed_on": future})
    with pytest.raises(ValueError, match="HTTP"):
        validate_apr_observation({**item, "source_url": "javascript:alert(1)"})
    with pytest.raises(ValueError, match="format"):
        validate_apr_observation({**item, "extra": True})


def test_history_limits_and_invalid_payload():
    item = observation(5.0, date.today().isoformat())
    with pytest.raises(ValueError, match="500"):
        import_apr_observations({"version": 1, "observations": [item] * 501})
    with pytest.raises(ValueError, match="Unsupported"):
        import_apr_observations({"version": 2, "observations": []})


def test_multi_protocol_comparison_requires_same_asset_and_method_and_two_dates():
    from crypto_radar.apr_history import build_apr_comparison_rows

    today = date.today()
    yesterday = today - timedelta(days=1)
    card_b = {**card(), "name": "Pool B", "protocol": "Protocol B"}
    rows = [
        observation(5.0, yesterday.isoformat()),
        observation(4.5, today.isoformat()),
        build_apr_observation(card_b, 7.0, yesterday.isoformat(), "https://example.org/b"),
        build_apr_observation(card_b, 6.5, today.isoformat(), "https://example.org/b"),
    ]
    compared = build_apr_comparison_rows(rows, ["Pool A", "Pool B"], "USDC", "defi-lending")
    assert len(compared) == 4
    assert {row["card_name"] for row in compared} == {"Pool A", "Pool B"}
    assert build_apr_comparison_rows(rows, ["Pool A", "Pool B"], "ETH", "defi-lending") == []
    assert build_apr_comparison_rows(rows, ["Pool A", "Pool B"], "USDC", "staking") == []
    assert len(build_apr_comparison_rows(rows[:1], ["Pool A"], "USDC", "defi-lending")) == 0


def test_multi_protocol_comparison_keeps_latest_same_day_entry():
    from crypto_radar.apr_history import build_apr_comparison_rows

    today = date.today()
    day = (today - timedelta(days=1)).isoformat()
    first = observation(5.0, day)
    second = {**first, "apr_pct": 8.0, "observed_at": "2099-01-01T00:00:00+00:00"}
    next_day = observation(4.0, today.isoformat())
    compared = build_apr_comparison_rows([first, second, next_day], ["Pool A"], "USDC", "defi-lending")
    assert len(compared) == 2
    assert compared[0]["apr_pct"] == 8.0
