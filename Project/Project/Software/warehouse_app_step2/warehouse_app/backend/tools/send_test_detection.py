# شبیه‌ساز لیفتراک: یک تشخیص آزمایشی (با یک عکس کوچک) به سرور می‌فرستد.
# همین الگو را در live_all.py استفاده کنید.
#
# اجرا:
#   python tools/send_test_detection.py --key wk_xxxxxxxx_... [--url http://127.0.0.1:8000] [--image photo.jpg]
import argparse
import base64
import json
import random
import sys

import httpx

# یک PNG یک‌پیکسلی، برای وقتی که عکسی نداده‌اید
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")

p = argparse.ArgumentParser()
p.add_argument("--key", required=True, help="کلید دستگاه (فقط یک بار هنگام ساخت دستگاه نمایش داده می‌شود)")
p.add_argument("--url", default="http://127.0.0.1:8000")
p.add_argument("--image", help="مسیر یک عکس JPEG/PNG (اختیاری)")
a = p.parse_args()

headers = {"X-API-Key": a.key}
meta = {"method": random.choice(["SIFT", "ORB", "AKAZE"]), "filter_name": "none", "quant_level": 8,
        "found": True, "cx": round(random.uniform(0, 640), 1), "cy": round(random.uniform(0, 480), 1),
        "angle": round(random.uniform(-180, 180), 1), "scale": round(random.uniform(0.5, 2), 2),
        "score": round(random.uniform(0.5, 1), 3), "ms": round(random.uniform(10, 80), 1)}
img = open(a.image, "rb").read() if a.image else TINY_PNG
files = {"image": ("frame", img)}

with httpx.Client(base_url=a.url,headers=headers,timeout=10,trust_env=False) as c:
    if c.get("/api/device/ping").status_code != 200:
        sys.exit("کلید نامعتبر است یا دستگاه ابطال شده.")
    r = c.post("/api/detections", data={"meta": json.dumps(meta)}, files=files)
    print(r.status_code, r.text)
