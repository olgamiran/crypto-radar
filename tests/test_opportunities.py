import json
from datetime import date, timedelta

import pytest

from crypto_radar.opportunities import (
    build_opportunity_table, opportunity_card_quality, validate_opportunity_card,
)


def sample_card():
    return {
        "version": 1, "name": "Example pool", "protocol": "Example protocol",
        "method_id": "defi-lending", "asset": "TEST", "chain": "Testnet",
        "source_url": "https://example.org/docs", "checked_on": "2026-01-01",
        "observed_apr_pct": None, "reward_source": "Borrower interest",
        "withdrawal_terms": "Subject to pool liquidity",
        "risk_notes": "Smart-contract risk",
    }


def test_card_roundtrip_and_table():
    restored = validate_opportunity_card(json.loads(json.dumps(sample_card())))
    assert restored["observed_apr_pct"] is None
    assert opportunity_card_quality(restored)["complete_fields"] == 4
    rows = build_opportunity_table([restored])
    assert rows[0]["Method"] == "defi-lending"
    assert rows[0]["Documented fields"] == "4/5"


def test_card_rejects_missing_source_and_invalid_apr():
    card = sample_card()
    with pytest.raises(ValueError):
        validate_opportunity_card({**card, "source_url": "not-a-url"})
    with pytest.raises(ValueError):
        validate_opportunity_card({**card, "observed_apr_pct": float("nan")})
    with pytest.raises(ValueError):
        validate_opportunity_card({**card, "method_id": "unknown"})


def test_card_rejects_future_dates_and_credentials_in_url():
    card = sample_card()
    future = (date.today() + timedelta(days=1)).isoformat()
    with pytest.raises(ValueError):
        validate_opportunity_card({**card, "checked_on": future})
    with pytest.raises(ValueError):
        validate_opportunity_card({**card, "source_url": "https://user:password@example.org"})


def test_card_table_limits_entries():
    with pytest.raises(ValueError):
        build_opportunity_table([sample_card()] * 51)

def test_opportunity_card_builds_replayable_baseline_and_stress_snapshots():
    from crypto_radar.opportunities import build_virtual_income_snapshots
    from crypto_radar.income import evaluate_income_snapshot

    card = sample_card()
    card["observed_apr_pct"] = 6.5
    baseline, stress = build_virtual_income_snapshots(
        card, principal=1000, months=12, fee_pct=0.5,
        price_change_pct=-10, apr_cut_pct=50,
        price_shock_pct=-30, loss_haircut_pct=25,
    )
    assert baseline["kind"] == "comparison"
    assert stress["kind"] == "stress"
    assert baseline["inputs"]["methods"][0]["apr_pct"] == 6.5
    assert baseline["research"]["assumption_source"] == card["source_url"]
    base_result = evaluate_income_snapshot(baseline)[0]
    stress_rows = evaluate_income_snapshot(stress)
    combined = next(row for row in stress_rows if row["Scenario"] == "Combined shocks")
    assert combined["Virtual ending value ($)"] < base_result["Virtual ending value ($)"]


def test_opportunity_simulation_requires_observed_apr_and_validates_inputs():
    from crypto_radar.opportunities import build_virtual_income_snapshots

    card = sample_card()
    with pytest.raises(ValueError, match="observed APR"):
        build_virtual_income_snapshots(card, 1000, 12)
    card["observed_apr_pct"] = 5
    with pytest.raises(ValueError):
        build_virtual_income_snapshots(card, -1, 12)
