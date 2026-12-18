# run_template.py
# analyze_template

import cv2
import csv
import time
import numpy as np
from tools import filters, make_templates, prepare
from methods import find_template

filter_name = "none"
L = 256

pattern_gray = cv2.imread("pattern/pattern.png", 0)
templates = make_templates(pattern_gray, 10, 0.5, 1.5, 0.1, L=L, filter_func=filters[filter_name])

rows = list(csv.reader(open("dataset/mixed/truth.csv")))[1:21]   # ۲۰ تصویر اول

pos_errors = []
angle_errors = []
scale_errors = []
scores = []
times = []

for row in rows:
    scene_color = cv2.imread("dataset/mixed/" + row[0])
    scene = prepare(scene_color, filter_name, L)
    true_cx, true_cy, true_angle, true_scale = [float(v) for v in row[1:5]]

    t0 = time.time()
    result = find_template(scene, templates)
    times.append(time.time() - t0)

    pos_errors.append(np.hypot(result["cx"] - true_cx, result["cy"] - true_cy))
    angle_errors.append(abs((result["angle"] - true_angle + 180) % 360 - 180))
    scale_errors.append(abs(result["scale"] - true_scale))
    scores.append(result["score"])

print("خطای محل (میانه): %.2f px، بیشینه: %.2f px" % (np.median(pos_errors), max(pos_errors)))
print("خطای زاویه (میانه): %.2f°، بیشینه: %.2f°" % (np.median(angle_errors), max(angle_errors)))
print("خطای اندازه (میانه): %.3f" % np.median(scale_errors))
print("زمان هر تصویر: %.2f s" % np.mean(times))
print("امتیاز تصاویر دارای الگو: کمینه %.4f، بیشینه %.4f" % (min(scores), max(scores)))

# امتیاز تصاویر بدون الگو (برای تعیین آستانه‌ی «پیدا شد / پیدا نشد»)
no_scores = []
import glob
for path in sorted(glob.glob("dataset/no_pattern/*.png")):
    scene = prepare(cv2.imread(path), filter_name, L)
    no_scores.append(find_template(scene, templates)["score"])
print("امتیاز تصاویر بدون الگو: کمینه %.4f، بیشینه %.4f" % (min(no_scores), max(no_scores)))

############################ Update ##############

# امتیاز هر تصویر را کنار اندازه و زاویه‌ی واقعی‌اش ببینیم
print("--- بدترین امتیازها در تصاویر دارای الگو ---")
order = np.argsort(scores)[::-1]          # از بزرگ به کوچک
for i in order[:5]:
    print(rows[i][0], "| امتیاز: %.3f" % scores[i],
          "| اندازه‌ی واقعی: %.2f" % float(rows[i][4]),
          "| زاویه‌ی واقعی: %.0f" % float(rows[i][3]),
          "| خطای محل: %.1f" % pos_errors[i])

# برای هر آستانه، چند درصد درست پذیرفته و چند درصد غلط پذیرفته می‌شود
print("--- جدول آستانه ---")
print("آستانه | الگودار پذیرفته | بدون‌الگو پذیرفته")
for threshold in np.arange(0.3, 1.01, 0.05):
    accept_true = np.mean(np.array(scores) < threshold) * 100
    accept_false = np.mean(np.array(no_scores) < threshold) * 100
    print("%.2f   |  %5.1f%%  |  %5.1f%%" % (threshold, accept_true, accept_false))

# %%

# فاصله‌ی زاویه و اندازه‌ی واقعی تا نزدیک‌ترین قالب
angle_dist = []
scale_dist = []
for row in rows:
    a = float(row[3]) % 10                  # گام زاویه ۱۰ درجه
    angle_dist.append(min(a, 10 - a))       # بین ۰ و ۵
    s = (float(row[4]) - 0.5) % 0.1         # گام اندازه ۰.۱ از ۰.۵ شروع می‌شود
    scale_dist.append(min(s, 0.1 - s))      # بین ۰ و ۰.۰۵

print("همبستگی امتیاز و فاصله‌ی زاویه: %.2f" % np.corrcoef(scores, angle_dist)[0, 1])
print("همبستگی امتیاز و فاصله‌ی اندازه: %.2f" % np.corrcoef(scores, scale_dist)[0, 1])