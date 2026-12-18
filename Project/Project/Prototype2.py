# -*- coding: utf-8 -*-
# نسخه دوم: یافتن الگو در تصویر زنده دوربین لپ‌تاپ و زوم روی آن
# اجرا:  python template_match_camera_zoom.py template.png
# کلیدها:  c = انتخاب الگوی جدید از دوربین   |   ESC = خروج

import sys
import threading
import time
import cv2
import numpy as np

# ---------- تنظیمات ----------
camera_index = 0                          # شماره دوربین (دوربین لپ‌تاپ معمولاً 0)
process_width = 320                       # عرض تصویر برای پردازش (کوچک‌تر = سریع‌تر)
scale_list = [0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4]              # مقیاس‌های آزمایشی الگو
angle_list = range(0, 360, 15)            # زاویه‌های آزمایشی
threshold = 0.6                           # حداقل امتیاز قابل قبول
zoom_margin = 0.4                         # حاشیه دور الگو هنگام زوم (نسبت به اندازه الگو)
smooth_factor = 0.3                       # نرمی حرکت زوم (کوچک‌تر = نرم‌تر)
lost_limit = 10                           # بعد از چند فریم ناموفق، زوم لغو شود
zoom_window_size = (480, 360)             # اندازه پنجره زوم (عرض، ارتفاع)


# ---------- ساخت نسخه‌های چرخیده الگو (فقط یک‌بار در شروع) ----------
def rotate_with_mask(img, angle):
    """چرخاندن تصویر بدون بریده شدن گوشه‌ها + ساخت ماسک ناحیه معتبر"""
    h, w = img.shape[:2]
    center = (w / 2, h / 2)
    rot_mat = cv2.getRotationMatrix2D(center, angle, 1.0)
    cos_a = abs(rot_mat[0, 0])
    sin_a = abs(rot_mat[0, 1])
    new_w = int(h * sin_a + w * cos_a)
    new_h = int(h * cos_a + w * sin_a)
    rot_mat[0, 2] += new_w / 2 - center[0]
    rot_mat[1, 2] += new_h / 2 - center[1]

    rotated = cv2.warpAffine(img, rot_mat, (new_w, new_h))
    ones = np.full((h, w), 255, dtype=np.uint8)
    mask = cv2.warpAffine(ones, rot_mat, (new_w, new_h))
    mask = (mask > 250).astype(np.uint8) * 255
    return rotated, mask


def build_variants(template_gray, process_ratio):
    """همه ترکیب‌های (مقیاس، زاویه) الگو را از قبل می‌سازد تا در هر فریم دوباره ساخته نشود"""
    base = cv2.resize(template_gray, None, fx=process_ratio, fy=process_ratio)
    variants = []
    for scale in scale_list:
        resized = cv2.resize(base, None, fx=scale, fy=scale)
        if resized.shape[0] < 8 or resized.shape[1] < 8:
            continue
        for angle in angle_list:
            rotated, mask = rotate_with_mask(resized, angle)
            variants.append({"scale": scale, "angle": angle,
                             "img": rotated, "mask": mask,
                             "base_size": resized.shape[:2]})
    return variants


# ---------- جستجو در یک فریم ----------
def find_template(frame_small_gray, variants):
    """بهترین ترکیب (موقعیت، مقیاس، زاویه) را در فریم کوچک پیدا می‌کند"""
    best = None
    best_score = -1.0
    fh, fw = frame_small_gray.shape[:2]

    for v in variants:
        th, tw = v["img"].shape[:2]
        if th >= fh or tw >= fw:
            continue
        result = cv2.matchTemplate(frame_small_gray, v["img"],
                                   cv2.TM_CCOEFF_NORMED, mask=v["mask"])
        result = np.nan_to_num(result, nan=0.0, posinf=0.0, neginf=0.0)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        if max_val > best_score:
            best_score = max_val
            best = {"score": max_val, "loc": max_loc, "angle": v["angle"],
                    "scale": v["scale"], "size": (th, tw),
                    "base_size": v["base_size"]}
    return best


def get_box_points(best, process_ratio):
    """چهار گوشه کادر چرخیده را در مختصات تصویر اصلی (بزرگ) برمی‌گرداند"""
    th, tw = best["base_size"]
    rh, rw = best["size"]
    x, y = best["loc"]
    cx, cy = x + rw / 2, y + rh / 2
    box = np.array([[-tw / 2, -th / 2], [tw / 2, -th / 2],
                    [tw / 2, th / 2], [-tw / 2, th / 2]])
    rad = np.deg2rad(best["angle"])
    rot = np.array([[np.cos(rad), np.sin(rad)], [-np.sin(rad), np.cos(rad)]])
    pts = box @ rot.T + [cx, cy]
    return pts / process_ratio


