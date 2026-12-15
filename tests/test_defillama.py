from datetime import date, datetime, time, timezone
import json
import pytest
from crypto_radar.defillama import fetch_apy_history

POOL = "747c1d2a-c668-4682-b9f9-296708a3dd90"

class FakeResponse:
    status = 200
    def __init__(self, payload): self.payload = payload
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return json.dumps(self.payload).encode("utf-8")

def fake_opener(payload, seen):
    def opener(request, timeout):
        seen["url"] = request.full_url
        seen["key"] = request.get_header("X-api-key")
        seen["timeout"] = timeout
        return FakeResponse(payload)
    return opener

def test_fetches_daily_apy_and_keeps_source_and_tvl():
    seen = {}
    payload = {"data": [
        {"date": "2026-12-10", "apy": {"avg_1d": 4.25, "avg_7d": 4.1}, "tvl_usd": 1000},
        {"date": "2026-12-11", "apy": {"avg_1d": 4.5}, "tvl_usd": 1200},
    ]}
    rows = fetch_apy_history(POOL, "secret-key", "30d", opener=fake_opener(payload, seen))
    assert [row["apy_pct"] for row in rows] == [4.25, 4.5]
    assert rows[-1]["tvl_usd"] == 1200
    assert rows[0]["metric"] == "APY 1-day average"
    assert "/yields/v2/earn/" in rows[0]["source_url"]
    assert seen["key"] == "secret-key" and "range=30d" in seen["url"]

def test_supports_timestamp_and_deduplicates_same_day():
    today = int(datetime.combine(date.today(), time(), tzinfo=timezone.utc).timestamp())
    payload = {"data": [
        {"timestamp": today, "apy": {"avg_1d": 3.0}},
        {"date": date.today().isoformat(), "apy": {"avg_1d": 3.5}},
    ]}
    rows = fetch_apy_history(POOL, "key", opener=fake_opener(payload, {}))
    assert len(rows) == 1 and rows[0]["apy_pct"] == 3.5

@pytest.mark.parametrize("pool,key,period", [("not-a-uuid", "key", "90d"), (POOL, "", "90d"), (POOL, "key", "7d")])
def test_rejects_invalid_inputs(pool, key, period):
    with pytest.raises(ValueError):
        fetch_apy_history(pool, key, period, opener=fake_opener({"data": []}, {}))

def test_rejects_unexpected_or_empty_response():
    with pytest.raises(ValueError, match="Unexpected"):
        fetch_apy_history(POOL, "key", opener=fake_opener([], {}))
    with pytest.raises(ValueError, match="No valid"):
        fetch_apy_history(POOL, "key", opener=fake_opener({"data": [{"date": date.today().isoformat(), "apy": None}]}, {}))


def test_searches_earn_pool_catalogue_with_filters_and_pagination():
    seen = {}
    payload = {"data": [{
        "pool": POOL, "poolMeta": "USDC Lending", "project": "aave-v3",
        "chain": "Ethereum", "symbol": "USDC", "tvl_usd": 250000,
        "apy": {"current": {"total": 4.2}, "avg_7d": {"total": 4.1},
                "avg_30d": {"total": 3.9}},
        "underlying_tokens": [{"symbol": "USDC"}], "stablecoin": True,
    }], "pagination": {"page": 2, "limit": 50, "total": 120, "pages": 3}}
    from crypto_radar.defillama import fetch_earn_pools
    result = fetch_earn_pools("secret", protocol="AAVE-V3", chain="Ethereum",
                              min_tvl=100000, page=2, limit=50,
                              opener=fake_opener(payload, seen))
    assert result["total"] == 120 and result["pages"] == 3
    assert result["pools"][0]["apy_current_pct"] == 4.2
    assert result["pools"][0]["apy_30d_pct"] == 3.9
    assert result["pools"][0]["symbol"] == "USDC"
    assert "protocol=aave-v3" in seen["url"] and "chain=ethereum" in seen["url"]
    assert seen["key"] == "secret"


@pytest.mark.parametrize("kwargs", [
    {"min_tvl": -1}, {"page": 0}, {"limit": 301}, {"limit": True},
])
def test_catalogue_rejects_invalid_pagination_and_tvl(kwargs):
    from crypto_radar.defillama import fetch_earn_pools
    with pytest.raises(ValueError):
        fetch_earn_pools("key", **kwargs)


def test_catalogue_rejects_bad_response():
    from crypto_radar.defillama import fetch_earn_pools
    with pytest.raises(ValueError, match="catalogue"):
        fetch_earn_pools("key", opener=fake_opener({"unexpected": []}, {}))
