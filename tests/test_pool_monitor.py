import json
import pytest

from crypto_radar.pool_monitor import (
    add_pool_snapshot, build_pool_snapshot, detect_pool_alerts,
    export_pool_monitor, import_pool_monitor,
)

POOL = "747c1d2a-c668-4682-b9f9-296708a3dd90"

def pool(apy=5.0, tvl=1000.0):
    return {"pool_id": POOL, "name": "USDC pool", "protocol": "aave-v3",
            "chain": "Ethereum", "symbol": "USDC", "apy_current_pct": apy,
            "apy_7d_pct": 4.8, "apy_30d_pct": 4.5, "tvl_usd": tvl,
            "source_url": "https://example.test/catalogue"}

def test_build_snapshot_normalizes_timestamp_and_fields():
    row = build_pool_snapshot(pool(), "2026-12-15T10:00:00+02:00")
    assert row["observed_at"] == "2026-12-15T08:00:00+00:00"
    assert row["apy_current_pct"] == 5.0
    assert row["tvl_usd"] == 1000.0

def test_add_replaces_exact_duplicate():
    rows = add_pool_snapshot([], pool(), "2026-12-15T08:00:00+00:00")
    rows = add_pool_snapshot(rows, pool(apy=4.5), "2026-12-15T08:00:00+00:00")
    assert len(rows) == 1 and rows[0]["apy_current_pct"] == 4.5

def test_detects_apy_and_tvl_drops_between_latest_two():
    rows = add_pool_snapshot([], pool(apy=5, tvl=1000), "2026-12-14T08:00:00+00:00")
    rows = add_pool_snapshot(rows, pool(apy=3.5, tvl=700), "2026-12-15T08:00:00+00:00")
    alerts = detect_pool_alerts(rows, apy_drop_pp=1, tvl_drop_pct=20)
    assert {a["type"] for a in alerts} == {"APY decrease", "TVL decrease"}
    assert next(a for a in alerts if a["type"] == "APY decrease")["change"] == -1.5

def test_missing_or_zero_baseline_does_not_create_false_alert():
    rows = add_pool_snapshot([], pool(apy=0, tvl=0), "2026-12-14T08:00:00+00:00")
    rows = add_pool_snapshot(rows, pool(apy=0, tvl=0), "2026-12-15T08:00:00+00:00")
    assert detect_pool_alerts(rows) == []

def test_json_backup_round_trip_and_deduplication():
    rows = add_pool_snapshot([], pool(), "2026-12-15T08:00:00+00:00")
    payload = json.loads(export_pool_monitor(rows))
    restored = import_pool_monitor(payload, rows)
    assert restored == rows

def test_rejects_bad_pool_id_and_bad_backup():
    with pytest.raises(ValueError):
        build_pool_snapshot({**pool(), "pool_id": "bad"})
    with pytest.raises(ValueError, match="Unsupported"):
        import_pool_monitor({"version": 2, "snapshots": []})
