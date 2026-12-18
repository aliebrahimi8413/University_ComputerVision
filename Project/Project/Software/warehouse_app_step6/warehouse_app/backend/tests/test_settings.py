# آزمون‌های گام ۶: API تنظیمات
from app.database import SessionLocal
from app.models import AuditLog, Setting
from tests.test_devices import client, new_device, token


def reset():
    db = SessionLocal()
    db.query(Setting).delete()
    db.commit()
    db.close()


def dev_get(key, **params):
    return client.get("/api/device/config", headers={"X-API-Key": key}, params=params)


def test_defaults_when_empty():
    reset()
    j = client.get("/api/settings", headers=token("dviewer")).json()
    assert (j["method"], j["filter_name"], j["quant_level"], j["min_score"], j["version"]) == ("ORB", "none", 8, 0.5, 0)


def test_requires_login_and_roles():
    reset()
    assert client.get("/api/settings").status_code == 401
    assert client.patch("/api/settings", json={"method": "SIFT"}).status_code == 401
    assert client.patch("/api/settings", headers=token("dviewer"), json={"method": "SIFT"}).status_code == 403
    assert client.patch("/api/settings", headers=token("doperator"), json={"method": "SIFT"}).status_code == 200
    assert client.patch("/api/settings", headers=token("dadmin"), json={"method": "AKAZE"}).status_code == 200


def test_device_key_cannot_change_settings_and_user_token_cannot_read_device_config():
    reset()
    key = new_device("cfg-a")["api_key"]
    assert client.patch("/api/settings", headers={"X-API-Key": key}, json={"method": "SIFT"}).status_code == 401
    assert client.get("/api/device/config", headers=token("dadmin")).status_code == 401
    assert client.get("/api/device/config").status_code == 401


def test_patch_partial_bumps_version_and_persists():
    reset()
    h = token("dadmin")
    j = client.patch("/api/settings", headers=h, json={"method": "SIFT", "quant_level": 16}).json()
    assert (j["method"], j["quant_level"], j["min_score"], j["version"], j["updated_by"]) == ("SIFT", 16, 0.5, 1, "dadmin")
    j = client.patch("/api/settings", headers=h, json={"min_score": 0.75}).json()
    assert (j["method"], j["min_score"], j["version"]) == ("SIFT", 0.75, 2)
    assert client.get("/api/settings", headers=h).json()["version"] == 2


def test_same_values_do_not_bump_version():
    reset()
    h = token("dadmin")
    client.patch("/api/settings", headers=h, json={"method": "SIFT"})
    j = client.patch("/api/settings", headers=h, json={"method": "SIFT"}).json()
    assert j["version"] == 1
    assert client.patch("/api/settings", headers=h, json={}).json()["version"] == 1


def test_validation():
    reset()
    h = token("dadmin")
    bad = [{"method": "HACK"}, {"filter_name": "x; DROP TABLE"}, {"quant_level": 1}, {"quant_level": 300},
           {"min_score": 1.5}, {"min_score": -0.1}, {"send_interval": 0}, {"send_interval": 3600},
           {"quant_level": "abc"}, {"method": None}, {"unknown_field": 1}]
    for b in bad:
        assert client.patch("/api/settings", headers=h, json=b).status_code == 422, b
    assert client.patch("/api/settings", headers=h, content=b'{"min_score": NaN}',
                        ).status_code in (400, 422)
    assert client.get("/api/settings", headers=h).json()["version"] == 0


def test_device_gets_config_and_reports_applied_version():
    reset()
    d = new_device("cfg-b")
    client.patch("/api/settings", headers=token("dadmin"), json={"method": "BRISK", "send_images": False})
    r = dev_get(d["api_key"])
    assert r.status_code == 200
    j = r.json()
    assert (j["method"], j["send_images"], j["version"]) == ("BRISK", False, 1)
    dev = [x for x in client.get("/api/devices", headers=token("dviewer")).json() if x["id"] == d["id"]][0]
    assert dev["applied_version"] is None                     # applied نفرستاده بود
    dev_get(d["api_key"], applied=1)
    dev = [x for x in client.get("/api/devices", headers=token("dviewer")).json() if x["id"] == d["id"]][0]
    assert dev["applied_version"] == 1 and dev["online"] is True


def test_revoked_device_gets_no_config():
    reset()
    d = new_device("cfg-c")
    client.patch("/api/devices/%d" % d["id"], headers=token("dadmin"), json={"is_active": False})
    assert dev_get(d["api_key"]).status_code == 401


def test_applied_param_validation():
    d = new_device("cfg-d")
    assert dev_get(d["api_key"], applied=-1).status_code == 422
    assert dev_get(d["api_key"], applied="x").status_code == 422


def test_corrupt_stored_value_falls_back_to_default():
    reset()
    db = SessionLocal()
    db.add(Setting(key="quant_level", value="999999"))
    db.add(Setting(key="method", value='"SIFT"'))
    db.add(Setting(key="min_score", value="not json"))
    db.commit()
    db.close()
    j = client.get("/api/settings", headers=token("dviewer")).json()
    assert (j["quant_level"], j["method"], j["min_score"]) == (8, "SIFT", 0.5)


def test_change_is_audited():
    reset()
    client.patch("/api/settings", headers=token("doperator"), json={"filter_name": "median"})
    db = SessionLocal()
    acts = [a.action for a in db.query(AuditLog).filter(AuditLog.username == "doperator")]
    db.close()
    assert any(a.startswith("settings_changed:filter_name=median") for a in acts)
