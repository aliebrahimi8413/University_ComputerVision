# آزمون‌های گام ۵: API آمار داشبورد
from datetime import datetime, timedelta, timezone

from tests.test_devices import client, new_device, send, token


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat()


def feed(key, items):
    for m in items:
        assert send(key, m).status_code == 201


def test_requires_login():
    assert client.get("/api/stats").status_code == 401
    assert client.get("/api/stats", headers={"X-API-Key": "abc.def"}).status_code == 401


def test_all_roles_can_read():
    for u in ("dadmin", "doperator", "dviewer"):
        assert client.get("/api/stats", headers=token(u)).status_code == 200


def test_totals_and_configs():
    d = new_device("st-a")
    now = datetime.now(timezone.utc)
    feed(d["api_key"], [
        {"method": "ORB", "found": True, "cx": 1, "cy": 1, "ms": 10, "score": 0.8, "quant_level": 16},
        {"method": "ORB", "found": True, "cx": 1, "cy": 1, "ms": 30, "score": 0.6, "quant_level": 16},
        {"method": "ORB", "found": False, "ms": 20, "quant_level": 16},
        {"method": "SIFT", "found": True, "cx": 1, "cy": 1, "ms": 100, "score": 0.9},
    ])
    r = client.get("/api/stats", headers=token("dviewer"), params={"device_id": d["id"]}).json()
    t = r["totals"]
    assert (t["total"], t["found"], t["not_found"]) == (4, 3, 1)
    assert t["success_rate"] == 0.75
    assert t["avg_ms"] == 40 and t["p50_ms"] in (20, 30) and t["p95_ms"] == 100
    assert t["avg_score"] == round((0.8 + 0.6 + 0.9) / 3, 3)
    orb = next(c for c in r["configs"] if c["method"] == "ORB")
    assert orb["total"] == 3 and orb["found"] == 2 and orb["quant_level"] == 16 and orb["avg_ms"] == 20
    assert r["configs"][0]["method"] == "ORB"                    # بیشترین تعداد اول
    assert sum(r["ms_histogram"]["counts"]) == 4
    assert sum(p["found"] + p["not_found"] for p in r["timeline"]) == 4
    assert r["truncated"] is False


def test_empty_range():
    d = new_device("st-empty")
    r = client.get("/api/stats", headers=token("dviewer"), params={"device_id": d["id"]}).json()
    assert r["totals"]["total"] == 0 and r["totals"]["success_rate"] is None
    assert r["timeline"] == [] and r["ms_histogram"]["counts"] == []
    assert len(r["devices"]) == 1 and r["devices"][0]["total"] == 0


def test_date_filter_uses_event_time():
    d = new_device("st-b")
    now = datetime.now(timezone.utc)
    feed(d["api_key"], [
        {"method": "ORB", "found": True, "cx": 1, "cy": 1, "captured_at": iso(now - timedelta(hours=5))},
        {"method": "ORB", "found": True, "cx": 1, "cy": 1},
    ])
    r = client.get("/api/stats", headers=token("dviewer"),
                   params={"device_id": d["id"], "date_from": iso(now - timedelta(hours=1))}).json()
    assert r["totals"]["total"] == 1


def test_timeline_hourly_fills_gaps_and_respects_tz_offset():
    d = new_device("st-c")
    now = datetime.now(timezone.utc)
    feed(d["api_key"], [
        {"method": "ORB", "found": True, "cx": 1, "cy": 1, "captured_at": iso(now - timedelta(hours=3))},
        {"method": "ORB", "found": False, "captured_at": iso(now - timedelta(minutes=2))},
    ])
    p = {"device_id": d["id"], "date_from": iso(now - timedelta(hours=6)), "date_to": iso(now), "tz_offset": 210}
    r = client.get("/api/stats", headers=token("dviewer"), params=p).json()
    assert r["bucket"] == "hour"
    assert any(x["found"] == 0 and x["not_found"] == 0 for x in r["timeline"])      # ساعت‌های خالی هم هست
    for x in r["timeline"]:                                                          # مرز ساعت محلی ۳:۳۰+ = ۳۰ دقیقه UTC
        assert datetime.fromisoformat(x["start"].replace("Z", "+00:00")).minute == 30
    assert sum(x["found"] + x["not_found"] for x in r["timeline"]) == 2


def test_long_range_uses_daily_buckets():
    d = new_device("st-d")
    now = datetime.now(timezone.utc)
    r = client.get("/api/stats", headers=token("dviewer"),
                   params={"device_id": d["id"], "date_from": iso(now - timedelta(days=10))}).json()
    assert r["bucket"] == "day"


def test_devices_listing_and_validation():
    r = client.get("/api/stats", headers=token("dviewer")).json()
    assert all({"id", "name", "online", "total"} <= set(x) for x in r["devices"])
    assert client.get("/api/stats", headers=token("dviewer"), params={"tz_offset": 99999}).status_code == 422
    assert client.get("/api/stats", headers=token("dviewer"), params={"device_id": "x"}).status_code == 422
