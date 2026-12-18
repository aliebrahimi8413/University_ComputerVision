# آزمون کلاینت با سرور ساختگی (بدون شبکه). اجرا: از پوشه‌ی forklift_client دستور  python -m pytest
import json
import sys
import tempfile
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from warehouse_client import WarehouseClient  # noqa: E402


def make(handler, **kw):
    return WarehouseClient("http://srv", "wk_x", spool_dir=tempfile.mkdtemp(), poll_every=0.2, retry_base=0.05, retry_max=0.2,
                           transport=httpx.MockTransport(handler), **kw)


def wait(cond, t=5):
    end = time.time() + t
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


def test_sends_and_clears_queue():
    got = []

    def h(req):
        if req.url.path == "/api/device/config":
            return httpx.Response(200, json={})
        got.append(req)
        return httpx.Response(201, json={})
    wc = make(h)
    wc.send({"method": "ORB", "found": True, "cx": 1.0, "cy": 2.0, "score": float("nan")}, b"\xff\xd8\xff\xe0" + b"0" * 20)
    assert wait(lambda: wc.pending() == 0 and got)
    body = got[0].content
    assert b"captured_at" in body and b"client_uid" in body and b'"score": null' in body
    assert got[0].headers["x-api-key"] == "wk_x"
    wc.close()


def test_offline_then_online_keeps_order_and_uid():
    state = {"up": False, "uids": []}

    def h(req):
        if not state["up"]:
            raise httpx.ConnectError("down")
        if req.url.path == "/api/device/config":
            return httpx.Response(200, json={})
        if req.url.path == "/api/detections":
            body = req.content.decode("latin1")
            state["uids"].append(body.split('"client_uid": "')[1][:36])
        return httpx.Response(201, json={})
    wc = make(h)
    sent = [wc.send({"method": "ORB", "found": False}) for _ in range(3)]
    time.sleep(0.5)
    assert wc.pending() == 3 and not wc.online
    state["up"] = True
    assert wait(lambda: wc.pending() == 0)
    assert state["uids"] == sent
    wc.close()


def test_rejected_goes_to_parking_and_queue_continues():
    def h(req):
        if req.url.path == "/api/device/config":
            return httpx.Response(200, json={})
        return httpx.Response(422, text="bad") if b'"BAD"' in req.content else httpx.Response(201, json={})
    wc = make(h)
    wc.send({"method": "BAD", "found": False})
    wc.send({"method": "ORB", "found": False})
    assert wait(lambda: wc.pending() == 0)
    assert len(list(wc.rejected.glob("*.json"))) == 1
    wc.close()


def test_revoked_key_keeps_queue():
    def h(req):
        return httpx.Response(401, json={"detail": "x"})
    wc = make(h)
    wc.send({"method": "ORB", "found": False})
    assert wait(lambda: wc.auth_failed)
    assert wc.pending() == 1
    wc.close()


def test_queue_limit_drops_oldest():
    wc = make(lambda r: httpx.Response(500), max_queue=3, start=False)
    for i in range(5):
        wc.send({"method": "ORB", "found": False, "quant_level": i})
        time.sleep(0.002)
    items = sorted(wc.spool.glob("*.json"))
    assert len(items) == 3
    assert [json.loads(p.read_text())["quant_level"] for p in items] == [2, 3, 4]


def cfg_handler(state):
    def h(req):
        if req.url.path == "/api/device/config":
            state["applied"].append(req.url.params.get("applied"))
            return httpx.Response(200, json=state["cfg"])
        return httpx.Response(201, json={})
    return h


