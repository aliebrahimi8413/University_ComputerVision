import cv2
import random
import os
import glob

random.seed(5)

# ---------- تنظیمات ----------
bg_folder = "backgrounds"
out_folder = "dataset/no_pattern"    # همان پوشه‌ای که کد ارزیابی از آن می‌خواند
W, H = 640, 480

# ---------- خواندن پس‌زمینه‌ها ----------
bg_list = []
for path in sorted(glob.glob(bg_folder + "/*.png")):
    bg = cv2.imread(path)
    bg = cv2.resize(bg, (W, H))
    bg_list.append(bg)
print("تعداد پس‌زمینه‌ها:", len(bg_list))   # باید بزرگ‌تر از صفر باشد

# ---------- پاک کردن تصاویر قدیمی این پوشه ----------
os.makedirs(out_folder, exist_ok=True)
for old_file in glob.glob(out_folder + "/*.png"):
    os.remove(old_file)

# ---------- ساخت تصاویر جدید ----------
crop_w = 3 * W // 4
crop_h = 3 * H // 4
count = 0
for bg in bg_list:
    for k in range(10):
        img = bg.copy()
        if random.random() < 0.5:
            img = cv2.flip(img, 1)                  # وارونگی افقی
        x0 = random.randint(0, W - crop_w)          # برش تصادفی
        y0 = random.randint(0, H - crop_h)
        crop = img[y0:y0 + crop_h, x0:x0 + crop_w]
        img = cv2.resize(crop, (W, H))              # برگرداندن به اندازه‌ی اصلی
        cv2.imwrite(out_folder + "/img_%03d.png" % count, img)
        count += 1

print("تعداد تصاویر ساخته‌شده:", count)