# شکل داده‌های ورودی و خروجی API (Pydantic)
from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Role = Literal["admin", "operator", "viewer"]


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=10, max_length=128)
    role: Role = "viewer"


class UserUpdate(BaseModel):
    # همه‌ی فیلدها اختیاری‌اند؛ فقط چیزی که فرستاده شود عوض می‌شود
    role: Role | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=10, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    role: str
    is_active: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


# ---------- دستگاه‌ها ----------
class DeviceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=50, pattern=r"^[A-Za-z0-9_. -]+$")


class DeviceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=50, pattern=r"^[A-Za-z0-9_. -]+$")
    is_active: bool | None = None          # false = ابطال کلید (دستگاه دیگر نمی‌تواند چیزی بفرستد)


class DeviceOut(BaseModel):
    id: int
    name: str
    is_active: bool
    online: bool
    last_seen: datetime | None
    created_at: datetime
    applied_version: int | None = None     # آخرین نسخه‌ی تنظیمات دریافت‌شده توسط دستگاه


class DeviceWithKey(DeviceOut):
    api_key: str                           # فقط همین یک بار نمایش داده می‌شود


# ---------- تشخیص‌ها ----------
NAME = r"^[A-Za-z0-9_+-]+$"
Num = dict(allow_inf_nan=False)            # NaN و Infinity پذیرفته نمی‌شود


class DetectionIn(BaseModel):
    # متادیتای یک تشخیص؛ لیفتراک آن را به‌صورت JSON در فیلد meta می‌فرستد
    method: str = Field(min_length=1, max_length=30, pattern=NAME)
    filter_name: str = Field(default="none", min_length=1, max_length=30, pattern=NAME)
    quant_level: int | None = Field(default=None, ge=0, le=1024)
    found: bool
    cx: float | None = Field(default=None, **Num)
    cy: float | None = Field(default=None, **Num)
    angle: float | None = Field(default=None, ge=-360, le=360, **Num)
    scale: float | None = Field(default=None, gt=0, le=1000, **Num)
    score: float | None = Field(default=None, **Num)
    ms: float | None = Field(default=None, ge=0, le=3_600_000, **Num)
    captured_at: datetime | None = None                                   # زمان ثبت روی لیفتراک (اختیاری)
    client_uid: str | None = Field(default=None, min_length=8, max_length=36, pattern=r"^[A-Za-z0-9-]+$")

    @field_validator("captured_at")
    @classmethod
    def check_captured_at(cls, v):
        # زمان بدون منطقه‌ی زمانی مبهم است؛ رد می‌شود. ساعت خراب لیفتراک (آینده یا خیلی قدیمی)
        # باعث رد شدن کل تشخیص نمی‌شود؛ فقط خود captured_at دور ریخته می‌شود و زمان دریافت سرور می‌ماند.
        if v is None:
            return None
        if v.tzinfo is None:
            raise ValueError("captured_at باید منطقه‌ی زمانی داشته باشد (مثلاً Z یا +00:00)")
        v = v.astimezone(timezone.utc)
        now = datetime.now(timezone.utc)
        if v > now + timedelta(minutes=5) or v < now - timedelta(days=7):
            return None
        return v

    @model_validator(mode="after")
    def check_position(self):
        if self.found and (self.cx is None or self.cy is None):
            raise ValueError("برای تشخیص موفق، cx و cy لازم است")
        return self


class DetectionOut(BaseModel):
    id: int
    device_id: int
    device_name: str
    time: datetime                         # زمان رویداد: captured_at اگر باشد، وگرنه زمان دریافت
    received_at: datetime                  # زمان دریافت در سرور
    method: str
    filter_name: str
    quant_level: int | None
    found: bool
    cx: float | None
    cy: float | None
    angle: float | None
    scale: float | None
    score: float | None
    ms: float | None
    has_image: bool


class DetectionPage(BaseModel):
    total: int
    items: list[DetectionOut]


# ---------- آمار داشبورد ----------
class StatTotals(BaseModel):
    total: int
    found: int
    not_found: int
    success_rate: float | None             # بین ۰ و ۱؛ None اگر داده‌ای نیست
    avg_ms: float | None
    p50_ms: float | None
    p95_ms: float | None
    avg_score: float | None                # میانگین امتیاز فقط برای تشخیص‌های موفق
    last_event: datetime | None


class ConfigStat(BaseModel):
    method: str
    filter_name: str
    quant_level: int | None
    total: int
    found: int
    success_rate: float | None
    avg_ms: float | None
    avg_score: float | None


class DeviceStat(BaseModel):
    id: int
    name: str
    is_active: bool
    online: bool
    last_seen: datetime | None
    total: int
    found: int
    success_rate: float | None


class TimelinePoint(BaseModel):
    start: datetime                        # آغاز سطل (UTC)
    found: int
    not_found: int


class Histogram(BaseModel):
    edges: list[float]                     # n+1 مرز؛ آخرین ستون همه‌ی مقدارهای بزرگ‌تر را هم می‌گیرد
    counts: list[int]


class StatsOut(BaseModel):
    totals: StatTotals
    configs: list[ConfigStat]
    devices: list[DeviceStat]
    timeline: list[TimelinePoint]
    bucket: str                            # "hour" یا "day"
    ms_histogram: Histogram
    truncated: bool                        # true اگر داده از سقف خواندن بیشتر بود


# ---------- تنظیمات تشخیص (سراسری؛ لیفتراک‌ها با polling می‌گیرند) ----------
Method = Literal["ORB", "SIFT", "AKAZE", "BRISK"]
Filter = Literal["none", "gaussian", "median", "bilateral", "clahe"]


class SettingsValues(BaseModel):
    method: Method = "ORB"
    filter_name: Filter = "none"
    quant_level: int = Field(default=8, ge=2, le=256)                       # L: تعداد سطوح خاکستری
    min_score: float = Field(default=0.5, ge=0, le=1, allow_inf_nan=False)  # آستانه‌ی پذیرش تشخیص
    send_interval: float = Field(default=2.0, ge=0.2, le=60, allow_inf_nan=False)   # حداقل فاصله‌ی ارسال دو نتیجه (ثانیه)
    send_images: bool = True


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")      # فیلد ناشناخته رد می‌شود
    method: Method | None = None
    filter_name: Filter | None = None
    quant_level: int | None = Field(default=None, ge=2, le=256)
    min_score: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    send_interval: float | None = Field(default=None, ge=0.2, le=60, allow_inf_nan=False)
    send_images: bool | None = None


class SettingsOut(SettingsValues):
    version: int                                   # با هر تغییر یکی زیاد می‌شود
    updated_at: datetime | None = None
    updated_by: str | None = None