def test_settings_polled_applied_and_reported():
    state = {"applied": [], "cfg": {"method": "SIFT", "filter_name": "median", "quant_level": 16, "min_score": 0.7,
                                    "send_interval": 1.0, "send_images": False, "version": 3,
                                    "updated_at": None, "updated_by": "x"}}
    seen = []
    wc = make(cfg_handler(state), on_settings=seen.append)
    assert wait(lambda: wc.settings["version"] == 3)
    s = wc.settings
    assert (s["method"], s["quant_level"], s["min_score"], s["send_images"]) == ("SIFT", 16, 0.7, False)
    assert "updated_by" not in s                                   # فقط کلیدهای شناخته‌شده
    assert wait(lambda: len(seen) == 1) and seen[0]["version"] == 3
    assert wait(lambda: "3" in state["applied"])                   # بعد از دریافت، نسخه‌ی گرفته‌شده گزارش می‌شود
    state["cfg"] = dict(state["cfg"], method="AKAZE", version=4)   # تغییر در سرور
    assert wait(lambda: wc.settings["method"] == "AKAZE")
    assert wait(lambda: len(seen) == 2)
    n = len(seen)
    time.sleep(0.6)
    assert len(seen) == n                                          # بدون تغییر، callback تکرار نمی‌شود
    wc.close()


def test_defaults_before_first_response_and_cache_after_restart():
    d = tempfile.mkdtemp()
    state = {"applied": [], "cfg": {"method": "BRISK", "version": 7}}
    wc = WarehouseClient("http://srv", "wk_x", spool_dir=d, poll_every=0.2, retry_base=0.05, retry_max=0.2,
                         transport=httpx.MockTransport(cfg_handler(state)), start=False)
    assert wc.settings["method"] == "ORB" and wc.settings["version"] == 0   # پیش‌فرض
    wc.close()
    wc = WarehouseClient("http://srv", "wk_x", spool_dir=d, poll_every=0.2, retry_base=0.05, retry_max=0.2,
                         transport=httpx.MockTransport(cfg_handler(state)))
    assert wait(lambda: wc.settings["version"] == 7)
    wc.close()

    def down(req):
        raise httpx.ConnectError("down")
    wc2 = WarehouseClient("http://srv", "wk_x", spool_dir=d, retry_base=0.05, retry_max=0.2,
                          transport=httpx.MockTransport(down))
    assert wc2.settings["method"] == "BRISK" and wc2.settings["version"] == 7   # از کش دیسک، بدون شبکه
    wc2.close()


def test_callback_error_does_not_kill_thread():
    state = {"applied": [], "cfg": {"method": "SIFT", "version": 1}}

    def bad(_):
        raise RuntimeError("boom")
    wc = make(cfg_handler(state), on_settings=bad)
    assert wait(lambda: wc.settings["version"] == 1)
    state["cfg"] = {"method": "AKAZE", "version": 2}
    assert wait(lambda: wc.settings["version"] == 2)
    wc.close()


def test_settings_cache_is_not_treated_as_queued_detection():
    posts = []

    def h(req):
        if req.url.path == "/api/device/config":
            return httpx.Response(200, json={"method": "SIFT", "version": 2})
        posts.append(req)
        return httpx.Response(201, json={})
    wc = make(h)
    assert wait(lambda: wc.settings["version"] == 2)
    wc.send({"method": "ORB", "found": False})
    assert wait(lambda: wc.pending() == 0 and len(posts) == 1)
    time.sleep(0.5)
    assert len(posts) == 1                                         # فقط خود تشخیص فرستاده شده، نه فایل کش
    assert (wc.spool / "settings.cache").exists()
    wc.close()


def test_config_still_polled_while_detections_flow():
    # باگ واقعی: وقتی هر چند ثانیه یک تشخیص با موفقیت فرستاده می‌شد، poll تنظیمات هرگز تکرار نمی‌شد
    state = {"applied": [], "cfg": {"method": "SIFT", "version": 1}}
    wc = make(cfg_handler(state))
    assert wait(lambda: wc.settings["version"] == 1)
    state["cfg"] = {"method": "AKAZE", "version": 2}
    end = time.time() + 3
    while time.time() < end and wc.settings["version"] != 2:
        wc.send({"method": "ORB", "found": False})
        time.sleep(0.05)                                           # ارسال مداوم، سریع‌تر از poll_every
    assert wc.settings["version"] == 2
    wc.close()
