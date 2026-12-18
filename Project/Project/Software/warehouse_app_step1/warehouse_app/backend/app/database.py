# اتصال به پایگاه داده (SQLAlchemy)
from sqlalchemy import create_engine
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
