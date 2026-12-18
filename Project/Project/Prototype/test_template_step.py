import cv2
import csv
import numpy as np
from tools import prepare, make_templates, filters
from methods import find_template

filter_name = "none"
L = 256
bad_list = [27, 29, 34, 39]       # تصاویر شکست‌خورده‌ی گام ۱۰ درجه
step_list = [10, 5, 2.5]

pattern_gray = cv2.imread("pattern/pattern.png", 0)
rows = list(csv.reader(open("dataset/mixed/truth.csv")))[1:41]

for step in step_list:
    templates = make_templates(pattern_gray, step, 0.5, 1.5, 0.1, L=L, filter_func=filters[filter_name])
    print("--- گام زاویه:", step, "| تعداد قالب‌ها:", len(templates), "---")
    for i in bad_list:
        row = rows[i]
        scene = prepare(cv2.imread("dataset/mixed/" + row[0]), filter_name, L)
        true_cx, true_cy, true_angle, true_scale = [float(v) for v in row[1:5]]
        result = find_template(scene, templates)
        pos_err = np.hypot(result["cx"] - true_cx, result["cy"] - true_cy)
        angle_err = abs((result["angle"] - true_angle + 180) % 360 - 180)
        print("تصویر %2d | خطای محل %6.1f px | خطای زاویه %5.1f° | اندازه‌ی واقعی %.2f، یافته %.2f | امتیاز %.3f" % (
            i, pos_err, angle_err, true_scale, result["scale"], result["score"]))