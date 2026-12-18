import cv2
import csv
import numpy as np
from tools import prepare
from methods import prepare_hu_pattern, find_hu

filter_name = "none"
L = 256
invert_pattern = True    # بعد از دیدن hu_pattern_check.png تصمیم بگیرید و برای همه‌ی تصاویر ثابت نگه دارید

pattern = prepare(cv2.imread("pattern/pattern.png"), filter_name, L)
pat = prepare_hu_pattern(pattern, invert_pattern)

# چپ: الگو | وسط: دودویی | راست: شکلی که روش می‌بیند
check = np.hstack([pattern, pat["binary"], pat["mask"]])
cv2.imwrite("hu_pattern_check.png", check)

rows = list(csv.reader(open("dataset/mixed/truth.csv")))[1:4]
for row in rows:
    scene_color = cv2.imread("dataset/mixed/" + row[0])
    scene = prepare(scene_color, filter_name, L)
    true_cx, true_cy, true_angle, true_scale = [float(v) for v in row[1:5]]

    result = find_hu(scene, pat)
    if result is None:
        print(row[0], "| پیدا نشد")
        continue

    pos_err = np.hypot(result["cx"] - true_cx, result["cy"] - true_cy)
    angle_err = abs((result["angle"] - true_angle + 180) % 360 - 180)
    print(row[0], "| خطای محل: %.1f px" % pos_err,
          "| خطای زاویه: %.1f°" % angle_err,
          "| اندازه‌ی واقعی %.2f، یافته‌شده %.2f" % (true_scale, result["scale"]),
          "| IoU: %d%%" % result["score"])

    # سبز: کانتور انتخاب‌شده | قرمز: کادر الگو
    out = scene_color.copy()
    cv2.drawContours(out, [result["contour"]], -1, (0, 255, 0), 2)
    corners = np.float32([[0, 0], [pat["w"], 0], [pat["w"], pat["h"]], [0, pat["h"]]]).reshape(-1, 1, 2)
    box = cv2.transform(corners, result["M"]).astype(np.int32)
    cv2.polylines(out, [box], True, (0, 0, 255), 2)
    cv2.imwrite("hu_check_" + row[0], out)