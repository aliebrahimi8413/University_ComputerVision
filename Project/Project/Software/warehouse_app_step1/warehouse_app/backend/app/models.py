# جدول‌های پایگاه داده (مرحله‌ی ۱: کاربران و ثبت رویدادها)
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base

ROLES = ("admin", "operator", "viewer")   # مدیر، اپراتور، بیننده


def now_utc():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))     # هش Argon2، نه رمز اصلی
    role: Mapped[str] = mapped_column(String(20), default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    username: Mapped[str] = mapped_column(String(50))           # نام تلاش‌شده (حتی اگر کاربر وجود نداشته باشد)
    action: Mapped[str] = mapped_column(String(100))           # مثل login_ok، login_fail
    ip: Mapped[str] = mapped_column(String(64), default="")
    time: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
