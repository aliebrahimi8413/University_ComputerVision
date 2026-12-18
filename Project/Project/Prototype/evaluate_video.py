import sys
import time
import cv2
import numpy as np
from tools import prepare, filters, make_templates
from methods import find_orb, find_features, find_template, prepare_hu_pattern, find_hu

VIDEO = "live_raw.mp4"
N_FRAMES = 60                  # تعداد فریم‌های آزمون (فاصله‌ی مساوی در ویدیو)
TM_ANGLE_STEP = 5
FILTER, L = "none", 256
POS_TOL, ANGLE_TOL, SCALE_TOL = 10.0, 10.0, 0.15     # همان معیار ثابت‌شده

methods = sys.argv[1:] if len(sys.argv) > 1 else ["orb", "sift", "akaze", "hu"]

info = np.load("sheet_info.npz")
f = float(info["f"])
pattern_center = info["pattern_center"]
marker_sheet = info["marker_corners"]

pattern_color = cv2.imread("pattern/pattern.png")
pattern_gray = cv2.imread("pattern/pattern.png", 0)
pattern = prepare(pattern_color, FILTER, L)

dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
detector = cv2.aruco.ArucoDetector(dictionary, cv2.aruco.DetectorParameters())


def truth_from_frame(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    corners, ids, _ = detector.detectMarkers(gray)
    if ids is None or 0 not in ids.flatten():
        return None
    i = list(ids.flatten()).index(0)
    dst = corners[i].reshape(4, 2).astype(np.float32)
    T, _ = cv2.estimateAffinePartial2D(marker_sheet, dst, method=cv2.LMEDS)
    if T is None:
        return None
    cx, cy = T @ np.array([pattern_center[0], pattern_center[1], 1.0])
    scale = float(np.hypot(T[0, 0], T[1, 0])) * f            # از الگوی اصلی تا فریم
    angle = float((-np.degrees(np.arctan2(T[1, 0], T[0, 0]))) % 360)
    return [float(cx), float(cy), angle, scale]


# ---------- مرحله‌ی ۱: حقیقت مبنای همه‌ی فریم‌ها ----------
cap = cv2.VideoCapture(VIDEO)
truth = {}
idx = 0
while True:
    ok, frame = cap.read()
    if not ok:
        break
    t = truth_from_frame(frame)
    if t is not None:
        truth[idx] = t
    idx += 1
cap.release()
print("کل فریم‌ها:", idx, "| فریم دارای نشانگر:", len(truth))

valid = [i for i, t in truth.items() if 0.5 <= t[3] <= 1.5]
scales = [truth[i][3] for i in truth]
print("اندازه‌ی واقعی در ویدیو: %.2f تا %.2f | داخل بازه‌ی قالب‌ها (۰.۵ تا ۱.۵): %d فریم" % (
    min(scales), max(scales), len(valid)))
if len(valid) == 0:
    raise SystemExit("هیچ فریم قابل‌استفاده نیست؛ فاصله‌ی دوربین را تنظیم کنید")

pick = np.linspace(0, len(valid) - 1, min(N_FRAMES, len(valid))).astype(int)
chosen = sorted(set(valid[k] for k in pick))
print("فریم‌های آزمون:", len(chosen))

# ---------- مرحله‌ی ۲: خواندن فریم‌های انتخاب‌شده ----------
frames = {}
cap = cv2.VideoCapture(VIDEO)
idx = 0
while True:
    ok, frame = cap.read()
    if not ok:
        break
    if idx in chosen:
        frames[idx] = frame
    idx += 1
cap.release()

# ---------- مرحله‌ی ۳: اجرای روش‌ها ----------
for method in methods:
    if method == "template":
        state = make_templates(pattern_gray, TM_ANGLE_STEP, 0.5, 1.5, 0.1, L=L, filter_func=filters[FILTER])
    elif method == "hu":
        state = prepare_hu_pattern(pattern, False)
    else:
        state = pattern

    true_vals, found_vals, scores, times = [], [], [], []
    for i in chosen:
        t0 = time.time()
        scene = prepare(frames[i], FILTER, L)
        try:
            if method == "template":
                r = find_template(scene, state)
            elif method == "hu":
                r = find_hu(scene, state)
            elif method == "orb":
                r = find_orb(scene, state)
            else:
                r = find_features(scene, state, method)
        except Exception as e:
            print("  خطا:", method, e)
            r = None
        times.append(time.time() - t0)
        true_vals.append(truth[i])
        if r is None:
            found_vals.append([np.nan] * 4)
            scores.append(np.nan)
        else:
            found_vals.append([r["cx"], r["cy"], r["angle"], r["scale"]])
            scores.append(r["score"])

    tv, fv = np.array(true_vals), np.array(found_vals)
    failed = np.isnan(fv[:, 0])
    ok_ = ~failed
    pos = np.hypot(fv[ok_, 0] - tv[ok_, 0], fv[ok_, 1] - tv[ok_, 1])
    ang = np.abs((fv[ok_, 2] - tv[ok_, 2] + 180) % 360 - 180)
    scl = np.abs(fv[ok_, 3] - tv[ok_, 3])
    succ = ((pos < POS_TOL) & (ang < ANGLE_TOL) & (scl < SCALE_TOL)).sum() / len(tv) * 100

    def stat(v, fn):
        return fn(v) if len(v) else float("nan")

    print("%-8s | فریم %d | شکست %d | موفقیت %.1f%% | محل %.2f/%.2f px | زاویه %.2f/%.2f° | اندازه %.3f | %.1f ms" % (
        method, len(tv), failed.sum(), succ,
        stat(pos, np.median), stat(pos, lambda v: np.percentile(v, 95)),
        stat(ang, np.median), stat(ang, lambda v: np.percentile(v, 95)),
        stat(scl, np.median), np.median(times) * 1000))

    np.savez("video_%s.npz" % method, true_vals=tv, found_vals=fv,
             scores=np.array(scores), times=np.array(times))