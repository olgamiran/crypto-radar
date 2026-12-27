from datetime import date

import pytest

from crypto_radar.research_priority import build_research_priority_queue


def card(name="Lending", protocol="Example", asset="USDC", **extra):
    return {
        "name": name, "protocol": protocol, "asset": asset,
        "chain": "Ethereum", "source_url": "https://example.com",
        "reward_source": "Borrower interest", "withdrawal_terms": "Variable",
        "risk_notes": "Smart contract risk", **extra,
    }


def test_stale_source_and_changes_raise_priority():
    rows = build_research_priority_queue(
        [card()],
        source_rows=[{"Opportunity": "Lending", "Protocol": "Example",
                      "Asset": "USDC", "Status": "Stale"}],
        change_rows=[{"metric": "APR", "protocol": "Example", "item": "Lending",
                      "asset": "USDC"}],
        today=date(2026, 12, 27),
    )
    assert rows[0]["Priority score"] == 45
    assert rows[0]["Priority"] == "Medium"
    assert "Source is stale" in rows[0]["Reasons"]


def test_documentation_gaps_are_counted_and_prioritized():
    rows = build_research_priority_queue(
        [card(chain="", reward_source="", withdrawal_terms="", risk_notes="")]
    )
    assert rows[0]["Documentation gaps"] == 4
    assert rows[0]["Priority score"] == 20
    assert rows[0]["Priority"] == "Low"


def test_changes_match_protocol_and_asset_without_mixing_assets():
    rows = build_research_priority_queue(
        [card()],
        change_rows=[
            {"metric": "APR", "protocol": "Example", "item": "Lending", "asset": "ETH"},
        ],
    )
    assert rows[0]["Change records"] == 0
    assert rows[0]["Priority score"] == 0


def test_multiple_cards_are_sorted_by_score():
    rows = build_research_priority_queue(
        [card("Fresh", protocol="A"), card("Stale", protocol="B")],
        source_rows=[
            {"Opportunity": "Stale", "Protocol": "B", "Asset": "USDC", "Status": "Stale"}
        ],
    )
    assert rows[0]["Opportunity"] == "Stale"


def test_invalid_inputs_and_limits_raise():
    with pytest.raises(ValueError):
        build_research_priority_queue([card()] * 51)
    with pytest.raises(ValueError):
        build_research_priority_queue([card()], change_rows="invalid")
