import cv2
import numpy as np
import time
from tools import quantize, filters, make_templates
from methods import prepare_hu_pattern, find_hu

PATTERN_PATH = "pattern/Pattern.png"
RATIO = 0.75

# تطبیق قالب در حالت زنده سبک‌تر است (وگرنه چند ثانیه برای هر فریم طول می‌کشد)
DS = 0.5                         # کوچک‌کردن تصویر و قالب‌ها
TM_ANGLE_STEP = 30               # گام زاویه
TM_SCALES = (0.5, 1.5, 0.25)     # کمینه، بیشینه، گام اندازه

METHODS = ["Template", "ORB", "SIFT", "AKAZE", "Hu"]
min_score = {"Template": 85, "ORB": 10, "SIFT": 12, "AKAZE": 10, "Hu": 60}
FILTER_NAMES = list(filters.keys())
L_LIST = [256, 16, 8, 4, 2]

pattern_raw = cv2.imread(PATTERN_PATH, 0)
ph, pw = pattern_raw.shape[:2]
corners = np.float32([[0, 0], [pw, 0], [pw, ph], [0, ph]]).reshape(-1, 1, 2)


def prepare_gray(gray, fname, L):
    return quantize(filters[fname](gray), L)


def make_detector(name):
    if name == "SIFT":
        return cv2.SIFT_create(), cv2.NORM_L2
    if name == "ORB":
        return cv2.ORB_create(nfeatures=1000), cv2.NORM_HAMMING   # پارامتر را با methods.py یکی کنید
    return cv2.AKAZE_create(), cv2.NORM_HAMMING


cache = {}

def get_state(method, fname, L, hu_invert):
    key = (method, fname, L, hu_invert if method == "Hu" else False)
    if key in cache:
        return cache[key]
    pat = prepare_gray(pattern_raw, fname, L)      # الگو همان مسیر تصویر را طی می‌کند
    st = {"ok": True, "msg": ""}
    try:
        if method in ("ORB", "SIFT", "AKAZE"):
            det, norm = make_detector(method)
            kp, des = det.detectAndCompute(pat, None)
            st.update(det=det, bf=cv2.BFMatcher(norm), kp=kp, des=des)
            if des is None or len(kp) < 4:
                st["ok"], st["msg"] = False, "نقطه‌ی شاخص کم در الگو (%d)" % len(kp)
        elif method == "Template":
            small = cv2.resize(pat, None, fx=DS, fy=DS, interpolation=cv2.INTER_AREA)
            st["templates"] = make_templates(small, TM_ANGLE_STEP, *TM_SCALES, L=L)
        elif method == "Hu":
            st["hu"] = prepare_hu_pattern(pat, hu_invert)
    except Exception as e:
        st["ok"], st["msg"] = False, str(e)[:50]
    cache[key] = st
    return st


def result_from_M(M, score):
    return {"M": M, "score": score,
            "scale": float(np.hypot(M[0, 0], M[0, 1])),
            "angle": float(np.degrees(np.arctan2(M[0, 1], M[0, 0]))) % 360}


def run_features(g, st):
    kp_s, des_s = st["det"].detectAndCompute(g, None)
    if des_s is None or len(kp_s) < 2:
        return None
    pairs = st["bf"].knnMatch(st["des"], des_s, k=2)
    good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < RATIO * p[1].distance]
    if len(good) < 4:
        return None
    src = np.float32([st["kp"][m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([kp_s[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    M, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=3.0)
    if M is None:
        return None
    return result_from_M(M, int(inl.sum()))


def run_template(g, st):
    small = cv2.resize(g, None, fx=DS, fy=DS, interpolation=cv2.INTER_AREA)
    best = None
    for t in st["templates"]:
        th, tw = t["img"].shape[:2]
        if th > small.shape[0] or tw > small.shape[1]:
            continue
        res = cv2.matchTemplate(small, t["img"], cv2.TM_SQDIFF_NORMED, mask=t["mask"])
        res = np.nan_to_num(res, nan=1.0, posinf=1.0, neginf=1.0)
        mn, _, loc, _ = cv2.minMaxLoc(res)
        if best is None or mn < best[0]:
            best = (mn, loc, t)
    if best is None:
        return None
    mn, loc, t = best
    size = t["img"].shape[0]
    cx = (loc[0] + size / 2) / DS
    cy = (loc[1] + size / 2) / DS
    M = cv2.getRotationMatrix2D((pw / 2, ph / 2), t["angle"], t["scale"])
    M[0, 2] += cx - pw / 2
    M[1, 2] += cy - ph / 2
    return result_from_M(M, int(round((1 - mn) * 100)))


def run_hu(g, st):
    r = find_hu(g, st["hu"])
    if r is None:
        return None
    return {"M": r["M"], "score": r["score"], "scale": r["scale"], "angle": r["angle"] % 360}


cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

mi, fi, li = 0, 0, 0           # شاخص روش، فیلتر، سطح
hu_invert = False
show_proc = False
stats = {}
writer = None

while True:
    ok, frame = cap.read()
    if not ok:
        break
    raw = frame.copy()
    method, fname, L = METHODS[mi], FILTER_NAMES[fi], L_LIST[li]
    st = get_state(method, fname, L, hu_invert)

    t0 = time.time()
    g = prepare_gray(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), fname, L)
    r = None
    if st["ok"]:
        if method == "Template":
            r = run_template(g, st)
        elif method == "Hu":
            r = run_hu(g, st)
        else:
            r = run_features(g, st)
    ms = (time.time() - t0) * 1000

    found = bool(r) and r["score"] >= min_score[method] and 0.2 < r["scale"] < 5
    score = r["score"] if r else 0

    s = stats.setdefault((method, fname, L), {"n": 0, "found": 0, "ms": 0.0})
    s["n"] += 1
    s["found"] += int(found)
    s["ms"] += ms

    out = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR) if show_proc else frame
    color = (0, 255, 0) if found else (0, 0, 255)
    if found:
        cx, cy = r["M"] @ np.array([pw / 2, ph / 2, 1.0])
        box = cv2.transform(corners, r["M"]).astype(np.int32)
        cv2.polylines(out, [box], True, (0, 0, 255), 3)
        cv2.circle(out, (int(cx), int(cy)), 6, (0, 255, 0), -1)
        cv2.putText(out, "angle %.1f  scale %.2f" % (r["angle"], r["scale"]), (10, 110),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

    cv2.putText(out, "%s | filter=%s | L=%d | %s" % (method, fname, L,
                "FOUND" if found else ("NOT FOUND" if st["ok"] else "PATTERN UNSUITABLE")),
                (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
    cv2.putText(out, "score %d (min %d) | %.0f ms%s" % (score, min_score[method], ms,
                " | REC" if writer else ""), (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
    cv2.putText(out, "found %.0f%% of %d frames | mean %.0f ms" %
                (100.0 * s["found"] / s["n"], s["n"], s["ms"] / s["n"]), (10, 75),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
    if not st["ok"]:
        cv2.putText(out, st["msg"], (10, 135), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

    if writer is not None:
        writer.write(raw)
    cv2.imshow("live all", out)

    key = cv2.waitKey(1) & 0xFF
    if key == ord("q"):
        break
    elif ord("1") <= key <= ord("5"):
        mi = key - ord("1")
    elif key == ord("m"):
        mi = (mi + 1) % len(METHODS)
    elif key == ord("f"):
        fi = (fi + 1) % len(FILTER_NAMES)
    elif key == ord("l"):
        li = (li + 1) % len(L_LIST)
    elif key in (ord("+"), ord("=")):
        min_score[method] += 1
    elif key == ord("-"):
        min_score[method] = max(1, min_score[method] - 1)
    elif key == ord("i"):
        hu_invert = not hu_invert
    elif key == ord("v"):
        show_proc = not show_proc
    elif key == ord("c"):
        stats.clear()
    elif key == ord("s"):
        cv2.imwrite("live_%s_%s_L%d_%d.png" % (method, fname, L, int(time.time())), out)
    elif key == ord("r"):
        if writer is None:
            h, w = raw.shape[:2]
            writer = cv2.VideoWriter("live_raw.mp4", cv2.VideoWriter_fourcc(*"mp4v"), 20, (w, h))
        else:
            writer.release()
            writer = None

if writer is not None:
    writer.release()
cap.release()
cv2.destroyAllWindows()