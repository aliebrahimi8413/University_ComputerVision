# دریافت نتیجه‌ی تشخیص از لیفتراک و نمایش آن به کاربران
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_device, get_current_user, require_roles
from ..models import AuditLog, Detection, Device, User
from ..schemas import DetectionIn, DetectionOut, DetectionPage
from ..utils import as_utc

router = APIRouter(prefix="/api/detections", tags=["detections"])
UPLOAD_ROOT = Path(settings.uploads_dir).resolve()

# نوع عکس را از «امضای ابتدای فایل» تشخیص می‌دهیم، نه از نام یا Content-Type که مهاجم می‌تواند جعل کند
IMAGE_TYPES = {b"\xff\xd8\xff": ("jpg", "image/jpeg"), b"\x89PNG\r\n\x1a\n": ("png", "image/png")}


def sniff_image(data: bytes):
    for magic, info in IMAGE_TYPES.items():
        if data.startswith(magic):
            return info
    return None


def to_out(d: Detection, device_name: str) -> DetectionOut:
    return DetectionOut(
        id=d.id, device_id=d.device_id, device_name=device_name,
        time=as_utc(d.captured_at or d.time), received_at=as_utc(d.time),
        method=d.method, filter_name=d.filter_name, quant_level=d.quant_level, found=d.found,
        cx=d.cx, cy=d.cy, angle=d.angle, scale=d.scale, score=d.score, ms=d.ms,
        has_image=d.image_path is not None)


def _to_utc(dt: datetime | None) -> datetime | None:
    # فیلتر تاریخ: زمان بدون منطقه را UTC می‌گیریم و بقیه را به UTC تبدیل می‌کنیم
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


# زمان رویداد: ساعت خود لیفتراک اگر فرستاده باشد، وگرنه زمان دریافت. برای مرتب‌سازی و فیلتر تاریخ.
EVENT_TIME = func.coalesce(Detection.captured_at, Detection.time)


def _existing(db: Session, device_id: int, uid: str):
    return db.execute(select(Detection).where(Detection.device_id == device_id,
                                              Detection.client_uid == uid)).scalar_one_or_none()


# ---------- ارسال از لیفتراک (کلید دستگاه) ----------
# 201 = تشخیص جدید ذخیره شد؛ 200 = همین client_uid قبلاً ذخیره شده بود (ارسال مجدد صف، بی‌خطر است)
@router.post("", response_model=DetectionOut, status_code=201)
async def submit_detection(
    response: Response,
    meta: str = Form(..., max_length=2000, description="JSON مطابق DetectionIn"),
    image: UploadFile | None = File(default=None),
    device: Device = Depends(get_current_device),
    db: Session = Depends(get_db),
):
    try:
        data = DetectionIn(**json.loads(meta))
    except (ValueError, TypeError, ValidationError) as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "meta نامعتبر است: %s" % str(e)[:300])

    if data.client_uid:
        old = _existing(db, device.id, data.client_uid)
        if old is not None:
            response.status_code = status.HTTP_200_OK
            return to_out(old, device.name)

    rel_path = None
    if image is not None:
        raw = await image.read(settings.max_image_bytes + 1)       # بیشتر از سقف نمی‌خوانیم
        if len(raw) > settings.max_image_bytes:
            raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "حجم عکس بیش از حد مجاز است")
        kind = sniff_image(raw)
        if kind is None:
            raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "فقط JPEG یا PNG پذیرفته می‌شود")
        now = datetime.now(timezone.utc)
        folder = UPLOAD_ROOT / now.strftime("%Y") / now.strftime("%m")
        folder.mkdir(parents=True, exist_ok=True)
        name = "%s.%s" % (uuid.uuid4().hex, kind[0])                # نام را خودمان می‌سازیم، نه کاربر
        (folder / name).write_bytes(raw)
        rel_path = "%s/%s/%s" % (now.strftime("%Y"), now.strftime("%m"), name)

    det = Detection(device_id=device.id, image_path=rel_path, **data.model_dump())
    db.add(det)
    try:
        db.commit()
    except IntegrityError:                  # دو ارسال هم‌زمان با یک client_uid
        db.rollback()
        if rel_path:
            (UPLOAD_ROOT / rel_path).unlink(missing_ok=True)
        old = _existing(db, device.id, data.client_uid) if data.client_uid else None
        if old is None:
            raise
        response.status_code = status.HTTP_200_OK
        return to_out(old, device.name)
    db.refresh(det)
    return to_out(det, device.name)


# ---------- نمایش برای کاربران (توکن ورود) ----------
@router.get("", response_model=DetectionPage)
def list_detections(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    device_id: int | None = None,
    method: str | None = Query(default=None, max_length=30),
    found: bool | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conds = []
    if date_from:
        conds.append(EVENT_TIME >= _to_utc(date_from))
    if date_to:
        conds.append(EVENT_TIME <= _to_utc(date_to))
    if device_id is not None:
        conds.append(Detection.device_id == device_id)
    if method:
        conds.append(Detection.method == method)
    if found is not None:
        conds.append(Detection.found == found)

    total = db.scalar(select(func.count()).select_from(Detection).where(*conds))
    rows = db.execute(
        select(Detection, Device.name).join(Device, Device.id == Detection.device_id)
        .where(*conds).order_by(EVENT_TIME.desc(), Detection.id.desc()).limit(limit).offset(offset)
    ).all()
    return DetectionPage(total=total, items=[to_out(d, n) for d, n in rows])


def _get_or_404(db: Session, detection_id: int) -> tuple[Detection, str]:
    row = db.execute(select(Detection, Device.name).join(Device, Device.id == Detection.device_id)
                     .where(Detection.id == detection_id)).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "تشخیص پیدا نشد")
    return row[0], row[1]


@router.get("/{detection_id}", response_model=DetectionOut)
def get_detection(detection_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    det, name = _get_or_404(db, detection_id)
    return to_out(det, name)


@router.get("/{detection_id}/image")
def get_image(detection_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    det, _ = _get_or_404(db, detection_id)
    if det.image_path is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "این تشخیص عکس ندارد")
    path = (UPLOAD_ROOT / det.image_path).resolve()
    if UPLOAD_ROOT not in path.parents or not path.is_file():        # جلوگیری از خروج از پوشه‌ی uploads
        raise HTTPException(status.HTTP_404_NOT_FOUND, "فایل عکس پیدا نشد")
    media = "image/png" if path.suffix == ".png" else "image/jpeg"
    return FileResponse(path, media_type=media, headers={"X-Content-Type-Options": "nosniff"})


@router.delete("/{detection_id}", status_code=204)
def delete_detection(detection_id: int, db: Session = Depends(get_db),
                     admin: User = Depends(require_roles("admin"))):
    det, name = _get_or_404(db, detection_id)
    if det.image_path:
        path = (UPLOAD_ROOT / det.image_path).resolve()
        if UPLOAD_ROOT in path.parents:
            path.unlink(missing_ok=True)
    db.delete(det)
    db.add(AuditLog(user_id=admin.id, username=admin.username,
                    action="detection_deleted:%d (%s)" % (detection_id, name)))
    db.commit()
