from crypto_radar.pool_events import add_pool_events, export_pool_events, import_pool_events


def alert(kind="APY decrease", stamp="2026-12-20T12:00:00+00:00"):
    return {
        "pool_id": "12345678-1234-1234-1234-123456789abc",
        "pool": "Example · Ethereum · USDC",
        "type": kind,
        "previous": 8.0,
        "latest": 5.5,
        "change": -2.5,
        "message": "APY fell by 2.50 percentage points.",
        "observed_at": stamp,
    }


def test_add_events_and_deduplicate_same_pool_type_timestamp():
    rows = add_pool_events([], [alert(), alert()])
    assert len(rows) == 1
    assert rows[0]["type"] == "APY decrease"
    assert rows[0]["change"] == -2.5


def test_distinct_event_types_or_timestamps_are_kept():
    rows = add_pool_events([], [
        alert(),
        alert("TVL decrease"),
        alert(stamp="2026-12-21T12:00:00+00:00"),
    ])
    assert len(rows) == 3


def test_export_import_round_trip_and_merge():
    rows = add_pool_events([], [alert()])
    payload = __import__("json").loads(export_pool_events(rows))
    restored = import_pool_events(payload)
    merged = import_pool_events(payload, restored)
    assert len(restored) == len(merged) == 1
    assert restored[0]["event_id"] == rows[0]["event_id"]


def test_reject_invalid_event_type_and_timezone():
    import pytest
    with pytest.raises(ValueError):
        add_pool_events([], [alert("Protocol hacked")])
    bad = alert()
    bad["observed_at"] = "2026-12-20T12:00:00"
    with pytest.raises(ValueError):
        add_pool_events([], [bad])


def test_reject_unsupported_backup():
    import pytest
    with pytest.raises(ValueError):
        import_pool_events({"version": 2, "events": []})
