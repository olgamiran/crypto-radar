from datetime import date

import pytest

from crypto_radar.source_tracker import build_source_review_queue, summarize_source_status


def card(name, checked_on="2026-12-01"):
    return {
        "version": 1, "name": name, "protocol": "Protocol " + name,
        "method_id": "defi-lending", "asset": "USDC", "chain": "Ethereum",
        "source_url": "https://example.com/" + name.lower(),
        "checked_on": checked_on, "observed_apr_pct": None,
        "reward_source": "Borrower interest", "withdrawal_terms": "Variable",
        "risk_notes": "Smart contract risk",
    }


def test_fresh_due_and_stale_statuses_and_priority_order():
    rows = build_source_review_queue(
        [card("fresh", "2026-12-20"), card("due", "2026-10-01"),
         card("stale", "2026-08-01")],
        today=date(2026, 12, 23),
    )
    assert [row["Status"] for row in rows] == ["Stale", "Review due", "Fresh"]
    assert rows[0]["Opportunity"] == "stale"
    assert rows[2]["Review due date"] == "2026-12-20"


def test_missing_invalid_and_future_dates_are_distinguished():
    rows = build_source_review_queue(
        [card("missing", ""), card("bad", "not-a-date"),
         card("future", "2026-12-24")],
        today=date(2026, 12, 23),
    )
    by_name = {row["Opportunity"]: row["Status"] for row in rows}
    assert by_name == {"missing": "Missing date", "bad": "Invalid date",
                       "future": "Invalid date"}


def test_custom_thresholds_and_summary():
    rows = build_source_review_queue([card("due", "2026-12-18")],
                                    today=date(2026, 12, 23),
                                    fresh_days=3, stale_days=7)
    assert rows[0]["Status"] == "Review due"
    summary = summarize_source_status(rows)
    assert summary["total"] == 1
    assert summary["Review due"] == 1


@pytest.mark.parametrize("fresh,stale", [(-1, 90), (30, 30), (30, 20)])
def test_invalid_thresholds_raise(fresh, stale):
    with pytest.raises(ValueError):
        build_source_review_queue([], fresh_days=fresh, stale_days=stale)


def test_card_limit_and_invalid_card():
    with pytest.raises(ValueError):
        build_source_review_queue([{}] * 51)
    rows = build_source_review_queue([{"name": "broken"}])
    assert rows[0]["Status"] == "Invalid card"
