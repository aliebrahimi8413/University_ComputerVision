# هش رمز عبور، توکن JWT و کلید دستگاه
import hashlib
import hmac
import secrets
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


# ---------- کلید دستگاه ----------
# قالب کلید:  wk_<prefix>_<secret>
# prefix (۸ حرف هگز) فقط برای پیدا کردن دستگاه است؛ secret تصادفی ۲۵۶ بیتی است.
# چون کلید خودش تصادفی و بلند است، هش سریع SHA-256 کافی است (Argon2 برای رمزهای انسانی لازم است).
def generate_device_key() -> tuple[str, str, str]:
    prefix = secrets.token_hex(4)
    key = "wk_%s_%s" % (prefix, secrets.token_urlsafe(32))
    return key, prefix, hash_device_key(key)


def hash_device_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def split_device_key(key: str) -> str | None:
    # prefix را برمی‌گرداند یا None اگر قالب کلید غلط است
    parts = key.split("_", 2)
    if len(parts) != 3 or parts[0] != "wk" or len(parts[1]) != 8:
        return None
    return parts[1]


def device_key_matches(key: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_device_key(key), stored_hash)   # مقایسه‌ی ثابت‌زمان
