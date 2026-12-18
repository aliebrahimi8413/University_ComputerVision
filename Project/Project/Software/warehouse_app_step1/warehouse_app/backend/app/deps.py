# وابستگی‌های مشترک: پیدا کردن کاربر فعلی و بررسی نقش
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import User
from .security import decode_access_token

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
