import cv2
import numpy as np

def find_template(scene, templates):
    # scene: تصویر خاکستری آماده‌شده
    # templates: خروجی make_templates
    best = None
    for t in templates:
        res = cv2.matchTemplate(scene, t["img"], cv2.TM_SQDIFF_NORMED, mask=t["mask"])
        # با ماسک و نواحی یکدست (مخصوصاً L کوچک) ممکن است nan یا inf تولید شود
        res = np.nan_to_num(res, nan=1.0, posinf=1.0, neginf=1.0)
        min_val, _, min_loc, _ = cv2.minMaxLoc(res)    # مقدار کمتر یعنی شباهت بیشتر

        if best is None or min_val < best["score"]:
            size = t["img"].shape[0]
            best = {"cx": min_loc[0] + size / 2,       # مرکز الگو
                    "cy": min_loc[1] + size / 2,
                    "angle": t["angle"],
                    "scale": t["scale"],
                    "score": min_val}
    return best

def find_orb(scene, pattern):
    # scene و pattern: تصاویر خاکستری آماده‌شده (با همان فیلتر و L)
    orb = cv2.ORB_create(nfeatures=1000)

    # پیدا کردن نقاط شاخص و توصیف‌گرها
    kp_p, des_p = orb.detectAndCompute(pattern, None)
    kp_s, des_s = orb.detectAndCompute(scene, None)
    if des_p is None or des_s is None:
        return None
    if len(kp_p) < 4 or len(kp_s) < 4:
        return None

    # وصل کردن نقاط مشابه (فاصله‌ی همینگ برای توصیف‌گر دودویی)
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
    pairs = matcher.knnMatch(des_p, des_s, k=2)    # دو نزدیک‌ترین جواب برای هر نقطه

    # آزمون نسبت: فقط جفت‌هایی که جواب اول به‌وضوح از جواب دوم بهتر است
    good = []
    for pair in pairs:
        if len(pair) < 2:
            continue
        m, n = pair
        if m.distance < 0.75 * n.distance:
            good.append(m)
    if len(good) < 4:
        return None

    src = np.float32([kp_p[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([kp_s[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)

    # RANSAC: تبدیل چرخش + اندازه + جابه‌جایی را از جفت‌های درست پیدا می‌کند
    M, inlier_mask = cv2.estimateAffinePartial2D(
        src, dst, method=cv2.RANSAC, ransacReprojThreshold=3.0)
    if M is None:
        return None

    n_inliers = int(inlier_mask.sum())

    # استخراج اندازه و زاویه از ماتریس
    scale = np.sqrt(M[0, 0] ** 2 + M[1, 0] ** 2)
    # علامت منفی: قرارداد زاویه را با getRotationMatrix2D (پادساعت‌گرد مثبت) هماهنگ می‌کند
    angle = (-np.degrees(np.arctan2(M[1, 0], M[0, 0]))) % 360

    # مرکز الگو بعد از تبدیل
    ph, pw = pattern.shape[:2]
    cx = M[0, 0] * pw / 2 + M[0, 1] * ph / 2 + M[0, 2]
    cy = M[1, 0] * pw / 2 + M[1, 1] * ph / 2 + M[1, 2]

    return {"cx": cx, "cy": cy, "angle": angle, "scale": scale,
            "score": n_inliers, "M": M}

def find_features(scene, pattern, method):
    # method: "sift" یا "akaze"
    if method == "sift":
        detector = cv2.SIFT_create()
        norm = cv2.NORM_L2
    elif method == "akaze":
        detector = cv2.AKAZE_create()
        norm = cv2.NORM_HAMMING
    else:
        raise ValueError("روش ناشناخته: " + method)

    kp_p, des_p = detector.detectAndCompute(pattern, None)
    kp_s, des_s = detector.detectAndCompute(scene, None)
    if des_p is None or des_s is None:
        return None
    if len(kp_p) < 4 or len(kp_s) < 4:
        return None

    matcher = cv2.BFMatcher(norm)
    pairs = matcher.knnMatch(des_p, des_s, k=2)

    good = []
    for pair in pairs:
        if len(pair) < 2:
            continue
        m, n = pair
        if m.distance < 0.75 * n.distance:
            good.append(m)
    if len(good) < 4:
        return None

    src = np.float32([kp_p[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([kp_s[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)

    M, inlier_mask = cv2.estimateAffinePartial2D(
        src, dst, method=cv2.RANSAC, ransacReprojThreshold=3.0)
    if M is None:
        return None

    scale = np.sqrt(M[0, 0] ** 2 + M[1, 0] ** 2)
    angle = (-np.degrees(np.arctan2(M[1, 0], M[0, 0]))) % 360

    ph, pw = pattern.shape[:2]
    cx = M[0, 0] * pw / 2 + M[0, 1] * ph / 2 + M[0, 2]
    cy = M[1, 0] * pw / 2 + M[1, 1] * ph / 2 + M[1, 2]

    return {"cx": cx, "cy": cy, "angle": angle, "scale": scale,
            "score": int(inlier_mask.sum()), "M": M}

def prepare_hu_pattern(pattern, invert=False):
    # pattern: الگوی خاکستری آماده‌شده (فیلتر و کمی‌سازی شده)
    # ۱) دودویی کردن با Otsu (همان کمی‌سازی دو سطحی)
    _, binary = cv2.threshold(pattern, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if invert:
        binary = 255 - binary

    # ۲) بزرگ‌ترین کانتور بیرونی = شکل الگو
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if len(contours) == 0:
        raise ValueError("هیچ کانتوری در الگو پیدا نشد")
    contour = max(contours, key=cv2.contourArea)

    # ۳) ماسک پر‌شده، مرکز جرم و مساحت
    mask = np.zeros(pattern.shape[:2], np.uint8)
    cv2.drawContours(mask, [contour], -1, 255, -1)
    m = cv2.moments(contour)
    return {"contour": contour, "mask": mask, "binary": binary,
            "area": m["m00"], "cx": m["m10"] / m["m00"], "cy": m["m01"] / m["m00"],
            "w": pattern.shape[1], "h": pattern.shape[0]}


def find_hu(scene, pat, angle_step=5):
    # scene: صحنه‌ی خاکستری آماده‌شده | pat: خروجی prepare_hu_pattern
    h, w = scene.shape[:2]

    # ۱) دودویی کردن صحنه؛ هر دو قطبیت را امتحان می‌کنیم
    _, binary = cv2.threshold(scene, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # ۲) انتخاب کانتوری که شکلش به الگو شبیه‌تر است (مقدار کمتر = شبیه‌تر)
    best = None
    for b in [binary, 255 - binary]:
        contours, _ = cv2.findContours(b, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        for c in contours:
            area = cv2.contourArea(c)
            if area < 0.2 * pat["area"] or area > 2.5 * pat["area"]:
                continue    # اندازه‌ی غیرمحتمل (بازه‌ی اندازه ۰.۵ تا ۱.۵ یعنی مساحت ۰.۲۵ تا ۲.۲۵ برابر)
            dist = cv2.matchShapes(pat["contour"], c, cv2.CONTOURS_MATCH_I1, 0)
            if best is None or dist < best["dist"]:
                best = {"dist": dist, "contour": c, "area": area}
    if best is None:
        return None

    # ۳) اندازه از نسبت مساحت‌ها، محل از مرکز جرم
    scale = np.sqrt(best["area"] / pat["area"])
    m = cv2.moments(best["contour"])
    sx = m["m10"] / m["m00"]
    sy = m["m01"] / m["m00"]

    scene_mask = np.zeros((h, w), np.uint8)
    cv2.drawContours(scene_mask, [best["contour"]], -1, 255, -1)
    scene_bool = scene_mask > 0

    # ۴) زاویه: ماسک الگو را با گام ثابت می‌چرخانیم و هم‌پوشانی را می‌سنجیم
    best_iou = -1.0
    best_angle = 0.0
    best_M = None
    for angle in np.arange(0, 360, angle_step):
        M = cv2.getRotationMatrix2D((pat["cx"], pat["cy"]), float(angle), float(scale))
        M[0, 2] += sx - pat["cx"]       # مرکز جرم الگو را روی مرکز جرم صحنه بنشانیم
        M[1, 2] += sy - pat["cy"]
        warped = cv2.warpAffine(pat["mask"], M, (w, h), flags=cv2.INTER_NEAREST) > 0
        union = np.logical_or(warped, scene_bool).sum()
        if union == 0:
            continue
        iou = np.logical_and(warped, scene_bool).sum() / union
        if iou > best_iou:
            best_iou = iou
            best_angle = float(angle)
            best_M = M.copy()
    if best_M is None:
        return None

    # مرکز الگو (نه مرکز جرم) بعد از تبدیل؛ با cx و cy در truth.csv هماهنگ است
    cx = best_M[0, 0] * pat["w"] / 2 + best_M[0, 1] * pat["h"] / 2 + best_M[0, 2]
    cy = best_M[1, 0] * pat["w"] / 2 + best_M[1, 1] * pat["h"] / 2 + best_M[1, 2]

    # امتیاز = IoU به درصد (بزرگ‌تر یعنی بهتر؛ مثل جفت‌های درست در روش‌های ویژگی)
    return {"cx": cx, "cy": cy, "angle": best_angle, "scale": scale,
            "score": int(round(best_iou * 100)), "M": best_M,
            "contour": best["contour"], "dist": best["dist"]}