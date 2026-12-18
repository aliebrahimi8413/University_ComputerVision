import cv2
import csv
import numpy as np
from tools import prepare
from methods import find_orb

filter_name = "none"
L = 256

pattern_color = cv2.imread("pattern/pattern.png")
pattern = prepare(pattern_color, filter_name, L)    # الگو هم همان مسیر پیش‌پردازش را می‌گذراند
ph, pw = pattern.shape

rows = list(csv.reader(open("dataset/mixed/truth.csv")))[1:4]

for row in rows:
    scene_color = cv2.imread("dataset/mixed/" + row[0])
    scene = prepare(scene_color, filter_name, L)
    true_cx, true_cy, true_angle, true_scale = [float(v) for v in row[1:5]]

    result = find_orb(scene, pattern)
    if result is None:
        print(row[0], "| پیدا نشد")
        continue

    pos_err = np.hypot(result["cx"] - true_cx, result["cy"] - true_cy)
    angle_err = abs((result["angle"] - true_angle + 180) % 360 - 180)
    print(row[0], "| خطای محل: %.1f px" % pos_err,
          "| خطای زاویه: %.1f°" % angle_err,
          "| اندازه‌ی واقعی %.2f، یافته‌شده %.2f" % (true_scale, result["scale"]),
          "| جفت‌های درست:", result["score"])

    # رسم کادر الگو روی تصویر برای بررسی چشمی
    corners = np.float32([[0, 0], [pw, 0], [pw, ph], [0, ph]]).reshape(-1, 1, 2)
    box = cv2.transform(corners, result["M"]).astype(np.int32)
    out = scene_color.copy()
    cv2.polylines(out, [box], True, (0, 0, 255), 2)
    cv2.imwrite("orb_check_" + row[0], out)