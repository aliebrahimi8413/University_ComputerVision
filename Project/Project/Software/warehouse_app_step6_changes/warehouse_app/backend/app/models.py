# جدول‌های پایگاه داده (کاربران، ثبت رویدادها، دستگاه‌ها، تشخیص‌ها)
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String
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


class Device(Base):
    # هر لیفتراک (یا دوربین شبیه‌سازی‌شده) یک ردیف دارد
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    key_prefix: Mapped[str] = mapped_column(String(8), unique=True, index=True)   # بخش غیرمحرمانه‌ی کلید، برای پیدا کردن ردیف
    api_key_hash: Mapped[str] = mapped_column(String(64))                           # SHA-256 کلید؛ خود کلید ذخیره نمی‌شود
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)                  # false = کلید ابطال شده
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    applied_version: Mapped[int | None] = mapped_column(Integer, nullable=True)   # آخرین نسخه‌ی تنظیماتی که این دستگاه دریافت کرده


class Setting(Base):
    # تنظیمات سراسری به‌صورت key/value؛ مقدار به شکل JSON ذخیره می‌شود. کلیدهای «_version» و «_updated_by» فرعی‌اند.
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)


class Detection(Base):
    # نتیجه‌ی یک تشخیص برچسب که لیفتراک می‌فرستد
    __tablename__ = "detections"
    __table_args__ = (
        Index("ix_detections_device_time", "device_id", "time"),
        # هر دستگاه یک client_uid را فقط یک بار می‌تواند بفرستد (جلوگیری از تکرار در ارسال مجدد صف)
        Index("ux_detections_device_uid", "device_id", "client_uid", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    time: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, index=True)  # زمان دریافت در سرور
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # زمان ثبت روی لیفتراک (UTC)
    client_uid: Mapped[str | None] = mapped_column(String(36), nullable=True)   # شناسه‌ی یکتا از سمت لیفتراک، برای حذف تکراری
    method: Mapped[str] = mapped_column(String(30), index=True)       # SIFT, ORB, AKAZE, ...
    filter_name: Mapped[str] = mapped_column(String(30), default="none")
    quant_level: Mapped[int | None] = mapped_column(Integer, nullable=True)   # همان سطح کمی‌سازی L
    found: Mapped[bool] = mapped_column(Boolean, index=True)
    cx: Mapped[float | None] = mapped_column(Float, nullable=True)
    cy: Mapped[float | None] = mapped_column(Float, nullable=True)
    angle: Mapped[float | None] = mapped_column(Float, nullable=True)
    scale: Mapped[float | None] = mapped_column(Float, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    ms: Mapped[float | None] = mapped_column(Float, nullable=True)    # زمان پردازش به میلی‌ثانیه
    image_path: Mapped[str | None] = mapped_column(String(255), nullable=True)   # مسیر نسبی داخل uploads
