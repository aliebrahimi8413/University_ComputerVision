# توابع کمکی زمان
from datetime import datetime, timezone


def as_utc(dt: datetime | None) -> datetime | None:
    # SQLite زمان را بدون منطقه‌ی زمانی برمی‌گرداند؛ آن را UTC در نظر می‌گیریم
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt
