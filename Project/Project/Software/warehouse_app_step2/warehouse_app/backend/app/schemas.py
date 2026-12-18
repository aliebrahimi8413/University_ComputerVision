# شکل داده‌های ورودی و خروجی API (Pydantic)
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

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

    @model_validator(mode="after")
    def check_position(self):
        if self.found and (self.cx is None or self.cy is None):
            raise ValueError("برای تشخیص موفق، cx و cy لازم است")
        return self


class DetectionOut(BaseModel):
    id: int
    device_id: int
    device_name: str
    time: datetime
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
