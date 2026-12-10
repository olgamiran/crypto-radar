from datetime import date

import pytest

from crypto_radar.experiment_history import (
    build_experiment_record, compare_experiment_records, import_experiment_history,
)
from crypto_radar.opportunities import build_virtual_income_snapshots


def make_snapshots(name, apr, principal=1000, months=12):
    card = {
        "version": 1, "name": name, "protocol": name, "method_id": "defi-lending",
        "asset": "TEST", "chain": "Testnet", "source_url": "https://example.org/docs",
        "checked_on": date.today().isoformat(), "observed_apr_pct": apr,
        "reward_source": "Interest", "withdrawal_terms": "Liquidity dependent",
        "risk_notes": "Smart contract risk",
    }
    return build_virtual_income_snapshots(card, principal, months)


def test_experiment_record_contains_baseline_and_combined_stress():
    baseline, stress = make_snapshots("Protocol A", 8)
    record = build_experiment_record("Protocol A", baseline, stress)
    assert record["card_name"] == "Protocol A"
    assert record["principal"] == 1000
    assert record["months"] == 12
    assert record["baseline_ending_value"] > 0
    assert record["stress_ending_value"] < record["baseline_ending_value"]
    assert record["source_url"] == "https://example.org/docs"


def test_comparison_only_returns_groups_with_matching_principal_and_term():
    records = []
    for name, apr in [("A", 5), ("B", 8)]:
        baseline, stress = make_snapshots(name, apr)
        records.append(build_experiment_record(name, baseline, stress))
    baseline, stress = make_snapshots("C", 10, principal=2000)
    records.append(build_experiment_record("C", baseline, stress))
    rows = compare_experiment_records(records)
    assert len(rows) == 2
    assert {row["Opportunity"] for row in rows} == {"A", "B"}
    assert {row["Virtual principal ($)"] for row in rows} == {1000}


def test_experiment_record_rejects_mismatched_baseline_and_stress():
    baseline, _ = make_snapshots("A", 5)
    _, stress = make_snapshots("A", 5, principal=2000)
    with pytest.raises(ValueError, match="same principal"):
        build_experiment_record("A", baseline, stress)


def test_experiment_comparison_rejects_malformed_or_oversized_history():
    with pytest.raises(ValueError, match="missing or unknown"):
        compare_experiment_records([{"version": 1}])
    with pytest.raises(ValueError, match="at most 200"):
        compare_experiment_records([{}] * 201)


def test_experiment_history_json_roundtrip_and_merge_skips_duplicates():
    baseline, stress = make_snapshots("Protocol A", 8)
    record = build_experiment_record("Protocol A", baseline, stress)
    backup = {"version": 1, "experiments": [record]}
    restored = import_experiment_history(backup)
    assert restored == [record]
    merged = import_experiment_history(backup, restored)
    assert merged == [record]


def test_experiment_history_import_merges_distinct_runs_and_enforces_limit():
    a_base, a_stress = make_snapshots("Protocol A", 8)
    b_base, b_stress = make_snapshots("Protocol B", 9)
    a = build_experiment_record("Protocol A", a_base, a_stress)
    b = build_experiment_record("Protocol B", b_base, b_stress)
    assert len(import_experiment_history({"version": 1, "experiments": [b]}, [a])) == 2
    with pytest.raises(ValueError, match="200"):
        import_experiment_history({"version": 1, "experiments": [a] * 201})


def test_experiment_history_import_rejects_bad_schema_and_tampered_values():
    baseline, stress = make_snapshots("Protocol A", 8)
    record = build_experiment_record("Protocol A", baseline, stress)
    with pytest.raises(ValueError, match="Unsupported"):
        import_experiment_history({"version": 2, "experiments": [record]})
    with pytest.raises(ValueError, match="numeric"):
        import_experiment_history({
            "version": 1, "experiments": [{**record, "baseline_ending_value": float("nan")}]
        })
    with pytest.raises(ValueError, match="unknown fields"):
        import_experiment_history({
            "version": 1, "experiments": [{**record, "admin": True}]
        })
