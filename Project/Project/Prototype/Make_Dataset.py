import cv2
import numpy as np
import random
import csv
import os
import glob

random.seed(42)   # بذر ثابت، تا هر بار اجرا همان داده‌ها ساخته شود

# ---------- تنظیمات ----------
pattern_path = "pattern/pattern.png"
bg_folder = "backgrounds"
out_root = "dataset"
W, H = 640, 480   # اندازه‌ی تصویر نهایی

# ---------- خواندن الگو و پس‌زمینه‌ها ----------
pattern = cv2.imread(pattern_path)
ph, pw = pattern.shape[:2]

bg_list = []
for path in sorted(glob.glob(bg_folder + "/*.png")):
    bg = cv2.imread(path)
    bg = cv2.resize(bg, (W, H))   # همه‌ی پس‌زمینه‌ها هم‌اندازه شوند
    bg_list.append(bg)


def make_one_image(bg, angle, scale):
    # شعاع الگو بعد از تغییر اندازه، تا الگو از تصویر بیرون نزند
    r = 0.5 * scale * np.sqrt(pw ** 2 + ph ** 2)
    cx = random.uniform(r, W - r)   # مرکز الگو (x)
    cy = random.uniform(r, H - r)   # مرکز الگو (y)

    # ماتریس چرخش و تغییر اندازه حول مرکز الگو
    M = cv2.getRotationMatrix2D((pw / 2, ph / 2), angle, scale)
    # جابه‌جایی مرکز الگو به نقطه‌ی (cx, cy)
    M[0, 2] += cx - pw / 2
    M[1, 2] += cy - ph / 2

    warped = cv2.warpAffine(pattern, M, (W, H))
    mask = cv2.warpAffine(np.full((ph, pw), 255, np.uint8), M, (W, H))

    out = bg.copy()
    out[mask > 127] = warped[mask > 127]   # چسباندن الگو روی پس‌زمینه
    return out, cx, cy


def make_set(name, n, angle_range, scale_range):
    folder = out_root + "/" + name
    os.makedirs(folder, exist_ok=True)
    rows = []
    for i in range(n):
        bg = random.choice(bg_list)
        angle = random.uniform(angle_range[0], angle_range[1])
        scale = random.uniform(scale_range[0], scale_range[1])
        img, cx, cy = make_one_image(bg, angle, scale)

        file_name = "img_%03d.png" % i
        cv2.imwrite(folder + "/" + file_name, img)
        rows.append([file_name, cx, cy, angle, scale])

    # ذخیره‌ی حقیقت مبنا
    with open(folder + "/truth.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["file", "cx", "cy", "angle", "scale"])
        writer.writerows(rows)


make_set("angle_only", 100, (0, 360), (1.0, 1.0))
make_set("scale_only", 100, (0, 0), (0.5, 1.5))
make_set("mixed", 200, (0, 360), (0.5, 1.5))

# تصاویر بدون الگو (برای سنجش هشدار اشتباه)
os.makedirs(out_root + "/no_pattern", exist_ok=True)
for i, bg in enumerate(bg_list):
    cv2.imwrite(out_root + "/no_pattern/img_%03d.png" % i, bg)

########################## Update #########3

# ساخت تصاویر بدون الگو با تنوع بیشتر
os.makedirs(out_root + "/no_pattern", exist_ok=True)
count = 0
for bg in bg_list:
    for k in range(10):
        img = bg.copy()
        if random.random() < 0.5:
            img = cv2.flip(img, 1)                    # وارونگی افقی
        # برش تصادفی و بزرگ‌کردن به اندازه‌ی اصلی
        x0 = random.randint(0, W // 4)
        y0 = random.randint(0, H // 4)
        crop = img[y0:y0 + 3 * H // 4, x0:x0 + 3 * W // 4]
        img = cv2.resize(crop, (W, H))
        cv2.imwrite(out_root + "/no_pattern/img_%03d.png" % count, img)
        count += 1