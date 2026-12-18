import cv2
import csv
import time
import glob
import numpy as np
from tools import filters, make_templates, prepare
from methods import find_template

filter_name = "none"
L = 256
n_images = 20     # تعداد تصاویر آزمایش

pattern_gray = cv2.imread("pattern/pattern.png", 0)
templates = make_templates(pattern_gray, 10, 0.5, 1.5, 0.1, L=L, filter_func=filters[filter_name])

rows = list(csv.reader(open("dataset/mixed/truth.csv")))[1:n_images + 1]

true_vals = []     # هر ردیف: cx, cy, angle, scale واقعی
found_vals = []    # هر ردیف: cx, cy, angle, scale یافته‌شده
scores = []
times = []

for row in rows:
    scene_color = cv2.imread("dataset/mixed/" + row[0])
    scene = prepare(scene_color, filter_name, L)

    t0 = time.time()
    result = find_template(scene, templates)
    times.append(time.time() - t0)

    true_vals.append([float(v) for v in row[1:5]])
    found_vals.append([result["cx"], result["cy"], result["angle"], result["scale"]])
    scores.append(result["score"])

# امتیاز تصاویر بدون الگو
no_scores = []
for path in sorted(glob.glob("dataset/no_pattern/*.png")):
    scene = prepare(cv2.imread(path), filter_name, L)
    no_scores.append(find_template(scene, templates)["score"])

# ذخیره‌ی نتایج؛ نام فایل شامل تنظیمات آزمایش است
out_name = "results_template_%s_L%d.npz" % (filter_name, L)
np.savez(out_name,
         true_vals=np.array(true_vals),
         found_vals=np.array(found_vals),
         scores=np.array(scores),
         times=np.array(times),
         no_scores=np.array(no_scores))
print("نتایج ذخیره شد:", out_name)