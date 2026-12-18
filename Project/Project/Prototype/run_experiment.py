import cv2
import csv
import glob
import os
import time
import numpy as np
from tools import prepare, filters, make_templates
from methods import find_template, find_orb, find_features, prepare_hu_pattern, find_hu
import sys 

# ---------- تنظیمات مشترک ----------
n_images = 40            # تعداد تصاویر الگودار
invert_pattern = False   # همان مقداری که در test_hu.py استفاده کردید
scale_min = 0.5
scale_max = 1.5
scale_step = 0.1

# ---------- فهرست کارها ----------
# tag: در نام فایل می‌آید (بدون خط زیر _)
# نتیجه‌ی کارهای قبلی (برچسب clean، noisy و noisy2) در فایل‌ها موجود است
# اگر لازم شد، همان کارها را دوباره اینجا بنویسید؛ اجرای مجدد فایل‌های موجود را رد می‌کند
jobs = [
    {"tag": "noisyA20", "mixed": "mixed_noisy", "nop": "no_pattern_noisy", "methods": ["template"],
     "filters": ["none"], "L_list": [256], "angle_step": 20, "nop_step": 2},
    {"tag": "noisyA2p5", "mixed": "mixed_noisy", "nop": "no_pattern_noisy", "methods": ["template"],
     "filters": ["none"], "L_list": [256], "angle_step": 2.5, "nop_step": 6},
    {"tag": "noisyA5", "mixed": "mixed_noisy", "nop": "no_pattern_noisy", "methods": ["template"],
     "filters": ["none"], "L_list": [256, 8, 2], "angle_step": 5, "nop_step": 6},
]

pattern_color = cv2.imread("pattern/pattern.png")
pattern_gray = cv2.imread("pattern/pattern.png", 0)


def build_state(method, filter_name, L, a_step):
    # آماده‌سازی الگو برای هر روش (فقط یک بار برای هر ترکیب)
    pattern = prepare(pattern_color, filter_name, L)
    if method == "template":
        return make_templates(pattern_gray, a_step, scale_min, scale_max, scale_step,
                              L=L, filter_func=filters[filter_name])
    if method == "hu":
        return prepare_hu_pattern(pattern, invert_pattern)
    return pattern      # ORB و SIFT و AKAZE خود تصویر الگو را می‌خواهند


def detect(method, scene, state):
    if method == "template":
        return find_template(scene, state)
    if method == "hu":
        return find_hu(scene, state)
    if method == "orb":
        return find_orb(scene, state)
    return find_features(scene, state, method)     # sift یا akaze


def run_one(scene_color, method, filter_name, L, state):
    # زمان شامل خاکستری‌سازی، فیلتر و کمی‌سازی هم هست
    t0 = time.time()
    scene = prepare(scene_color, filter_name, L)
    try:
        result = detect(method, scene, state)
    except Exception as e:
        print("  خطا در تشخیص:", method, filter_name, "|", e)
        result = None
    return result, time.time() - t0


# ---------- بررسی وجود همه‌ی فایل‌ها پیش از شروع کار ----------
missing = []
for job in jobs:
    if not os.path.exists("dataset/" + job["mixed"] + "/truth.csv"):
        missing.append("dataset/" + job["mixed"] + "/truth.csv")
    if len(glob.glob("dataset/" + job["nop"] + "/*.png")) == 0:
        missing.append("dataset/" + job["nop"] + "/*.png")
if missing:
    print("این فایل‌ها پیدا نشدند:")
    for m in missing:
        print("  ", m)
    raise SystemExit

# ---------- اجرای کارها ----------
only_tag = sys.argv[1] if len(sys.argv) > 1 else None
only_L = int(sys.argv[2]) if len(sys.argv) > 2 else None

for job in jobs:
    if only_tag is not None and job["tag"] != only_tag:
        continue
    tag = job["tag"]
    rows = list(csv.reader(open("dataset/" + job["mixed"] + "/truth.csv")))[1:n_images + 1]
    scenes = [cv2.imread("dataset/" + job["mixed"] + "/" + row[0]) for row in rows]
    true_vals = [[float(v) for v in row[1:5]] for row in rows]
    nop_paths = sorted(glob.glob("dataset/" + job["nop"] + "/*.png"))[::job["nop_step"]]
    nop_scenes = [cv2.imread(p) for p in nop_paths]
    print("کار:", tag, "| الگودار:", len(scenes), "| بدون الگو:", len(nop_scenes))

    for method in job["methods"]:
        # امتیاز شکست: در تطبیق قالب کمتر بهتر است، پس شکست باید عدد بسیار بزرگ باشد
        bad_score = 1e9 if method == "template" else 0

        for L in job["L_list"]:
            if only_L is not None and L != only_L:
                continue
            for filter_name in job["filters"]:
                out_name = "results_%s_%s_L%d_%s.npz" % (method, filter_name, L, tag)
                if os.path.exists(out_name):
                    print("از قبل وجود دارد، رد شد:", out_name)
                    continue

                try:
                    state = build_state(method, filter_name, L, job["angle_step"])
                except Exception as e:
                    print("خطا در ساخت الگو:", method, filter_name, "|", e)
                    continue

                found_vals = []
                scores = []
                times = []
                for scene_color in scenes:
                    result, elapsed = run_one(scene_color, method, filter_name, L, state)
                    times.append(elapsed)
                    if result is None:
                        found_vals.append([np.nan, np.nan, np.nan, np.nan])
                        scores.append(bad_score)
                    else:
                        found_vals.append([result["cx"], result["cy"], result["angle"], result["scale"]])
                        scores.append(result["score"])

                no_scores = []
                for scene_color in nop_scenes:
                    result, elapsed = run_one(scene_color, method, filter_name, L, state)
                    no_scores.append(bad_score if result is None else result["score"])

                np.savez(out_name,
                         true_vals=np.array(true_vals),
                         found_vals=np.array(found_vals),
                         scores=np.array(scores),
                         times=np.array(times),
                         no_scores=np.array(no_scores))
                print("ذخیره شد:", out_name, "| زمان میانه: %.1f ms" % (np.median(times) * 1000))