# آزمون‌های گام ۳: زمان ثبت دستگاه، حذف تکراری، مهاجمت پایگاه‌داده
import os
import tempfile
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, inspect, text

from app.database import upgrade_schema
from tests.test_devices import client, new_device, send, token


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat()


def meta(**kw):
    m = {"method": "ORB", "found": True, "cx": 1, "cy": 2}
    m.update(kw)
    return m


def test_captured_at_becomes_event_time():
    key = new_device("s3-a")["api_key"]
    t = datetime.now(timezone.utc) - timedelta(hours=2)
    r = send(key, meta(captured_at=iso(t)))
    assert r.status_code == 201, r.text
    j = r.json()
    assert abs(datetime.fromisoformat(j["time"].replace("Z", "+00:00")) - t) < timedelta(seconds=1)
    assert j["received_at"] > j["time"]


def test_captured_at_timezone_converted_to_utc():
    key = new_device("s3-b")["api_key"]
    t = datetime.now(timezone.utc) - timedelta(hours=1)
    tehran = t.astimezone(timezone(timedelta(hours=3, minutes=30)))
    j = send(key, meta(captured_at=tehran.isoformat())).json()
    assert abs(datetime.fromisoformat(j["time"].replace("Z", "+00:00")) - t) < timedelta(seconds=1)


def test_naive_captured_at_rejected():
    key = new_device("s3-c")["api_key"]
    r = send(key, meta(captured_at="2026-12-14T10:00:00"))
    assert r.status_code == 422


def test_bad_device_clock_is_dropped_not_rejected():
    key = new_device("s3-d")["api_key"]
    for bad in (datetime.now(timezone.utc) + timedelta(days=3), datetime.now(timezone.utc) - timedelta(days=30)):
        r = send(key, meta(captured_at=iso(bad)))
        assert r.status_code == 201
        assert r.json()["time"] == r.json()["received_at"]      # به زمان سرور برگشت


def test_listing_sorted_and_filtered_by_event_time():
    d = new_device("s3-e")
    now = datetime.now(timezone.utc)
    old = send(d["api_key"], meta(captured_at=iso(now - timedelta(hours=5)))).json()["id"]
    new = send(d["api_key"]).json()["id"]               # بدون captured_at: زمان دریافت (الان)
    h = token("dviewer")
    items = client.get("/api/detections", headers=h, params={"device_id": d["id"]}).json()["items"]
    assert [i["id"] for i in items] == [new, old]
    # فیلتر: فقط ۳ ساعت اخیر؛ تشخیص قدیمی صف‌شده نباید بیاید
    r = client.get("/api/detections", headers=h, params={"device_id": d["id"], "date_from": iso(now - timedelta(hours=3))})
    assert [i["id"] for i in r.json()["items"]] == [new]


def test_client_uid_dedup():
    key = new_device("s3-f")["api_key"]
    m = meta(client_uid="11111111-2222-3333-4444-555555555555")
    r1 = send(key, m, image=b"\x89PNG\r\n\x1a\n" + b"\0" * 40)
    r2 = send(key, m, image=b"\x89PNG\r\n\x1a\n" + b"\0" * 40)
    assert r1.status_code == 201 and r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]
    total = client.get("/api/detections", headers=token("dviewer"), params={"device_id": r1.json()["device_id"]}).json()["total"]
    assert total == 1


def test_same_uid_different_devices_allowed():
    uid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    k1, k2 = new_device("s3-g")["api_key"], new_device("s3-h")["api_key"]
    assert send(k1, meta(client_uid=uid)).status_code == 201
    assert send(k2, meta(client_uid=uid)).status_code == 201


def test_client_uid_validation():
    key = new_device("s3-i")["api_key"]
    assert send(key, meta(client_uid="x")).status_code == 422
    assert send(key, meta(client_uid="../../etc/passwd")).status_code == 422


def test_upgrade_old_database():
    # پایگاه‌داده‌ی گام ۲ (بدون ستون‌های جدید) باید بدون پاک شدن داده ارتقا یابد
    path = os.path.join(tempfile.mkdtemp(), "old.db")
    eng = create_engine("sqlite:///" + path)
    with eng.begin() as c:
        c.execute(text("CREATE TABLE detections (id INTEGER PRIMARY KEY, device_id INTEGER, time TIMESTAMP, "
                       "method VARCHAR(30), found BOOLEAN)"))
        c.execute(text("INSERT INTO detections (device_id, time, method, found) VALUES (1, '2026-01-01 00:00:00', 'SIFT', 1)"))
    upgrade_schema(eng)
    upgrade_schema(eng)                                  # اجرای دوباره بی‌خطر است
    cols = {c["name"] for c in inspect(eng).get_columns("detections")}
    assert {"captured_at", "client_uid"} <= cols
    with eng.connect() as c:
        assert c.execute(text("SELECT count(*) FROM detections")).scalar() == 1
