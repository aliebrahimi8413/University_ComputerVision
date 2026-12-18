import cv2
import csv
import time
import glob
import numpy as np
from tools import prepare
from methods import prepare_hu_pattern, find_hu

filter_name = "none"
L = 256
n_images = 20
invert_pattern = False     # همان مقداری که در test_hu.py گذاشتید

pattern = prepare(cv2.imread("pattern/pattern.png"), filter_name, L)
pat = prepare_hu_pattern(pattern, invert_pattern)
rows = list(csv.reader(open("dataset/mixed/truth.csv")))[1:n_images + 1]

true_vals = []
found_vals = []
scores = []
times = []

for row in rows:
    scene = prepare(cv2.imread("dataset/mixed/" + row[0]), filter_name, L)

    t0 = time.time()
    result = find_hu(scene, pat)
    times.append(time.time() - t0)

    true_vals.append([float(v) for v in row[1:5]])
    if result is None:
        found_vals.append([np.nan, np.nan, np.nan, np.nan])
        scores.append(0)
    else:
        found_vals.append([result["cx"], result["cy"], result["angle"], result["scale"]])
        scores.append(result["score"])

no_scores = []
for path in sorted(glob.glob("dataset/no_pattern/*.png")):
    scene = prepare(cv2.imread(path), filter_name, L)
    result = find_hu(scene, pat)
    no_scores.append(0 if result is None else result["score"])

out_name = "results_hu_%s_L%d.npz" % (filter_name, L)
np.savez(out_name,
         true_vals=np.array(true_vals),
         found_vals=np.array(found_vals),
         scores=np.array(scores),
         times=np.array(times),
         no_scores=np.array(no_scores))
print("نتایج ذخیره شد:", out_name)