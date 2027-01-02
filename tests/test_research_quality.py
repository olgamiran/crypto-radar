from datetime import date

from crypto_radar.research_quality import build_research_quality_report


def make_card(**changes):
    card = {
        "version": 1, "method_id": "defi-lending", "name": "Example pool",
        "protocol": "Example", "asset": "ETH", "chain": "Ethereum",
        "source_url": "https://example.com", "checked_on": "2027-01-01",
        "reward_source": "Borrowers", "withdrawal_terms": "Flexible",
        "risk_notes": "Smart contract risk", "observed_apr_pct": 5.0,
    }
    card.update(changes)
    return card


def test_quality_report_counts_complete_documentation_and_fresh_source():
    report = build_research_quality_report(
        {"yield_opportunity_cards": [make_card()]}, today=date(2027, 1, 2)
    )
    assert report["summary"]["documentation_completeness_pct"] == 100.0
    assert report["summary"]["source_freshness"]["Fresh"] == 1
    assert report["cards"][0]["Missing documentation"] == ""


def test_quality_report_lists_missing_fields_without_treating_apr_as_required():
    card = make_card(chain="", reward_source="", observed_apr_pct=None)
    report = build_research_quality_report(
        {"yield_opportunity_cards": [card]}, today=date(2027, 1, 2)
    )
    assert report["summary"]["documentation_completeness_pct"] == 50.0
    assert report["summary"]["missing_documentation_by_field"]["Network / chain"] == 1
    assert report["cards"][0]["Observed APR recorded"] is False


def test_quality_report_handles_empty_and_malformed_collections():
    report = build_research_quality_report(
        {"yield_opportunity_cards": "not-a-list"}, today=date(2027, 1, 2)
    )
    assert report["summary"]["opportunity_cards"] == 0
    assert report["summary"]["documentation_completeness_pct"] is None
    assert report["summary"]["errors"] >= 1


def test_quality_report_is_read_only():
    state = {"yield_opportunity_cards": [make_card()]}
    before = repr(state)
    build_research_quality_report(state, today=date(2027, 1, 2))
    assert repr(state) == before
