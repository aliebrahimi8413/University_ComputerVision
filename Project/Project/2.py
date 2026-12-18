# تشخیص الگو (Template Matching) به صورت بلادرنگ
# Mahdi Alinaghizadeh Ardestani
# tvu.ac.ir

import cv2
import numpy as np
import imutils

font = cv2.FONT_HERSHEY_SIMPLEX
threshold = 0.7

cap = cv2.VideoCapture(0)
template = cv2.imread('template4.png', 0)

# بررسی وجود فایل الگو
if template is None:
    raise FileNotFoundError('template not found')

while True:
    ret, frame = cap.read()
    if not ret:
        break

    # تبدیل مستقیم تصویر BGR به خاکستری
    img_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # بهترین نتیجه در بین همه مقیاس‌ها
    best_val = -1
    best_loc = None
    best_w = 0
    best_h = 0

    # مقیاس‌ها از 0.3 تا 1 در 15 مرحله
    for scale in np.linspace(0.3, 1, 15)[::-1]:
        new_width = int(template.shape[1] * scale)
        if new_width < 1:
            continue
        template_resize = imutils.resize(template, width=new_width)

        h, w = template_resize.shape

        # اگر الگو از تصویر بزرگ‌تر است، این مقیاس رد شود
        if img_gray.shape[0] < h or img_gray.shape[1] < w:
            continue

        res = cv2.matchTemplate(img_gray, template_resize, cv2.TM_CCOEFF_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)

        # ذخیره بهترین تطابق
        if max_val > best_val:
            best_val = max_val
            best_loc = max_loc
            best_w = w
            best_h = h

    # رسم مستطیل و مرکز الگو
    if best_loc is not None and best_val > threshold:
        pt = best_loc
        cv2.rectangle(frame, pt, (pt[0] + best_w, pt[1] + best_h), (0, 255, 0), 3)

        center_x = pt[0] + best_w // 2
        center_y = pt[1] + best_h // 2
        cv2.putText(frame, f'({center_x}, {center_y})', (pt[0], pt[1] - 10),
                    font, 0.6, (0, 255, 0), 2, cv2.LINE_AA)

    cv2.imshow('tracking', frame)

    k = cv2.waitKey(5) & 0xFF
    if k == 27:
        break

cap.release()
cv2.destroyAllWindows()