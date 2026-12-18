import cv2
import csv
import time
import numpy as np
from tools import prepare, filters, make_templates
from methods import find_template

pattern_gray = cv2.imread("pattern/pattern.png", 0)
rows = list(csv.reader(open("dataset/mixed_noisy/truth.csv")))[1:4]
scenes = [prepare(cv2.imread("dataset/mixed_noisy/" + r[0]), "none", 256) for r in rows]

for step in [20, 10, 5, 2.5]:
    templates = make_templates(pattern_gray, step, 0.5, 1.5, 0.1, L=256, filter_func=filters["none"])
    times = []
    for scene in scenes:
        t0 = time.time()
        find_template(scene, templates)
        times.append(time.time() - t0)
    print("گام %4.1f | قالب‌ها %5d | زمان میانه %.2f s" % (step, len(templates), np.median(times)))