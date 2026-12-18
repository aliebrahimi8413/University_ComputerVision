"""کتابخانه‌ی ارسال نتیجه‌ی تشخیص از لیفتراک به سرور.

استفاده (دو سه خط به کد تشخیص اضافه می‌شود):

    from warehouse_client import WarehouseClient
    wc = WarehouseClient("http://192.168.1.10:8000", api_key="wk_...")
    ...
    wc.send(dict(method="ORB", found=True, cx=..., cy=..., angle=..., scale=..., score=..., ms=...), frame)
    ...
    wc.close()

ویژگی‌ها
- send() فوری برمی‌گردد و حلقه‌ی تشخیص را کند نمی‌کند؛ ارسال در یک نخ پس‌زمینه انجام می‌شود.
- هر نتیجه ابتدا روی دیسک (پوشه‌ی spool) ذخیره می‌شود. اگر شبکه‌ی بی‌سیم انبار قطع شود یا برنامه ببندد،
  چیزی گم نمی‌شود و بعداً به‌ترتیب فرستاده می‌شود.
- زمان ثبت (captured_at) روی خود لیفتراک ثبت می‌شود، نه هنگام ارسال.
- client_uid یکتا برای هر نتیجه: اگر پاسخ سرور گم شود و دوباره بفرستیم، سرور تکراری ذخیره نمی‌کند.
- هر poll_every ثانیه (پیش‌فرض ۵) تنظیمات را از سرور می‌پرسد (polling). همین درخواست، ضربانِ «آنلاین بودن» هم هست.
  تنظیمات فعلی از wc.settings خوانده می‌شود (روش، فیلتر، L، آستانه، فاصله‌ی ارسال، ارسال عکس).
  آخرین تنظیمات روی دیسک (spool/settings.cache) هم نگه داشته می‌شود تا بعد از راه‌اندازی بدون شبکه هم کار کند.

    s = wc.settings            # dict: method, filter_name, quant_level, min_score, send_interval, send_images, version
"""
import json
import logging
import math
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx

log = logging.getLogger("warehouse_client")

# تنظیمات پیش‌فرض تا وقتی اولین پاسخ سرور نرسیده (باید با schemas.py سرور یکی باشد)
DEFAULT_SETTINGS = {"method": "ORB", "filter_name": "none", "quant_level": 8, "min_score": 0.5,
                    "send_interval": 2.0, "send_images": True, "version": 0}

FIELDS = ("method", "filter_name", "quant_level", "found", "cx", "cy", "angle", "scale", "score", "ms")
MAX_IMAGE_BYTES = 1_900_000          # کمی کمتر از سقف ۲ مگابایتی سرور


def _clean(v):
    # numpy → عدد پایتون؛ NaN و Infinity (که سرور رد می‌کند) → None
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return v


