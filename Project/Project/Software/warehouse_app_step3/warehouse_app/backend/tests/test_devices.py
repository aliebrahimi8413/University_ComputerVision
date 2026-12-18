# آزمون‌های دستگاه‌ها، کلید API و دریافت تشخیص
import json
import os
import tempfile

os.environ.setdefault("SECRET_KEY", "test-secret-key-test-secret-key-1234567890")
os.environ.setdefault("DATABASE_URL", "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ.setdefault("UPLOADS_DIR", os.path.join(tempfile.mkdtemp(), "uploads"))

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuditLog, Device, User  # noqa: E402
from app.security import hash_password  # noqa: E402

Base.metadata.create_all(engine)
_db = SessionLocal()
for name, role in (("dadmin", "admin"), ("doperator", "operator"), ("dviewer", "viewer")):
    if not _db.query(User).filter_by(username=name).first():
        _db.add(User(username=name, password_hash=hash_password("Password12345"), role=role))
_db.commit()

client = TestClient(app)
PNG = (b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
JPG = (b"\xff\xd8\xff\xe0" + b"\x00" * 64)


def token(name):
    r = client.post("/api/auth/login", data={"username": name, "password": "Password12345"})
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def new_device(name):
    r = client.post("/api/devices", headers=token("dadmin"), json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()


def send(key, meta=None, image=None, **kw):
    meta = meta if meta is not None else {"method": "SIFT", "found": True, "cx": 10.5, "cy": 20, "score": 0.8}
    files = {"image": ("x.png", image, "image/png")} if image is not None else None
    return client.post("/api/detections", headers={"X-API-Key": key} if key else {},
                       data={"meta": meta if isinstance(meta, str) else json.dumps(meta)}, files=files, **kw)


def test_only_admin_manages_devices():
    assert client.post("/api/devices", headers=token("doperator"), json={"name": "forklift-x"}).status_code == 403
    assert client.post("/api/devices", json={"name": "forklift-x"}).status_code == 401
    # بیننده فقط فهرست را می‌بیند
    assert client.get("/api/devices", headers=token("dviewer")).status_code == 200


def test_key_shown_once_and_stored_hashed():
    d = new_device("forklift-1")
    key = d["api_key"]
    assert key.startswith("wk_")
    assert "api_key" not in client.get("/api/devices", headers=token("dviewer")).json()[0]
    row = SessionLocal().get(Device, d["id"])
    assert key not in row.api_key_hash and key not in row.key_prefix and len(row.api_key_hash) == 64


def test_duplicate_device_name():
    new_device("forklift-dup")
    r = client.post("/api/devices", headers=token("dadmin"), json={"name": "forklift-dup"})
    assert r.status_code == 409


def test_submit_without_or_with_bad_key():
    assert send(None).status_code == 401
    assert send("garbage").status_code == 401
    d = new_device("forklift-2")
    forged = d["api_key"][:-3] + "abc"        # prefix درست، secret غلط
    assert send(forged).status_code == 401


def test_submit_ok_with_image_and_listing():
    d = new_device("forklift-3")
    r = send(d["api_key"], image=PNG)
    assert r.status_code == 201, r.text
    det = r.json()
    assert det["device_name"] == "forklift-3" and det["has_image"] is True
    # عکس فقط با ورود کاربر قابل دیدن است
    assert client.get("/api/detections/%d/image" % det["id"]).status_code == 401
    img = client.get("/api/detections/%d/image" % det["id"], headers=token("dviewer"))
    assert img.status_code == 200 and img.content == PNG and img.headers["content-type"] == "image/png"
    # فهرست
    page = client.get("/api/detections?device_id=%d" % d["id"], headers=token("dviewer")).json()
    assert page["total"] == 1 and page["items"][0]["id"] == det["id"]
    assert client.get("/api/detections").status_code == 401


def test_device_marked_online_after_request():
    d = new_device("forklift-4")
    before = [x for x in client.get("/api/devices", headers=token("dviewer")).json() if x["id"] == d["id"]][0]
    assert before["online"] is False and before["last_seen"] is None
    assert client.get("/api/device/ping", headers={"X-API-Key": d["api_key"]}).status_code == 200
    after = [x for x in client.get("/api/devices", headers=token("dviewer")).json() if x["id"] == d["id"]][0]
    assert after["online"] is True


def test_revoked_device_rejected_and_reactivated():
    d = new_device("forklift-5")
    assert send(d["api_key"]).status_code == 201
    client.patch("/api/devices/%d" % d["id"], headers=token("dadmin"), json={"is_active": False})
    assert send(d["api_key"]).status_code == 401
    client.patch("/api/devices/%d" % d["id"], headers=token("dadmin"), json={"is_active": True})
    assert send(d["api_key"]).status_code == 201


def test_rotate_key_kills_old_key():
    d = new_device("forklift-6")
    r = client.post("/api/devices/%d/rotate-key" % d["id"], headers=token("dadmin"))
    new_key = r.json()["api_key"]
    assert send(d["api_key"]).status_code == 401
    assert send(new_key).status_code == 201


def test_image_validation():
    d = new_device("forklift-7")
    k = d["api_key"]
    assert send(k, image=JPG).status_code == 201
    assert send(k, image=b"<script>alert(1)</script>").status_code == 415       # با پسوند png هم رد می‌شود
    assert send(k, image=PNG + b"\x00" * 2_100_000).status_code == 413


def test_meta_validation():
    d = new_device("forklift-8")
    k = d["api_key"]
    assert send(k, meta="not json").status_code == 422
    assert send(k, meta={"method": "SIFT; DROP TABLE", "found": False}).status_code == 422
    assert send(k, meta={"method": "SIFT", "found": True}).status_code == 422                # بدون مختصات
    assert send(k, meta={"method": "ORB", "found": True, "cx": 1, "cy": 2, "scale": -1}).status_code == 422
    assert send(k, meta='{"method":"ORB","found":false,"score":NaN}').status_code == 422     # NaN
    assert send(k, meta={"method": "ORB", "found": False}).status_code == 201                # ناموفق بدون مختصات
    assert send(k, meta={"method": "ORB", "found": False, "extra": 1}).status_code == 201    # فیلد اضافه نادیده گرفته می‌شود


def test_filters_pagination_and_delete():
    d = new_device("forklift-9")
    k = d["api_key"]
    for m, f in (("SIFT", True), ("ORB", False), ("ORB", True)):
        meta = {"method": m, "found": f}
        if f:
            meta.update(cx=1, cy=2)
        assert send(k, meta=meta, image=PNG if m == "SIFT" else None).status_code == 201
    h = token("dviewer")
    base = "/api/detections?device_id=%d" % d["id"]
    assert client.get(base, headers=h).json()["total"] == 3
    assert client.get(base + "&method=ORB", headers=h).json()["total"] == 2
    assert client.get(base + "&found=false", headers=h).json()["total"] == 1
    p = client.get(base + "&limit=2&offset=2", headers=h).json()
    assert p["total"] == 3 and len(p["items"]) == 1
    assert client.get(base + "&limit=9999", headers=h).status_code == 422
    assert client.get(base + "&date_from=2999-01-01T00:00:00Z", headers=h).json()["total"] == 0
    # حذف فقط مدیر
    first = client.get(base + "&method=SIFT", headers=h).json()["items"][0]["id"]
    assert client.delete("/api/detections/%d" % first, headers=token("doperator")).status_code == 403
    assert client.delete("/api/detections/%d" % first, headers=token("dadmin")).status_code == 204
    assert client.get("/api/detections/%d" % first, headers=h).status_code == 404


def test_audit_for_device_actions():
    actions = {a.action for a in SessionLocal().query(AuditLog).all()}
    assert any(a.startswith("device_created:") for a in actions)
    assert any(a.startswith("device_key_rotated:") for a in actions)
