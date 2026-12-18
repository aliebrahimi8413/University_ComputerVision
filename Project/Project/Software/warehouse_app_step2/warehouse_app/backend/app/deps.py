# وابستگی‌های مشترک: کاربر فعلی، بررسی نقش، و دستگاه فعلی (با کلید API)
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .models import Device, User
from .security import decode_access_token, device_key_matches, split_device_key

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    error = HTTPException(status.HTTP_401_UNAUTHORIZED, "ورود نامعتبر یا منقضی",
                          headers={"WWW-Authenticate": "Bearer"})
    payload = decode_access_token(token)
    if payload is None:
        raise error
    user = db.get(User, int(payload["sub"]))
    # نقش را از پایگاه داده می‌خوانیم، نه از توکن، تا تغییر نقش یا غیرفعال‌سازی فوراً اثر کند
    if user is None or not user.is_active:
        raise error
    return user


def require_roles(*roles: str):
    # هر مسیر API با این تابع سطح دسترسی خودش را در سمت سرور بررسی می‌کند
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "دسترسی کافی ندارید")
        return user
    return checker


# ---------- احراز هویت دستگاه با کلید API ----------
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def get_current_device(key: str | None = Depends(api_key_header), db: Session = Depends(get_db)) -> Device:
    error = HTTPException(status.HTTP_401_UNAUTHORIZED, "کلید دستگاه نامعتبر است")
    if not key:
        raise error
    prefix = split_device_key(key)
    if prefix is None:
        raise error
    device = db.scalar(select(Device).where(Device.key_prefix == prefix))
    if device is None or not device.is_active or not device_key_matches(key, device.api_key_hash):
        raise error
    device.last_seen = datetime.now(timezone.utc)      # هر درخواست موفق یعنی دستگاه آنلاین است
    db.commit()
    return device
