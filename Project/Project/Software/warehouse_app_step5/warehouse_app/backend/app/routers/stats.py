# آمار برای داشبورد: همه‌ی کاربران واردشده می‌توانند ببینند (فقط خواندنی)
import math
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Detection, Device, User
from ..schemas import (ConfigStat, DeviceStat, Histogram, StatsOut, StatTotals, TimelinePoint)
from ..utils import as_utc
from .detections import EVENT_TIME, _to_utc
from .devices import to_out as device_out

router = APIRouter(prefix="/api/stats", tags=["stats"])

MAX_ROWS = 200_000          # سقف ردیف‌های خوانده‌شده؛ بیشتر از آن، جدیدترین‌ها حساب می‌شوند و truncated=true می‌شود
HOURLY_MAX_SPAN = timedelta(hours=72)
MAX_BUCKETS = 366
MAX_CONFIGS = 50


def _rate(found: int, total: int) -> float | None:
    return round(found / total, 4) if total else None


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None


def _percentile(sorted_vals: list[float], p: float) -> float | None:
    # درصدک به روش نزدیک‌ترین رتبه؛ برای آمار زمان پردازش کافی است
    if not sorted_vals:
        return None
    k = max(0, min(len(sorted_vals) - 1, int(round(p * (len(sorted_vals) - 1)))))
    return round(sorted_vals[k], 3)


def _nice_step(raw: float) -> float:
    # گام «گرد» (۱، ۲ یا ۵ ضرب در توان ۱۰) برای بازه‌های نمودار توزیع
    if raw <= 0:
        return 1.0
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if m * mag >= raw:
            return float(m * mag)
    return float(10 * mag)


def _histogram(values: list[float], bins: int = 10) -> Histogram:
    vals = sorted(values)
    if not vals:
        return Histogram(edges=[], counts=[])
    p95 = _percentile(vals, 0.95) or 0
    step = _nice_step(max(p95, 0.001) / bins)
    edges = [round(step * i, 6) for i in range(bins + 1)]
    counts = [0] * bins
    for v in vals:
        counts[min(int(v // step), bins - 1)] += 1      # مقدارهای خیلی بزرگ در آخرین ستون جمع می‌شوند
    return Histogram(edges=edges, counts=counts)


@router.get("", response_model=StatsOut)
def stats(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    device_id: int | None = None,
    tz_offset: int = Query(default=0, ge=-840, le=840, description="اختلاف ساعت محلی کاربر با UTC به دقیقه"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    now = datetime.now(timezone.utc)
    conds = []
    if date_from:
        conds.append(EVENT_TIME >= _to_utc(date_from))
    if date_to:
        conds.append(EVENT_TIME <= _to_utc(date_to))
    if device_id is not None:
        conds.append(Detection.device_id == device_id)

    rows = db.execute(
        select(EVENT_TIME.label("event_time"), Detection.found, Detection.method, Detection.filter_name,
               Detection.quant_level, Detection.device_id, Detection.ms, Detection.score)
        .where(*conds).order_by(EVENT_TIME.desc()).limit(MAX_ROWS + 1)
    ).all()
    truncated = len(rows) > MAX_ROWS
    rows = rows[:MAX_ROWS]
    times = [as_utc(r.event_time) for r in rows]

    # ----- جمع کلی -----
    total = len(rows)
    found = sum(1 for r in rows if r.found)
    ms_all = sorted(r.ms for r in rows if r.ms is not None)
    totals = StatTotals(
        total=total, found=found, not_found=total - found, success_rate=_rate(found, total),
        avg_ms=_mean(ms_all), p50_ms=_percentile(ms_all, 0.5), p95_ms=_percentile(ms_all, 0.95),
        avg_score=_mean([r.score for r in rows if r.found and r.score is not None]),
        last_event=max(times) if times else None)

    # ----- مقایسه‌ی ترکیب‌های روش + فیلتر + L -----
    groups: dict[tuple, list] = {}
    for r in rows:
        groups.setdefault((r.method, r.filter_name, r.quant_level), []).append(r)
    configs = []
    for (m, f, q), g in groups.items():
        n, ok = len(g), sum(1 for r in g if r.found)
        configs.append(ConfigStat(
            method=m, filter_name=f, quant_level=q, total=n, found=ok, success_rate=_rate(ok, n),
            avg_ms=_mean([r.ms for r in g if r.ms is not None]),
            avg_score=_mean([r.score for r in g if r.found and r.score is not None])))
    configs.sort(key=lambda c: (-c.total, c.method, c.filter_name))
    configs = configs[:MAX_CONFIGS]

    # ----- دستگاه‌ها (همه‌ی دستگاه‌ها، حتی بی‌تشخیص) -----
    per_dev: dict[int, list[int]] = {}
    for r in rows:
        c = per_dev.setdefault(r.device_id, [0, 0])
        c[0] += 1
        c[1] += 1 if r.found else 0
    dev_query = select(Device).order_by(Device.id)
    if device_id is not None:
        dev_query = dev_query.where(Device.id == device_id)
    devices = []
    for d in db.scalars(dev_query):
        o = device_out(d)
        n, ok = per_dev.get(d.id, [0, 0])
        devices.append(DeviceStat(id=d.id, name=d.name, is_active=o["is_active"], online=o["online"],
                                  last_seen=o["last_seen"], total=n, found=ok, success_rate=_rate(ok, n)))

    # ----- نمودار زمانی (سطل‌های ساعتی یا روزانه، بر پایه‌ی ساعت محلی کاربر) -----
    off = timedelta(minutes=tz_offset)
    lo = _to_utc(date_from) if date_from else (min(times) if times else now)
    hi = _to_utc(date_to) if date_to else now
    bucket = "hour" if (hi - lo) <= HOURLY_MAX_SPAN else "day"
    step = timedelta(hours=1) if bucket == "hour" else timedelta(days=1)

    def floor_local(t: datetime) -> datetime:
        loc = t + off
        loc = loc.replace(minute=0, second=0, microsecond=0)
        if bucket == "day":
            loc = loc.replace(hour=0)
        return loc

    counts: dict[datetime, list[int]] = {}
    for t, r in zip(times, rows):
        c = counts.setdefault(floor_local(t), [0, 0])
        c[0 if r.found else 1] += 1
    timeline = []
    if times:
        cur, end = floor_local(min(lo, min(times))), floor_local(max(hi, max(times)))
        buckets = []
        while cur <= end:
            buckets.append(cur)
            cur += step
        for b in buckets[-MAX_BUCKETS:]:
            ok, bad = counts.get(b, [0, 0])
            timeline.append(TimelinePoint(start=(b - off).replace(tzinfo=timezone.utc), found=ok, not_found=bad))

    return StatsOut(totals=totals, configs=configs, devices=devices, timeline=timeline, bucket=bucket,
                    ms_histogram=_histogram(ms_all), truncated=truncated)
