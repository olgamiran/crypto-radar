from crypto_radar.research_portfolio import build_research_portfolio, summarize_research_portfolio


def card(name, protocol, asset="USDC"):
    return {"name": name, "protocol": protocol, "asset": asset,
            "method_id": "lending", "chain": "Ethereum",
            "checked_on": "2026-12-01", "source_url": "https://example.com"}


def test_consolidates_status_records_and_sorts_by_priority():
    rows = build_research_portfolio(
        [card("A", "Alpha"), card("B", "Beta")],
        source_rows=[{"Opportunity": "A", "Protocol": "Alpha", "Asset": "USDC", "Status": "Stale"}],
        scorecard_rows=[{"Opportunity": "A", "Protocol": "Alpha", "Asset": "USDC",
                         "Documentation score": 42, "Status": "Sparse documentation"}],
        priority_rows=[
            {"Opportunity": "A", "Protocol": "Alpha", "Asset": "USDC", "Priority score": 75, "Priority": "High"},
            {"Opportunity": "B", "Protocol": "Beta", "Asset": "USDC", "Priority score": 0, "Priority": "No immediate flag"},
        ],
        change_rows=[{"item": "A", "protocol": "Alpha", "asset": "USDC", "metric": "APR"}],
        review_notes=[{"opportunity": "A", "protocol": "Alpha", "asset": "USDC", "reviewed_on": "2026-12-20"}],
    )
    assert rows[0]["Opportunity"] == "A"
    assert rows[0]["Source status"] == "Stale"
    assert rows[0]["Documentation score"] == 42
    assert rows[0]["Change records"] == 1
    assert rows[0]["Manual review notes"] == 1
    assert rows[0]["Latest manual review"] == "2026-12-20"
    assert rows[1]["Source status"] == "Not tracked"


def test_records_for_different_assets_do_not_mix():
    rows = build_research_portfolio(
        [card("Lending", "Example", "USDC")],
        change_rows=[{"item": "Lending", "protocol": "Example", "asset": "ETH"}],
        review_notes=[{"opportunity": "Lending", "protocol": "Example", "asset": "ETH"}],
    )
    assert rows[0]["Change records"] == 0
    assert rows[0]["Manual review notes"] == 0


def test_summary_counts_statuses():
    rows = build_research_portfolio(
        [card("A", "Alpha")],
        source_rows=[{"Opportunity": "A", "Protocol": "Alpha", "Asset": "USDC", "Status": "Fresh"}],
        priority_rows=[{"Opportunity": "A", "Protocol": "Alpha", "Asset": "USDC",
                        "Priority score": 10, "Priority": "Low"}],
    )
    summary = summarize_research_portfolio(rows)
    assert summary["total"] == 1
    assert summary["priorities"]["Low"] == 1
    assert summary["sources"]["Fresh"] == 1


def test_limits_and_invalid_collections_raise():
    import pytest
    with pytest.raises(ValueError):
        build_research_portfolio([card("A", "Alpha")] * 51)
    with pytest.raises(ValueError):
        build_research_portfolio([card("A", "Alpha")], change_rows="invalid")