# ---------- تابع کمکی زوم ----------
def make_zoom_rect(pts, frame_w, frame_h):
    """مستطیل زوم (x1, y1, x2, y2) با حفظ نسبت تصویر پنجره زوم"""
    x_min, y_min = pts.min(axis=0)
    x_max, y_max = pts.max(axis=0)
    cx, cy = (x_min + x_max) / 2, (y_min + y_max) / 2
    w = (x_max - x_min) * (1 + 2 * zoom_margin)
    h = (y_max - y_min) * (1 + 2 * zoom_margin)

    aspect = zoom_window_size[0] / zoom_window_size[1]
    if w / h < aspect:
        w = h * aspect
    else:
        h = w / aspect
    w = min(w, frame_w)
    h = min(h, frame_h)

    x1 = min(max(cx - w / 2, 0), frame_w - w)
    y1 = min(max(cy - h / 2, 0), frame_h - h)
    return np.array([x1, y1, x1 + w, y1 + h])


# ---------- ریسه پردازش (تا نمایش زنده کند نشود) ----------
class Detector(threading.Thread):
    def __init__(self, variants, process_ratio):
        super().__init__(daemon=True)
        self.variants = variants
        self.process_ratio = process_ratio
        self.lock = threading.Lock()
        self.latest_frame = None      # آخرین فریم برای پردازش
        self.result = None            # آخرین نتیجه (None = پیدا نشد)
        self.running = True
        self.result_id = 0

    def set_variants(self, variants):
        with self.lock:
            self.variants = variants

    def push_frame(self, frame_gray_small):
        with self.lock:
            self.latest_frame = frame_gray_small

    def get_result(self):
        with self.lock:
            return self.result, self.result_id

    def run(self):
        while self.running:
            with self.lock:
                frame = self.latest_frame
                self.latest_frame = None
                variants = self.variants
            if frame is None:
                time.sleep(0.005)
                continue
            best = find_template(frame, variants)
            with self.lock:
                if best is not None and best["score"] >= threshold:
                    self.result = best
                else:
                    self.result = None
                self.result_id += 1


def load_template(path):
    img = cv2.imread(path)
    if img is None:
        print("فایل الگو خوانده نشد:", path)
        sys.exit(1)
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def main():
    template_path = sys.argv[1] if len(sys.argv) > 1 else "template4.png"
    template_gray = load_template(template_path)

    cap = cv2.VideoCapture(camera_index)
    ok, frame = cap.read()
    if not ok:
        print("دوربین باز نشد (شماره دوربین یا دسترسی سیستم‌عامل را بررسی کنید)")
        return

    frame_h, frame_w = frame.shape[:2]
    process_ratio = process_width / frame_w
    print("در حال ساخت نسخه‌های الگو ...")
    variants = build_variants(template_gray, process_ratio)
    print("تعداد نسخه‌ها:", len(variants))

    detector = Detector(variants, process_ratio)
    detector.start()

    zoom_rect = None          # مستطیل فعلی زوم (نرم‌شده)
    lost_count = 0
    last_id = -1

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        # ارسال فریم کوچک‌شده به ریسه پردازش
        small = cv2.resize(frame, None, fx=process_ratio, fy=process_ratio)
        detector.push_frame(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY))

        result, result_id = detector.get_result()
        display = frame.copy()

        if result_id != last_id:          # نتیجه جدید رسیده
            last_id = result_id
            if result is None:
                lost_count += 1
            else:
                lost_count = 0

        if result is not None:
            pts = get_box_points(result, process_ratio)
            cv2.polylines(display, [pts.astype(np.int32)], True, (0, 255, 0), 2)
            text = "score=%.2f angle=%d scale=%.1f" % (result["score"], result["angle"], result["scale"])
            cv2.putText(display, text, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

            target_rect = make_zoom_rect(pts, frame_w, frame_h)
            if zoom_rect is None:
                zoom_rect = target_rect
            else:
                # حرکت نرم به سمت مستطیل هدف
                zoom_rect = zoom_rect + smooth_factor * (target_rect - zoom_rect)

        if lost_count > lost_limit:
            zoom_rect = None
            cv2.putText(display, "not found", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

        cv2.imshow("camera", display)

        if zoom_rect is not None:
            x1, y1, x2, y2 = zoom_rect.astype(int)
            crop = frame[y1:y2, x1:x2]
            if crop.size > 0:
                zoomed = cv2.resize(crop, zoom_window_size, interpolation=cv2.INTER_CUBIC)
                cv2.imshow("zoom", zoomed)
        else:
            try:
                cv2.destroyWindow("zoom")
            except cv2.error:
                pass

        key = cv2.waitKey(1) & 0xFF
        if key == 27:                       # ESC
            break
        if key == ord("c"):                 # انتخاب الگوی جدید با ماوس
            roi = cv2.selectROI("camera", frame, showCrosshair=False)
            if roi[2] > 10 and roi[3] > 10:
                x, y, w, h = roi
                template_gray = cv2.cvtColor(frame[y:y + h, x:x + w], cv2.COLOR_BGR2GRAY)
                detector.set_variants(build_variants(template_gray, process_ratio))
                zoom_rect = None
                lost_count = 0

    detector.running = False
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()