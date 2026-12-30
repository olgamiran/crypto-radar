from crypto_radar.apr_history import build_apr_observation
from crypto_radar.research_audit import audit_research_data


def card():
    return {
        "version": 1, "method_id": "defi-lending", "name": "Demo pool",
        "protocol": "Demo", "asset": "ETH", "chain": "Ethereum",
        "source_url": "https://example.com", "withdrawal_terms": "Flexible",
        "risk_notes": "Smart contract risk", "reward_source": "Borrowers",
        "checked_on": "2026-01-01", "observed_apr_pct": 5.0,
    }


def test_audit_reports_exact_duplicates_and_collection_counts():
    state = {"yield_opportunity_cards": [card(), card()]}
    report = audit_research_data(state)
    assert report["summary"]["records"] == 2
    assert report["summary"]["duplicates"] == 1
    assert any("Exact duplicate" in row["Issue"] for row in report["findings"])


def test_audit_reports_invalid_card_and_bad_date_in_generic_collection():
    bad = card()
    bad["source_url"] = "not-a-url"
    state = {
        "yield_opportunity_cards": [bad],
        "defillama_pool_events": [{"date": "2026-99-42"}],
    }
    report = audit_research_data(state)
    assert report["summary"]["errors"] >= 2
    assert any(row["Collection"] == "yield_opportunity_cards" for row in report["findings"])
    assert any("Invalid date" in row["Issue"] for row in report["findings"])


def test_audit_flags_conflicting_apr_values_on_same_day():
    source = card()
    first = build_apr_observation(source, 4.0, "2026-01-01", "https://example.com")
    second = build_apr_observation(source, 7.0, "2026-01-01", "https://example.com")
    report = audit_research_data({"apr_observations": [first, second]})
    assert any("Conflicting APR values" in row["Issue"] for row in report["findings"])


def test_audit_is_read_only():
    state = {"yield_opportunity_cards": [card()]}
    before = repr(state)
    audit_research_data(state)
    assert repr(state) == before


def test_non_list_collection_is_reported():
    report = audit_research_data({"apr_observations": "bad"})
    assert report["summary"]["errors"] == 1
