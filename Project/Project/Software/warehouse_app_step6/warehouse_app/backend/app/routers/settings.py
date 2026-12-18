# تنظیمات تشخیص: مدیر/اپراتور تغییر می‌دهند، همه‌ی کاربران می‌بینند، و لیفتراک‌ها با کلید دستگاه می‌گیرند
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_device, get_current_user, require_roles
from ..models import AuditLog, Device, Setting, User, now_utc
from ..schemas import SettingsOut, SettingsUpdate, SettingsValues
from ..utils import as_utc

log = logging.getLogger("settings")
router = APIRouter(prefix="/api/settings", tags=["settings"])
device_router = APIRouter(prefix="/api/device", tags=["device (key)"])
editors = require_roles("admin", "operator")       # بیننده فقط می‌بیند

VERSION_KEY, BY_KEY = "_version", "_updated_by"


def load_settings(db: Session) -> SettingsOut:
    rows = {s.key: s for s in db.scalars(select(Setting))}
    cur = SettingsValues().model_dump()                       # شروع از پیش‌فرض‌ها
    for name in SettingsValues.model_fields:
        if name in rows:
            try:
                cur = SettingsValues(**{**cur, name: json.loads(rows[name].value)}).model_dump()
            except (ValueError, ValidationError):             # مقدار خراب در پایگاه داده: پیش‌فرض می‌ماند
                log.warning("مقدار نامعتبر برای تنظیم %s نادیده گرفته شد", name)
    v = rows.get(VERSION_KEY)
    try:
        version = int(v.value) if v else 0
    except ValueError:
        version = 0
    by = rows.get(BY_KEY)
    return SettingsOut(**cur, version=version, updated_at=as_utc(v.updated_at) if v else None,
                       updated_by=by.value if by else None)


def _put(db: Session, key: str, value: str):
    row = db.get(Setting, key)
    if row is None:
        db.add(Setting(key=key, value=value))
    else:
        row.value = value
        row.updated_at = now_utc()


@router.get("", response_model=SettingsOut)
def get_settings(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return load_settings(db)


@router.patch("", response_model=SettingsOut)
def update_settings(data: SettingsUpdate, db: Session = Depends(get_db), user: User = Depends(editors)):
    sent = {k: getattr(data, k) for k in data.model_fields_set}
    if any(v is None for v in sent.values()):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "مقدار null پذیرفته نمی‌شود")
    cur = load_settings(db)
    changed = {k: v for k, v in sent.items() if getattr(cur, k) != v}
    if not changed:                                           # تغییری نیست؛ نسخه بالا نمی‌رود
        return cur
    for k, v in changed.items():
        _put(db, k, json.dumps(v))
    _put(db, VERSION_KEY, str(cur.version + 1))
    _put(db, BY_KEY, user.username)
    desc = ",".join("%s=%s" % (k, v) for k, v in changed.items())
    db.add(AuditLog(user_id=user.id, username=user.username, action=("settings_changed:" + desc)[:100]))
    db.commit()
    return load_settings(db)


# ---------- مسیر لیفتراک ----------
@device_router.get("/config", response_model=SettingsOut)
def device_config(applied: int | None = Query(default=None, ge=0, le=1_000_000_000),
                  device: Device = Depends(get_current_device), db: Session = Depends(get_db)):
    # لیفتراک هر چند ثانیه این را صدا می‌زند (polling). پارامتر applied = نسخه‌ای که تا حالا دریافت کرده؛
    # برای نمایش «اعمال شد / در انتظار» در صفحه‌ی تنظیمات ذخیره می‌شود. هر درخواست «زنده بودن» را هم ثبت می‌کند.
    if applied is not None and applied != device.applied_version:
        device.applied_version = applied
        db.commit()
    return load_settings(db)
