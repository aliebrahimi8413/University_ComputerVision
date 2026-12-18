# مدیریت دستگاه‌ها (لیفتراک‌ها)
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_device, get_current_user, require_roles
from ..models import AuditLog, Device, User
from ..schemas import DeviceCreate, DeviceOut, DeviceUpdate, DeviceWithKey
from ..security import generate_device_key
from ..utils import as_utc

router = APIRouter(prefix="/api/devices", tags=["devices"])
admin_only = require_roles("admin")


def to_out(d: Device) -> dict:
    last = as_utc(d.last_seen)
    online = bool(d.is_active and last and
                  datetime.now(timezone.utc) - last < timedelta(seconds=settings.device_online_seconds))
    return dict(id=d.id, name=d.name, is_active=d.is_active, online=online,
                last_seen=last, created_at=as_utc(d.created_at), applied_version=d.applied_version)


def audit(db: Session, admin: User, action: str):
    db.add(AuditLog(user_id=admin.id, username=admin.username, action=action))


@router.get("", response_model=list[DeviceOut])
def list_devices(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    # همه‌ی کاربران واردشده می‌توانند وضعیت دستگاه‌ها را ببینند (برای داشبورد)؛ کلید هرگز برنمی‌گردد
    return [to_out(d) for d in db.scalars(select(Device).order_by(Device.id))]


@router.post("", response_model=DeviceWithKey, status_code=201)
def create_device(data: DeviceCreate, db: Session = Depends(get_db), admin: User = Depends(admin_only)):
    key, prefix, key_hash = generate_device_key()
    device = Device(name=data.name, key_prefix=prefix, api_key_hash=key_hash)
    db.add(device)
    audit(db, admin, "device_created:" + data.name)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "این نام دستگاه قبلاً ثبت شده است")
    db.refresh(device)
    return DeviceWithKey(**to_out(device), api_key=key)


@router.patch("/{device_id}", response_model=DeviceOut)
def update_device(device_id: int, data: DeviceUpdate, db: Session = Depends(get_db),
                  admin: User = Depends(admin_only)):
    device = db.get(Device, device_id)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "دستگاه پیدا نشد")
    if data.name is not None:
        device.name = data.name
    if data.is_active is not None:
        device.is_active = data.is_active
    audit(db, admin, "device_updated:%s" % device.name)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "این نام دستگاه قبلاً ثبت شده است")
    db.refresh(device)
    return to_out(device)


@router.post("/{device_id}/rotate-key", response_model=DeviceWithKey)
def rotate_key(device_id: int, db: Session = Depends(get_db), admin: User = Depends(admin_only)):
    # کلید جدید می‌سازد؛ کلید قبلی همان لحظه از کار می‌افتد
    device = db.get(Device, device_id)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "دستگاه پیدا نشد")
    key, prefix, key_hash = generate_device_key()
    device.key_prefix, device.api_key_hash = prefix, key_hash
    audit(db, admin, "device_key_rotated:" + device.name)
    db.commit()
    db.refresh(device)
    return DeviceWithKey(**to_out(device), api_key=key)


# مسیر خود لیفتراک (با کلید دستگاه): بررسی کلید و ثبت «زنده بودن»
ping_router = APIRouter(prefix="/api/device", tags=["device (key)"])


@ping_router.get("/ping")
def ping(device: Device = Depends(get_current_device)):
    return {"device": device.name, "status": "ok"}
