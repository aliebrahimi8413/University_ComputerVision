# کلاینت لیفتراک

اتصال کد تشخیص (مثلاً live_all.py) به سرور با سه خط:

```python
from warehouse_client import WarehouseClient
wc = WarehouseClient("http://127.0.0.1:8000", api_key="wk_...")            # یک بار، ابتدای برنامه
wc.send(dict(method="ORB", filter_name="none", quant_level=8, found=True,
             cx=cx, cy=cy, angle=angle, scale=scale, score=score, ms=ms), frame)   # هر نتیجه
wc.close()                                                                  # پایان برنامه
```

- تنظیمات زنده: `wc.settings` (dict) هر ~۵ ثانیه از سرور تازه می‌شود و روی دیسک (`spool/settings.cache`) هم نگه داشته می‌شود:
  `s = wc.settings; s["method"], s["filter_name"], s["quant_level"], s["min_score"], s["send_interval"], s["send_images"]`.
  هر فریم یک بار بخوانید و اگر روش/فیلتر/L عوض شده بود، تشخیص‌دهنده را دوباره بسازید (نمونه: `Detector.configure` در `example_camera.py`).
  اختیاری: `WarehouseClient(..., on_settings=تابع)` هنگام رسیدن نسخه‌ی جدید صدا زده می‌شود (در نخ پس‌زمینه).
- `frame` می‌تواند آرایه‌ی OpenCV (با کادر رسم‌شده) یا bytes یا None باشد.
- هر فریم را نفرستید؛ مثلاً هر ۱ تا ۲ ثانیه یا فقط وقتی نتیجه تغییر کرد.
- اگر شبکه قطع شود، نتایج در پوشه‌ی `spool/` می‌مانند و بعد از وصل شدن به‌ترتیب فرستاده می‌شوند.
- نتیجه‌ای که سرور رد کند (داده‌ی نامعتبر) به `spool/rejected/` می‌رود.

اجرا و آزمون:

    pip install -r requirements.txt
    python example_camera.py --key wk_... --template label.png --show
    python -m pytest
