from datetime import date, timedelta

import pytest

from crypto_radar.research_scorecard import build_protocol_research_scorecard


def card(**overrides):
    value = {
        "version": 1, "name": "Example pool", "protocol": "Example protocol",
        "method_id": "defi-lending", "asset": "TEST", "chain": "Ethereum",
        "source_url": "https://example.org/docs", "checked_on": "2026-12-10",
        "observed_apr_pct": 5.0, "reward_source": "Borrower interest",
        "withdrawal_terms": "Subject to pool liquidity",
        "risk_notes": "Smart-contract and liquidity risk",
    }
    value.update(overrides)
    return value


def observation(**overrides):
    value = {
        "card_name": "Example pool", "protocol": "Example protocol",
        "asset": "TEST", "method": "defi-lending",
        "observed_on": "2026-12-18", "apr_pct": 5.0,
    }
    value.update(overrides)
    return value


def test_complete_card_gets_full_documentation_score():
    rows = build_protocol_research_scorecard(
        [card()], [observation()], today=date(2026, 12, 19)
    )
    assert rows[0]["Documentation score"] == 100
    assert rows[0]["Status"] == "Well documented"
    assert rows[0]["APR observations"] == 1
    assert rows[0]["Latest APR observation"] == "2026-12-18"


def test_missing_documentation_reduces_score_and_lists_gaps():
    rows = build_protocol_research_scorecard(
        [card(chain="", reward_source="", withdrawal_terms="", risk_notes="",
              observed_apr_pct=None, checked_on="2026-01-01")],
        today=date(2026, 12, 19),
    )
    row = rows[0]
    assert row["Documentation score"] < 50
    assert row["Status"] == "Sparse documentation"
    assert "Network / chain" in row["Missing research"]
    assert "Withdrawal / lock-up terms" in row["Missing research"]
    assert "Refresh the source" in row["Missing research"]


def test_apr_history_matches_exact_card_identity_only():
    rows = build_protocol_research_scorecard(
        [card(observed_apr_pct=None)],
        [observation(protocol="Different protocol")],
        today=date(2026, 12, 19),
    )
    assert rows[0]["APR observations"] == 0
    assert rows[0]["Score breakdown"]["rate_evidence"] == 0


def test_scorecard_validates_cards_and_limits_count():
    with pytest.raises(ValueError):
        build_protocol_research_scorecard([card(source_url="not a url")])
    with pytest.raises(ValueError):
        build_protocol_research_scorecard([card()] * 51)
    with pytest.raises(ValueError):
        build_protocol_research_scorecard([card()], apr_observations={})


def test_source_freshness_bands_are_deterministic():
    rows = build_protocol_research_scorecard(
        [card(checked_on=(date(2026, 12, 19) - timedelta(days=60)).isoformat())],
        today=date(2026, 12, 19),
    )
    assert rows[0]["Score breakdown"]["freshness"] == 6
