"""شبیه‌ساز لیفتراک: دوربین لپ‌تاپ + تشخیص الگو، با تنظیمات زنده از سرور.

روش، فیلتر، L، آستانه‌ی امتیاز، فاصله‌ی ارسال و ارسال عکس از صفحه‌ی «تنظیمات» وب تعیین می‌شود و
هر ~۵ ثانیه از سرور گرفته می‌شود؛ بدون راه‌اندازی دوباره‌ی برنامه اعمال می‌شود.

این فایل فقط یک نمونه است. کلاس Detector را با کد پروژه‌ی خودتان (live_all.py) جایگزین کنید؛
کافی است همان الگو را رعایت کند: configure(settings) و detect(frame) → (dict نتیجه، چهارگوشه یا None).

اجرا:
    pip install httpx opencv-python numpy
    python example_camera.py --key wk_... --template label.png [--url http://127.0.0.1:8000] [--show]
"""
import argparse
import logging
import math
import time

import cv2
import numpy as np

from warehouse_client import WarehouseClient


def preprocess(gray, filter_name, L):
    """فیلتر انتخاب‌شده، سپس کمی‌سازی به L سطح خاکستری."""
    if filter_name == "gaussian":
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
    elif filter_name == "median":
        gray = cv2.medianBlur(gray, 5)
    elif filter_name == "bilateral":
        gray = cv2.bilateralFilter(gray, 7, 50, 50)
    elif filter_name == "clahe":
        gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    if L < 256:
        q = (gray.astype(np.float32) * L / 256.0).astype(np.int32)            # 0 .. L-1
        gray = np.clip(q * (255.0 / (L - 1)), 0, 255).astype(np.uint8)       # برگرداندن به ۰..۲۵۵
    return gray


class Detector:
    @staticmethod
    def create(method):
        # OpenCV 4: cv2.AKAZE_create؛ OpenCV 5: داخل cv2.xfeatures2d (بسته‌ی opencv-contrib-python)
        if method == "ORB":
            return cv2.ORB_create(1500)
        name = method + "_create"
        for mod in (cv2, getattr(cv2, "xfeatures2d", None)):
            if mod is not None and hasattr(mod, name):
                return getattr(mod, name)()
        raise RuntimeError("روش %s در این نسخه‌ی OpenCV نیست (opencv-contrib-python را نصب کنید)" % method)

    def __init__(self, template_gray, min_matches=12):
        self.tpl = template_gray
        self.min_matches = min_matches
        self.key = None
        self.min_score = 0.5

    def configure(self, s):
        self.min_score = float(s["min_score"])
        key = (s["method"], s["filter_name"], int(s["quant_level"]))
        if key == self.key:
            return False
        self.key = key
        self.method, self.filter_name, self.L = key
        self.det = self.create(self.method)
        norm = cv2.NORM_L2 if self.method == "SIFT" else cv2.NORM_HAMMING
        self.bf = cv2.BFMatcher(norm, crossCheck=True)
        self.h, self.w = self.tpl.shape
        self.k_t, self.d_t = self.det.detectAndCompute(preprocess(self.tpl, self.filter_name, self.L), None)
        return True

    def detect(self, frame):
        t0 = time.perf_counter()
        gray = preprocess(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), self.filter_name, self.L)
        k, d = self.det.detectAndCompute(gray, None)
        res = dict(method=self.method, filter_name=self.filter_name, quant_level=self.L, found=False)
        quad = None
        if d is not None and self.d_t is not None and len(k) and len(self.k_t):
            m = sorted(self.bf.match(self.d_t, d), key=lambda x: x.distance)[:80]
            if len(m) >= self.min_matches:
                src = np.float32([self.k_t[x.queryIdx].pt for x in m]).reshape(-1, 1, 2)
                dst = np.float32([k[x.trainIdx].pt for x in m]).reshape(-1, 1, 2)
                H, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
                if H is not None and mask is not None and mask.sum() >= self.min_matches:
                    corners = np.float32([[0, 0], [self.w, 0], [self.w, self.h], [0, self.h]]).reshape(-1, 1, 2)
                    quad = cv2.perspectiveTransform(corners, H).reshape(-1, 2)
                    cx, cy = quad.mean(axis=0)
                    angle = math.degrees(math.atan2(H[1, 0], H[0, 0]))
                    scale = math.sqrt(abs(np.linalg.det(H[:2, :2])))
                    score = float(mask.sum()) / len(m)
                    if scale > 0 and score >= self.min_score:          # آستانه‌ی min_score از تنظیمات سرور
                        res.update(found=True, cx=float(cx), cy=float(cy), angle=angle, scale=scale, score=score)
                    else:
                        quad = None
        res["ms"] = (time.perf_counter() - t0) * 1000
        return res, quad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True, help="کلید دستگاه")
    ap.add_argument("--template", required=True, help="عکس الگوی برچسب (همان که به دنبالش می‌گردیم)")
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--min-matches", type=int, default=12)
    ap.add_argument("--show", action="store_true", help="نمایش تصویر زنده (کلید q برای خروج)")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    tpl = cv2.imread(a.template, cv2.IMREAD_GRAYSCALE)
    if tpl is None:
        raise SystemExit("الگو خوانده نشد: " + a.template)
    cap = cv2.VideoCapture(a.camera)
    if not cap.isOpened():
        raise SystemExit("دوربین باز نشد.")
    wc = WarehouseClient(a.url, a.key, spool_dir="spool")
    det = Detector(tpl, a.min_matches)
    last_sent = 0.0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            s = wc.settings                              # تنظیمات فعلی؛ هر فریم خوانده می‌شود، پس تغییر فوراً اثر می‌کند
            if det.configure(s):
                logging.info("پیکربندی تشخیص: روش=%s فیلتر=%s L=%s (نسخه‌ی تنظیمات %s)",
                             det.method, det.filter_name, det.L, s["version"])
            res, quad = det.detect(frame)
            vis = frame
            if quad is not None:
                vis = frame.copy()
                cv2.polylines(vis, [quad.astype(np.int32)], True, (0, 255, 0), 3)
            if time.time() - last_sent >= s["send_interval"]:     # هر فریم نفرستید؛ پهنای باند و پایگاه داده پر می‌شود
                last_sent = time.time()
                wc.send(res, vis if s["send_images"] else None)
                print("sent %s/%s L=%s found=%s score=%s ms=%.1f queue=%d online=%s v%s" %
                      (res["method"], res["filter_name"], res["quant_level"], res["found"], res.get("score"),
                       res["ms"], wc.pending(), wc.online, s["version"]))
            if a.show:
                cv2.imshow("forklift", vis)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        wc.close()


if __name__ == "__main__":
    main()
