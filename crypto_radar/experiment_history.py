"""Validated, portable history and fair comparison for virtual opportunity experiments."""
from __future__ import annotations

from datetime import date, datetime, timezone
import math
from urllib.parse import urlparse

from crypto_radar.income import evaluate_income_snapshot, validate_income_snapshot

RECORD_FIELDS = {
    "version", "recorded_at", "card_name", "method", "asset_price_change_pct",
    "apr_pct", "principal", "months", "fee_pct", "baseline_ending_value",
    "stress_ending_value", "baseline_return_pct", "stress_return_pct",
    "source_url", "checked_on", "withdrawal_terms", "risk_notes",
    "stress_apr_cut_pct", "stress_price_shock_pct", "stress_loss_haircut_pct",
}


def validate_experiment_record(record: object) -> dict:
    if not isinstance(record, dict) or record.get("version") != 1:
        raise ValueError("Unsupported experiment record format.")
    if set(record) != RECORD_FIELDS:
        raise ValueError("Experiment record has missing or unknown fields.")
    result = {"version": 1}
    recorded_at = record["recorded_at"]
    if not isinstance(recorded_at, str) or len(recorded_at) > 40:
        raise ValueError("Invalid experiment timestamp.")
    try:
        parsed = datetime.fromisoformat(recorded_at.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError
    except ValueError:
        raise ValueError("Experiment timestamp must include a timezone.") from None
    result["recorded_at"] = recorded_at
    for key, limit in (("card_name", 160), ("method", 80), ("source_url", 500),
                       ("checked_on", 10), ("withdrawal_terms", 1000), ("risk_notes", 1000)):
        value = record[key]
        if not isinstance(value, str) or len(value) > limit:
            raise ValueError(f"Invalid experiment field: {key}.")
        if key in ("card_name", "method") and not value.strip():
            raise ValueError(f"Experiment field {key} cannot be empty.")
        result[key] = value.strip()
    if result["source_url"]:
        url = urlparse(result["source_url"])
        if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password:
            raise ValueError("Experiment source must be a valid HTTP(S) URL.")
    if result["checked_on"]:
        try:
            if date.fromisoformat(result["checked_on"]).isoformat() != result["checked_on"]:
                raise ValueError
        except ValueError:
            raise ValueError("Experiment checked_on must use YYYY-MM-DD.") from None
    numeric = (
        "asset_price_change_pct", "apr_pct", "principal", "fee_pct",
        "baseline_ending_value", "stress_ending_value", "baseline_return_pct",
        "stress_return_pct", "stress_apr_cut_pct", "stress_price_shock_pct",
        "stress_loss_haircut_pct",
    )
    for key in numeric:
        value = record[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"Invalid numeric experiment field: {key}.")
        result[key] = float(value)
    months = record["months"]
    if isinstance(months, bool) or not isinstance(months, int) or not 1 <= months <= 60:
        raise ValueError("Experiment duration must be between 1 and 60 months.")
    if result["principal"] <= 0 or result["apr_pct"] < 0 or result["fee_pct"] < 0:
        raise ValueError("Experiment principal must be positive and APR/fee cannot be negative.")
    if result["baseline_ending_value"] < 0 or result["stress_ending_value"] < 0:
        raise ValueError("Experiment ending values cannot be negative.")
    for key in ("stress_apr_cut_pct", "stress_loss_haircut_pct"):
        if not 0 <= result[key] <= 100:
            raise ValueError(f"{key} must be between 0 and 100.")
    if not -100 <= result["stress_price_shock_pct"] <= 0:
        raise ValueError("Stress price shock must be between -100 and 0 percent.")
    result["months"] = months
    return result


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
    research = base.get("research", {})
    return validate_experiment_record({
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
        "source_url": research.get("assumption_source", ""),
        "checked_on": research.get("checked_on", ""),
        "withdrawal_terms": research.get("withdrawal_terms", ""),
        "risk_notes": research.get("risk_notes", ""),
        "stress_apr_cut_pct": float(stress_inputs["apr_cut_pct"]),
        "stress_price_shock_pct": float(stress_inputs["price_shock_pct"]),
        "stress_loss_haircut_pct": float(stress_inputs["loss_haircut_pct"]),
    })


def import_experiment_history(payload: object, existing: list[dict] | None = None) -> list[dict]:
    if not isinstance(payload, dict) or payload.get("version") != 1 or not isinstance(payload.get("experiments"), list):
        raise ValueError("Unsupported experiment history backup. Expected version 1 JSON.")
    incoming = payload["experiments"]
    if len(incoming) > 200:
        raise ValueError("A backup can contain at most 200 experiments.")
    current = [validate_experiment_record(item) for item in (existing or [])]
    restored = [validate_experiment_record(item) for item in incoming]
    merged = current[:]
    seen = {(item["recorded_at"], item["card_name"], item["principal"], item["months"]) for item in current}
    for item in restored:
        identity = (item["recorded_at"], item["card_name"], item["principal"], item["months"])
        if identity not in seen:
            merged.append(item)
            seen.add(identity)
    if len(merged) > 200:
        raise ValueError("Import would exceed the 200-experiment session limit. Export and clear history first.")
    return merged


def compare_experiment_records(records: list[dict]) -> list[dict]:
    if not isinstance(records, list) or len(records) > 200:
        raise ValueError("Experiment history must contain at most 200 records.")
    validated = [validate_experiment_record(record) for record in records]
    groups: dict[tuple[float, int], list[dict]] = {}
    for record in validated:
        key = (record["principal"], record["months"])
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
                "Assumed APR (%)": item["apr_pct"],
                "Baseline ending ($)": item["baseline_ending_value"],
                "Baseline return (%)": item["baseline_return_pct"],
                "Combined stress ending ($)": item["stress_ending_value"],
                "Stress return (%)": item["stress_return_pct"],
                "Source": item["source_url"],
                "Checked on": item["checked_on"],
            })
    return rows
