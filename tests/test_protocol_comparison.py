from datetime import date

import pytest

from crypto_radar.protocol_comparison import build_protocol_comparison


def card(**overrides):
    row = {
        "version": 1, "name": "Pool A", "protocol": "Protocol A",
        "method_id": "defi-lending", "asset": "USDC", "chain": "Ethereum",
        "source_url": "https://example.org", "checked_on": "2026-12-10",
        "observed_apr_pct": 5.0, "reward_source": "Borrower interest",
        "withdrawal_terms": "Liquid subject to pool liquidity",
        "risk_notes": "Contract and liquidity risks",
    }
    row.update(overrides)
    return row


def apr(day, value, **overrides):
    row = {
        "card_name": "Pool A", "protocol": "Protocol A", "method": "defi-lending",
        "asset": "USDC", "observed_on": day, "observed_at": day + "T12:00:00+00:00",
        "apr_pct": value,
    }
    row.update(overrides)
    return row


def apy(day, value, **overrides):
    row = {
        "card_name": "Pool A", "protocol": "Protocol A", "method": "defi-lending",
        "asset": "USDC", "observed_on": day, "apy_pct": value,
    }
    row.update(overrides)
    return row


def test_comparison_keeps_apr_apy_and_tvl_separate():
    rows = build_protocol_comparison(
        [card()],
        [apr("2026-12-17", 4.0), apr("2026-12-18", 4.5)],
        [apy("2026-12-17", 5.0), apy("2026-12-18", 5.8)],
        [{"protocol": "Protocol A", "chain": "Ethereum", "symbol": "USDC",
          "observed_at": "2026-12-18T12:00:00+00:00", "tvl_usd": 123456}],
        today=date(2026, 12, 19),
    )
    row = rows[0]
    assert row["Latest APR (%)"] == 4.5
    assert row["APR change (pp)"] == 0.5
    assert row["Latest APY (%)"] == 5.8
    assert row["APY change (pp)"] == pytest.approx(0.8)
    assert row["Latest TVL (USD)"] == 123456
    assert row["APR observations"] == row["APY observations"] == 2


def test_comparison_does_not_mix_different_cards_or_assets():
    rows = build_protocol_comparison(
        [card()],
        [apr("2026-12-18", 9.0, asset="ETH")],
        [apy("2026-12-18", 12.0, protocol="Other")],
        today=date(2026, 12, 19),
    )
    assert rows[0]["Latest APR (%)"] is None
    assert rows[0]["Latest APY (%)"] is None


def test_comparison_handles_missing_data_and_rejects_bad_inputs():
    rows = build_protocol_comparison([card()], today=date(2026, 12, 19))
    assert rows[0]["Latest APR (%)"] is None
    assert rows[0]["Latest APY (%)"] is None
    assert rows[0]["Latest TVL (USD)"] is None
    with pytest.raises(ValueError):
        build_protocol_comparison([card()] * 51)
    with pytest.raises(ValueError):
        build_protocol_comparison([card()], apr_observations={})


def test_duplicate_daily_apr_keeps_latest_timestamp():
    rows = build_protocol_comparison(
        [card()],
        [
            apr("2026-12-18", 4.0, observed_at="2026-12-18T08:00:00+00:00"),
            apr("2026-12-18", 4.7, observed_at="2026-12-18T19:00:00+00:00"),
        ],
        today=date(2026, 12, 19),
    )
    assert rows[0]["Latest APR (%)"] == 4.7
    assert rows[0]["APR observations"] == 1
