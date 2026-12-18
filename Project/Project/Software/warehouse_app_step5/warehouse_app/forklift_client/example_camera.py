"""شبیه‌ساز لیفتراک: دوربین لپ‌تاپ + تشخیص الگو با ORB، و ارسال نتیجه به سرور.

این فایل فقط یک نمونه است. تابع detect() را با روش‌های پروژه‌ی خودتان (SIFT، AKAZE، ...) یا
خروجی live_all.py جایگزین کنید؛ فقط باید یک dict با کلیدهای زیر برگرداند.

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

ap = argparse.ArgumentParser()
ap.add_argument("--key", required=True, help="کلید دستگاه")
ap.add_argument("--template", required=True, help="عکس الگوی برچسب (همان که به دنبالش می‌گردیم)")
ap.add_argument("--url", default="http://127.0.0.1:8000")
ap.add_argument("--camera", type=int, default=0)
ap.add_argument("--interval", type=float, default=2.0, help="حداقل فاصله‌ی ارسال دو نتیجه (ثانیه)")
ap.add_argument("--min-matches", type=int, default=12)
ap.add_argument("--show", action="store_true", help="نمایش تصویر زنده (کلید q برای خروج)")
a = ap.parse_args()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

tpl = cv2.imread(a.template, cv2.IMREAD_GRAYSCALE)
if tpl is None:
    raise SystemExit("الگو خوانده نشد: " + a.template)
orb = cv2.ORB_create(1500)
bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
k_t, d_t = orb.detectAndCompute(tpl, None)
H_T, W_T = tpl.shape


def detect(frame):
    """خروجی: (dict نتیجه، چهارگوشه‌ی پیدا‌شده یا None). این تابع را با روش خودتان عوض کنید."""
    t0 = time.perf_counter()
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    k, d = orb.detectAndCompute(gray, None)
    res = dict(method="ORB", filter_name="none", quant_level=8, found=False)
    quad = None
    if d is not None and d_t is not None:
        m = sorted(bf.match(d_t, d), key=lambda x: x.distance)[:80]
        if len(m) >= a.min_matches:
            src = np.float32([k_t[x.queryIdx].pt for x in m]).reshape(-1, 1, 2)
            dst = np.float32([k[x.trainIdx].pt for x in m]).reshape(-1, 1, 2)
            H, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
            if H is not None and mask is not None and mask.sum() >= a.min_matches:
                corners = np.float32([[0, 0], [W_T, 0], [W_T, H_T], [0, H_T]]).reshape(-1, 1, 2)
                quad = cv2.perspectiveTransform(corners, H).reshape(-1, 2)
                cx, cy = quad.mean(axis=0)
                angle = math.degrees(math.atan2(H[1, 0], H[0, 0]))
                scale = math.sqrt(abs(np.linalg.det(H[:2, :2])))
                if scale > 0:
                    res.update(found=True, cx=float(cx), cy=float(cy), angle=angle, scale=scale,
                               score=float(mask.sum()) / len(m))
    res["ms"] = (time.perf_counter() - t0) * 1000
    return res, quad


cap = cv2.VideoCapture(a.camera)
if not cap.isOpened():
    raise SystemExit("دوربین باز نشد.")
wc = WarehouseClient(a.url, a.key, spool_dir="spool")
last_sent = 0.0
try:
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        res, quad = detect(frame)
        vis = frame
        if quad is not None:
            vis = frame.copy()
            cv2.polylines(vis, [quad.astype(np.int32)], True, (0, 255, 0), 3)
        if time.time() - last_sent >= a.interval:       # هر فریم نفرستید؛ پهنای باند و پایگاه داده پر می‌شود
            last_sent = time.time()
            wc.send(res, vis)
            print("sent found=%s score=%s ms=%.1f queue=%d online=%s" %
                  (res["found"], res.get("score"), res["ms"], wc.pending(), wc.online))
        if a.show:
            cv2.imshow("forklift", vis)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
except KeyboardInterrupt:
    pass
finally:
    cap.release()
    wc.close()
