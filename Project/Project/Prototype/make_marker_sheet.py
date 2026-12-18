import cv2
import numpy as np

# ---------- تنظیمات ----------
page_w, page_h = 2480, 1400       # عرض A4 با ۳۰۰ dpi؛ ارتفاع نصف‌صفحه
box = 600                         # اندازه‌ی الگو و نشانگر روی کاغذ (پیکسل) ≈ ۵ سانتی‌متر
marker_id = 0

pattern = cv2.imread("pattern/pattern.png")
ph, pw = pattern.shape[:2]
f = box / max(pw, ph)             # ضریب بزرگ‌کردن الگو روی برگه
pattern_big = cv2.resize(pattern, (round(pw * f), round(ph * f)), interpolation=cv2.INTER_AREA)

sheet = np.full((page_h, page_w, 3), 255, np.uint8)

# مرکز الگو (چپ) و مرکز نشانگر (راست) روی برگه
pattern_center = (340 + box // 2, 400 + box // 2)
marker_left, marker_top = 1540, 400

# چسباندن الگو، وسط جایگاه خودش
h2, w2 = pattern_big.shape[:2]
x0 = pattern_center[0] - w2 // 2
y0 = pattern_center[1] - h2 // 2
sheet[y0:y0 + h2, x0:x0 + w2] = pattern_big

# ساخت و چسباندن نشانگر ArUco
dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
marker = cv2.aruco.generateImageMarker(dictionary, marker_id, box)
sheet[marker_top:marker_top + box, marker_left:marker_left + box] = cv2.cvtColor(marker, cv2.COLOR_GRAY2BGR)

cv2.imwrite("marker_sheet.png", sheet)

# اطلاعات لازم برای محاسبه‌ی حقیقت مبنا بعداً
marker_corners = np.float32([[marker_left, marker_top],
                             [marker_left + box, marker_top],
                             [marker_left + box, marker_top + box],
                             [marker_left, marker_top + box]])
np.savez("sheet_info.npz", f=f, pw=pw, ph=ph,
         pattern_center=np.float32(pattern_center), marker_corners=marker_corners)
print("ساخته شد: marker_sheet.png و sheet_info.npz")