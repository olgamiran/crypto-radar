"""Session-scoped history and fair comparison for virtual opportunity experiments."""
from __future__ import annotations

from datetime import datetime, timezone
from crypto_radar.income import evaluate_income_snapshot, validate_income_snapshot


def build_experiment_record(card_name: str, baseline: dict, stress: dict) -> dict:
    if not isinstance(card_name, str) or not card_name.strip() or len(card_name) > 160:
        raise ValueError("Experiment name must contain 1–160 characters.")
    base = validate_income_snapshot(baseline)
    shock = validate_income_snapshot(stress)
    if base["kind"] != "comparison" or shock["kind"] != "stress":
        raise ValueError("An experiment requires one baseline comparison and one stress snapshot.")
    base_inputs, stress_inputs = base["inputs"], shock["inputs"]
    if (base_inputs["principal"] != stress_inputs["principal"]
            or base_inputs["months"] != stress_inputs["months"]
            or base_inputs["methods"] != stress_inputs["methods"]):
        raise ValueError("Baseline and stress assumptions must use the same principal, term and method.")
    base_rows = evaluate_income_snapshot(base)
    stress_rows = evaluate_income_snapshot(shock)
    baseline_value = float(base_rows[0]["Virtual ending value ($)"])
    combined = next((row for row in stress_rows if row["Scenario"] == "Combined shocks"), None)
    if combined is None:
        raise ValueError("Stress snapshot is missing its combined-shocks result.")
    method = base_inputs["methods"][0]
    return {
        "version": 1,
        "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "card_name": card_name.strip(),
        "method": method["method"],
        "asset_price_change_pct": float(method["price_change_pct"]),
        "apr_pct": float(method["apr_pct"]),
        "principal": float(base_inputs["principal"]),
        "months": int(base_inputs["months"]),
        "fee_pct": float(method["fee_pct"]),
        "baseline_ending_value": baseline_value,
        "stress_ending_value": float(combined["Virtual ending value ($)"]),
        "baseline_return_pct": (baseline_value / float(base_inputs["principal"]) - 1) * 100,
        "stress_return_pct": (float(combined["Virtual ending value ($)"]) / float(base_inputs["principal"]) - 1) * 100,
        "source_url": base.get("research", {}).get("assumption_source", ""),
        "checked_on": base.get("research", {}).get("checked_on", ""),
        "withdrawal_terms": base.get("research", {}).get("withdrawal_terms", ""),
        "risk_notes": base.get("research", {}).get("risk_notes", ""),
        "stress_apr_cut_pct": float(stress_inputs["apr_cut_pct"]),
        "stress_price_shock_pct": float(stress_inputs["price_shock_pct"]),
        "stress_loss_haircut_pct": float(stress_inputs["loss_haircut_pct"]),
    }


def compare_experiment_records(records: list[dict]) -> list[dict]:
    if not isinstance(records, list) or len(records) > 200:
        raise ValueError("Experiment history must contain at most 200 records.")
    validated = []
    required = {
        "card_name", "method", "principal", "months", "baseline_ending_value",
        "stress_ending_value", "baseline_return_pct", "stress_return_pct",
    }
    for record in records:
        if not isinstance(record, dict) or record.get("version") != 1 or not required.issubset(record):
            raise ValueError("Invalid experiment history record.")
        validated.append(record)
    groups: dict[tuple[float, int], list[dict]] = {}
    for record in validated:
        key = (float(record["principal"]), int(record["months"]))
        groups.setdefault(key, []).append(record)
    rows = []
    for (principal, months), group in groups.items():
        if len(group) < 2:
            continue
        for item in group:
            rows.append({
                "Opportunity": item["card_name"],
                "Method": item["method"],
                "Virtual principal ($)": principal,
                "Term (months)": months,
                "Assumed APR (%)": item.get("apr_pct"),
                "Baseline ending ($)": item["baseline_ending_value"],
                "Baseline return (%)": item["baseline_return_pct"],
                "Combined stress ending ($)": item["stress_ending_value"],
                "Stress return (%)": item["stress_return_pct"],
                "Source": item.get("source_url", ""),
                "Checked on": item.get("checked_on", ""),
            })
    return rows