def encode_image(img, quality=80):
    """bytes یا آرایه‌ی numpy (BGR) را به JPEG کمتر از سقف سرور تبدیل می‌کند. None یعنی عکس نداریم."""
    if img is None:
        return None
    if isinstance(img, (bytes, bytearray)):
        return bytes(img)
    import cv2
    while quality >= 30:
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
        if ok and len(buf) <= MAX_IMAGE_BYTES:
            return buf.tobytes()
        quality -= 15
    h, w = img.shape[:2]                                  # هنوز بزرگ است: کوچک می‌کنیم
    return encode_image(cv2.resize(img, (w // 2, h // 2)), 70)


class WarehouseClient:
    def __init__(self, base_url, api_key, spool_dir="spool", timeout=5.0, max_queue=500,
                 poll_every=5.0, retry_base=1.0, retry_max=30.0, on_settings=None, transport=None, start=True):
        self.spool = Path(spool_dir)
        self.rejected = self.spool / "rejected"
        self.rejected.mkdir(parents=True, exist_ok=True)
        self.max_queue = max_queue
        self.poll_every = poll_every
        self.on_settings = on_settings           # تابع اختیاری: وقتی نسخه‌ی جدید تنظیمات رسید، با dict آن صدا زده می‌شود
        self._settings = dict(DEFAULT_SETTINGS)
        self._settings_file = self.spool / "settings.cache"      # پسوند json نباشد؛ صف ارسال همه‌ی *.json را می‌خواند
        self._load_cached_settings()
        self.retry_base = retry_base
        self.retry_max = retry_max
        self.http = httpx.Client(base_url=base_url.rstrip("/"), headers={"X-API-Key": api_key},
                                 timeout=timeout, transport=transport)
        self.online = False
        self.auth_failed = False
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="warehouse-sender", daemon=True)
        if start:
            self._thread.start()

    # ---------- API عمومی ----------
    def send(self, result: dict, image=None):
        """نتیجه را در صف می‌گذارد و بلافاصله برمی‌گردد. image: bytes یا آرایه‌ی numpy یا None."""
        meta = {k: _clean(result[k]) for k in FIELDS if k in result}
        meta.setdefault("filter_name", "none")
        meta["captured_at"] = datetime.now(timezone.utc).isoformat()
        meta["client_uid"] = str(uuid.uuid4())
        img = encode_image(image)
        name = "%020d_%s" % (time.time_ns(), meta["client_uid"][:8])
        with self._lock:
            if img:
                (self.spool / (name + ".jpg")).write_bytes(img)
            tmp = self.spool / (name + ".tmp")
            tmp.write_text(json.dumps(meta), encoding="utf-8")
            tmp.rename(self.spool / (name + ".json"))      # نام نهایی آخر می‌آید تا فایل نیمه‌کاره خوانده نشود
            self._trim()
        self._wake.set()
        return meta["client_uid"]

    @property
    def settings(self):
        """آخرین تنظیمات شناخته‌شده (نسخه‌ی کپی؛ بی‌خطر برای خواندن از هر نخ)."""
        with self._lock:
            return dict(self._settings)

    def pending(self):
        return len(self._items())

    def close(self, flush_seconds=5.0):
        """تا flush_seconds ثانیه برای خالی شدن صف صبر می‌کند، بعد نخ را می‌بندد (باقی‌مانده روی دیسک می‌ماند)."""
        end = time.time() + flush_seconds
        while self.pending() and time.time() < end and self.online:
            self._wake.set()
            time.sleep(0.1)
        self._stop.set()
        self._wake.set()
        if self._thread.is_alive():
            self._thread.join(timeout=2)
        self.http.close()

    # ---------- داخلی ----------
    def _items(self):
        return sorted(self.spool.glob("*.json"))

    def _trim(self):
        items = self._items()
        for old in items[: max(0, len(items) - self.max_queue)]:      # قدیمی‌ترین‌ها حذف می‌شوند
            log.warning("صف پر است؛ %s حذف شد", old.name)
            self._remove(old)

    @staticmethod
    def _remove(json_path: Path):
        json_path.unlink(missing_ok=True)
        json_path.with_suffix(".jpg").unlink(missing_ok=True)

    def _park(self, json_path: Path):
        # نتیجه‌ای که سرور قطعاً نمی‌پذیرد (مثلاً داده‌ی نامعتبر)؛ برای بررسی کنار گذاشته می‌شود تا صف گیر نکند
        for p in (json_path, json_path.with_suffix(".jpg")):
            if p.exists():
                p.replace(self.rejected / p.name)

    def _post_one(self, json_path: Path):
        """True = ارسال/حذف شد؛ False = بعداً دوباره."""
        meta = json_path.read_text(encoding="utf-8")
        img_path = json_path.with_suffix(".jpg")
        files = {"meta": (None, meta)}                    # همیشه multipart، با یا بدون عکس
        if img_path.exists():
            files["image"] = ("frame.jpg", img_path.read_bytes(), "image/jpeg")
        r = self.http.post("/api/detections", files=files)
        if r.status_code in (200, 201):
            self._remove(json_path)
            return True
        if r.status_code in (401, 403):
            self.auth_failed = True                       # کلید ابطال یا عوض شده؛ صف نگه داشته می‌شود
            log.error("سرور کلید را نپذیرفت (%s). کلید را بررسی کنید.", r.status_code)
            return False
        if r.status_code in (408, 429) or r.status_code >= 500:
            return False
        log.error("سرور %s را رد کرد (%s): %s", json_path.name, r.status_code, r.text[:200])
        self._park(json_path)
        return True

    def _load_cached_settings(self):
        try:
            cached = json.loads(self._settings_file.read_text(encoding="utf-8"))
            if isinstance(cached, dict):
                self._settings.update({k: cached[k] for k in DEFAULT_SETTINGS if k in cached})
        except (OSError, ValueError):
            pass

    def _poll(self):
        """تنظیمات را از سرور می‌گیرد (و «زنده بودن» را ثبت می‌کند). True = سرور در دسترس و کلید معتبر."""
        r = self.http.get("/api/device/config", params={"applied": self._settings.get("version", 0)})
        self.auth_failed = r.status_code in (401, 403)
        self.online = r.status_code == 200
        if not self.online:
            return False
        try:
            new = {k: v for k, v in r.json().items() if k in DEFAULT_SETTINGS}
        except ValueError:
            return True
        if new and new != {k: self._settings.get(k) for k in new}:
            with self._lock:
                self._settings.update(new)
            try:
                tmp = self._settings_file.with_suffix(".tmp")
                tmp.write_text(json.dumps(self._settings), encoding="utf-8")
                tmp.replace(self._settings_file)
            except OSError:
                pass
            log.info("تنظیمات جدید (نسخه‌ی %s): %s", new.get("version"), new)
            try:                                       # تأیید فوری دریافت، تا صفحه‌ی تنظیمات سریع «اعمال شد» را نشان دهد
                self.http.get("/api/device/config", params={"applied": self._settings.get("version", 0)})
            except httpx.HTTPError:
                pass
            if self.on_settings:
                try:
                    self.on_settings(self.settings)
                except Exception:                      # خطای تابع کاربر نباید نخ ارسال را بکشد
                    log.exception("on_settings خطا داد")
        return True

    def _run(self):
        delay, last_ping = self.retry_base, 0.0
        while not self._stop.is_set():
            try:
                if time.time() - last_ping >= self.poll_every or not self.online:
                    last_ping = time.time()
                    if not self._poll():
                        raise ConnectionError("config poll failed")
                for path in self._items():
                    if self._stop.is_set():
                        break
                    if not self._post_one(path):
                        raise ConnectionError("send failed")
                    self.online = True                       # نکته: ارسال موفق poll را عقب نمی‌اندازد؛ تنظیمات باید مستقل از ترافیک تازه شوند
                delay = self.retry_base
                self._wake.wait(timeout=self.poll_every)
                self._wake.clear()
            except Exception as e:                        # نخ ارسال نباید با هیچ خطایی بمیرد
                self.online = False
                log.warning("ارسال ناموفق (%s)؛ %.0f ثانیه بعد دوباره", e.__class__.__name__, delay)
                self._stop.wait(delay)
                delay = min(delay * 2, self.retry_max)       # تأخیر نمایی تا سقف ۳۰ ثانیه
