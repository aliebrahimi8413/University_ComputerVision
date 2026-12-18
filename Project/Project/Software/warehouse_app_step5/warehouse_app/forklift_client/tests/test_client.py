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
    return WarehouseClient("http://srv", "wk_x", spool_dir=tempfile.mkdtemp(), ping_every=0.2, retry_base=0.05, retry_max=0.2,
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
        if req.url.path == "/api/device/ping":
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
        if req.url.path == "/api/device/ping":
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
        if req.url.path == "/api/device/ping":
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
