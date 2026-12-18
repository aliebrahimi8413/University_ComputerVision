# آزمون‌های خودکار ورود و دسترسی
import os
import tempfile

# قبل از import برنامه، تنظیمات آزمون را می‌گذاریم (پایگاه داده‌ی موقت)
os.environ["SECRET_KEY"] = "test-secret-key-test-secret-key-1234567890"
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuditLog, User  # noqa: E402
from app.security import create_access_token, hash_password  # noqa: E402

Base.metadata.create_all(engine)
db = SessionLocal()
db.add(User(username="admin1", password_hash=hash_password("AdminPass123"), role="admin"))
db.add(User(username="viewer1", password_hash=hash_password("ViewerPass123"), role="viewer"))
db.commit()
admin_id = db.query(User).filter_by(username="admin1").one().id

client = TestClient(app)


def login(username, password):
    return client.post("/api/auth/login", data={"username": username, "password": password})


def auth(token):
    return {"Authorization": "Bearer " + token}


def test_login_ok_and_me():
    r = login("admin1", "AdminPass123")
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = client.get("/api/auth/me", headers=auth(token))
    assert me.status_code == 200 and me.json()["username"] == "admin1"


def test_wrong_password_and_unknown_user_same_message():
    r1 = login("admin1", "wrong")
    r2 = login("nobody", "wrong")
    assert r1.status_code == r2.status_code == 401
    assert r1.json() == r2.json()


def test_no_token_and_fake_token():
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers=auth("fake.token.value")).status_code == 401


def test_viewer_cannot_manage_users():
    token = login("viewer1", "ViewerPass123").json()["access_token"]
    assert client.get("/api/users", headers=auth(token)).status_code == 403


def test_admin_creates_user_and_password_policy():
    token = login("admin1", "AdminPass123").json()["access_token"]
    ok = client.post("/api/users", headers=auth(token),
                     json={"username": "op1", "password": "OperatorPass1", "role": "operator"})
    assert ok.status_code == 201
    short = client.post("/api/users", headers=auth(token),
                        json={"username": "op2", "password": "short", "role": "operator"})
    assert short.status_code == 422
    dup = client.post("/api/users", headers=auth(token),
                      json={"username": "op1", "password": "OperatorPass1", "role": "operator"})
    assert dup.status_code == 409


def test_password_is_hashed_in_db():
    row = SessionLocal().query(User).filter_by(username="admin1").one()
    assert row.password_hash.startswith("$argon2") and "AdminPass123" not in row.password_hash


def test_deactivated_user_token_stops_working():
    token_admin = login("admin1", "AdminPass123").json()["access_token"]
    token_op = login("op1", "OperatorPass1").json()["access_token"]
    op_id = client.get("/api/auth/me", headers=auth(token_op)).json()["id"]
    r = client.patch("/api/users/%d" % op_id, headers=auth(token_admin), json={"is_active": False})
    assert r.status_code == 200
    assert client.get("/api/auth/me", headers=auth(token_op)).status_code == 401


def test_admin_cannot_demote_self():
    token = login("admin1", "AdminPass123").json()["access_token"]
    r = client.patch("/api/users/%d" % admin_id, headers=auth(token), json={"role": "viewer"})
    assert r.status_code == 400


def test_expired_token_rejected():
    from datetime import datetime, timedelta, timezone
    import jwt
    old = datetime.now(timezone.utc) - timedelta(hours=1)
    token = jwt.encode({"sub": str(admin_id), "role": "admin", "iat": old, "exp": old + timedelta(minutes=1)},
                       os.environ["SECRET_KEY"], algorithm="HS256")
    assert client.get("/api/auth/me", headers=auth(token)).status_code == 401


def test_lockout_after_failed_attempts():
    for _ in range(5):
        assert login("viewer1", "bad").status_code == 401
    # حتی با رمز درست، حساب قفل است
    assert login("viewer1", "ViewerPass123").status_code == 429


def test_audit_log_written():
    actions = {a.action for a in SessionLocal().query(AuditLog).all()}
    assert "login_ok" in actions and "login_fail" in actions
