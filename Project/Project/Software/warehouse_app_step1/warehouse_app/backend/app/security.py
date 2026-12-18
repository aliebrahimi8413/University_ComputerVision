# هش رمز عبور و توکن JWT
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from .config import settings

ph = PasswordHasher()                       # Argon2id با پارامترهای امن پیش‌فرض
ALGORITHM = "HS256"
# یک هش ساختگی؛ برای کاربر ناموجود هم زمان مشابهی صرف می‌کنیم تا از زمان پاسخ نتوان نام کاربری را حدس زد
DUMMY_HASH = ph.hash("dummy-password-for-timing")


def hash_password(password: str) -> str:
    return ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def create_access_token(user_id: int, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    # اگر توکن جعلی یا منقضی باشد None برمی‌گرداند
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
