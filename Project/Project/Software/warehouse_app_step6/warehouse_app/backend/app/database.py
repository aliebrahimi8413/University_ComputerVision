# اتصال به پایگاه داده (SQLAlchemy)
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

# SQLite فقط این گزینه‌ی اضافه را لازم دارد
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_db():
    # برای هر درخواست یک نشست می‌سازد و در پایان می‌بندد
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def upgrade_schema(eng=None):
    # مهاجرت سبک: create_all ستون جدید را به جدول موجود اضافه نمی‌کند، پس برای پایگاه‌داده‌ی گام ۱ و ۲ اینجا اضافه می‌شود.
    # (در نسخه‌ی نهایی با PostgreSQL بهتر است از Alembic استفاده شود؛ در بخش محدودیت‌ها بنویسید.)
    eng = eng or engine
    insp = inspect(eng)
    tables = insp.get_table_names()
    if "devices" in tables and "applied_version" not in {c["name"] for c in insp.get_columns("devices")}:
        with eng.begin() as conn:                                   # گام ۶
            conn.execute(text("ALTER TABLE devices ADD COLUMN applied_version INTEGER"))
    if "detections" not in tables:
        return
    cols = {c["name"] for c in insp.get_columns("detections")}
    with eng.begin() as conn:
        if "captured_at" not in cols:
            conn.execute(text("ALTER TABLE detections ADD COLUMN captured_at TIMESTAMP"))
        if "client_uid" not in cols:
            conn.execute(text("ALTER TABLE detections ADD COLUMN client_uid VARCHAR(36)"))
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ux_detections_device_uid "
                          "ON detections (device_id, client_uid)"))
