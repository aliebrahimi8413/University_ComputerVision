# ورود به سامانه
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import AuditLog, User
from ..schemas import TokenOut, UserOut
from ..security import DUMMY_HASH, create_access_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

BAD_LOGIN = HTTPException(status.HTTP_401_UNAUTHORIZED, "نام کاربری یا رمز عبور اشتباه است")


def log(db: Session, user: User | None, username: str, action: str, ip: str):
    db.add(AuditLog(user_id=user.id if user else None, username=username[:50], action=action, ip=ip))
    db.commit()


@router.post("/login", response_model=TokenOut)
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    ip = request.client.host if request.client else ""
    now = datetime.now(timezone.utc)
    user = db.scalar(select(User).where(User.username == form.username))

    if user is None:
        verify_password(form.password, DUMMY_HASH)          # زمان پاسخ مشابه کاربر موجود
        log(db, None, form.username, "login_fail_unknown_user", ip)
        raise BAD_LOGIN

    # حساب قفل است؟ (SQLite زمان را بدون منطقه‌ی زمانی برمی‌گرداند، پس درستش می‌کنیم)
    locked_until = user.locked_until
    if locked_until is not None and locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=timezone.utc)
    if locked_until is not None and locked_until > now:
        log(db, user, user.username, "login_blocked_locked", ip)
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "تلاش‌های ناموفق زیاد بود؛ چند دقیقه بعد دوباره امتحان کنید")

    if not verify_password(form.password, user.password_hash) or not user.is_active:
        user.failed_logins += 1
        if user.failed_logins >= settings.max_failed_logins:
            user.locked_until = now + timedelta(minutes=settings.lock_minutes)
            user.failed_logins = 0
        db.commit()
        log(db, user, user.username, "login_fail", ip)
        raise BAD_LOGIN                                      # پیام یکسان؛ لو نمی‌دهد کدام اشتباه بود

    user.failed_logins = 0
    user.locked_until = None
    db.commit()
    log(db, user, user.username, "login_ok", ip)
    return TokenOut(access_token=create_access_token(user.id, user.role), role=user.role)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
