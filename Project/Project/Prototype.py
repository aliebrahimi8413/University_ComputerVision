# -*- coding: utf-8 -*-
# نسخه اول: یافتن الگو (template) با تغییر اندازه و زاویه
# روش: جستجوی کامل (brute force) روی چند مقیاس و چند زاویه
# اجرا:  python template_match_scale_rotation.py image.png template.png

import sys
import cv2
import numpy as np

# ---------- تنظیمات ----------
scale_list = np.arange(0.5, 1.51, 0.1)   # مقیاس‌های آزمایشی الگو
angle_list = range(0, 360, 10)           # زاویه‌های آزمایشی (درجه)
threshold = 0.7                          # حداقل امتیاز قابل قبول


def rotate_with_mask(img, angle):
    """چرخاندن تصویر بدون بریده شدن گوشه‌ها + ساخت ماسک ناحیه معتبر"""
    h, w = img.shape[:2]
    center = (w / 2, h / 2)
    rot_mat = cv2.getRotationMatrix2D(center, angle, 1.0)

    # اندازه جدید بوم برای اینکه گوشه‌ها بیرون نزنند
    cos_a = abs(rot_mat[0, 0])
    sin_a = abs(rot_mat[0, 1])
    new_w = int(h * sin_a + w * cos_a)
    new_h = int(h * cos_a + w * sin_a)
    rot_mat[0, 2] += new_w / 2 - center[0]
    rot_mat[1, 2] += new_h / 2 - center[1]

    rotated = cv2.warpAffine(img, rot_mat, (new_w, new_h))
    # ماسک: فقط پیکسل‌های مربوط به خود الگو (نه حاشیه سیاه)
    ones = np.full((h, w), 255, dtype=np.uint8)
    mask = cv2.warpAffine(ones, rot_mat, (new_w, new_h))
    mask = (mask > 250).astype(np.uint8) * 255
    return rotated, mask, rot_mat


def find_template(image_gray, template_gray):
    """بهترین موقعیت، مقیاس و زاویه را برمی‌گرداند"""
    best = {"score": -1, "loc": None, "scale": None, "angle": None, "size": None}

    for scale in scale_list:
        resized = cv2.resize(template_gray, None, fx=scale, fy=scale)
        for angle in angle_list:
            rotated, mask, _ = rotate_with_mask(resized, angle)

            # الگو نباید از تصویر بزرگ‌تر باشد
            if rotated.shape[0] > image_gray.shape[0] or rotated.shape[1] > image_gray.shape[1]:
                continue

            result = cv2.matchTemplate(image_gray, rotated, cv2.TM_CCORR_NORMED, mask=mask)
            result = np.nan_to_num(result, nan=0.0, posinf=0.0, neginf=0.0)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)

            if max_val > best["score"]:
                best = {"score": max_val, "loc": max_loc, "scale": scale,
                        "angle": angle, "size": rotated.shape[:2]}
    return best


def draw_result(image_bgr, template_gray, best):
    """رسم کادر چرخیده روی تصویر اصلی"""
    out = image_bgr.copy()
    th, tw = template_gray.shape[:2]
    s, a = best["scale"], best["angle"]
    rh, rw = best["size"]
    x, y = best["loc"]
    cx, cy = x + rw / 2, y + rh / 2

    # چهار گوشه الگوی مقیاس‌شده، حول مرکز
    box = np.array([[-tw*s/2, -th*s/2], [tw*s/2, -th*s/2],
                    [tw*s/2, th*s/2], [-tw*s/2, th*s/2]])
    # cv2 زاویه مثبت را خلاف جهت ساعت می‌چرخاند؛ در محور تصویر (y به پایین) علامت sin عوض می‌شود
    rad = np.deg2rad(a)
    rot = np.array([[np.cos(rad), np.sin(rad)], [-np.sin(rad), np.cos(rad)]])
    pts = (box @ rot.T + [cx, cy]).astype(np.int32)
    cv2.polylines(out, [pts], True, (0, 255, 0), 2)
    return out


def main():
    if len(sys.argv) < 3:
        print("usage: python template_match_scale_rotation.py image.png template.png")
        return
    image_bgr = cv2.imread(sys.argv[1])
    template_bgr = cv2.imread(sys.argv[2])
    image_gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    template_gray = cv2.cvtColor(template_bgr, cv2.COLOR_BGR2GRAY)

    best = find_template(image_gray, template_gray)
    print("score :", round(float(best["score"]), 3))
    print("scale :", round(float(best["scale"]), 2))
    print("angle :", best["angle"])
    print("loc   :", best["loc"])

    if best["score"] >= threshold:
        cv2.imwrite("result.png", draw_result(image_bgr, template_gray, best))
        print("saved: result.png")
    else:
        print("الگو پیدا نشد (امتیاز کمتر از threshold)")


if __name__ == "__main__":
    main()