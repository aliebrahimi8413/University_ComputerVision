
import cv2
import numpy as np
import csv


# ==========================================
# 1. Quantization
# ==========================================

def quantize(img, L):
    if L >= 256:
        return img.copy()

    bin_index = (img.astype(np.int32) * L) // 256
    q = (bin_index * 255) // (L - 1)

    return q.astype(np.uint8)


# ==========================================
# 2. Template Generation
# ==========================================

def make_templates(pattern_gray, angle_step, scale_min,
                   scale_max, scale_step, L=256,
                   filter_func=None):

    ph, pw = pattern_gray.shape[:2]
    diag = np.sqrt(pw ** 2 + ph ** 2)

    angle_list = np.arange(0, 360, angle_step)
    scale_list = np.arange(
        scale_min, scale_max + 1e-9, scale_step
    )

    templates = []

    for scale in scale_list:
        for angle in angle_list:

            size = int(np.ceil(diag * scale)) + 2

            M = cv2.getRotationMatrix2D(
                (pw / 2, ph / 2),
                float(angle),
                float(scale)
            )

            M[0, 2] += size / 2 - pw / 2
            M[1, 2] += size / 2 - ph / 2

            img = cv2.warpAffine(
                pattern_gray, M, (size, size)
            )

            mask = cv2.warpAffine(
                np.full((ph, pw), 255, np.uint8),
                M,
                (size, size)
            )

            mask = (mask > 127).astype(np.uint8) * 255

            if filter_func is not None:
                img = filter_func(img)

            img = quantize(img, L)

            templates.append({
                "img": img,
                "mask": mask,
                "angle": float(angle),
                "scale": round(float(scale), 3)
            })

    return templates


# ==========================================
# 3. Noise Functions
# ==========================================

def add_gaussian_noise(img, sigma):
    noise = np.random.normal(0, sigma, img.shape)
    out = img.astype(np.float32) + noise
    return np.clip(out, 0, 255).astype(np.uint8)


def add_salt_pepper_noise(img, amount):
    out = img.copy()
    rand = np.random.rand(*img.shape)

    out[rand < amount / 2] = 0
    out[rand > 1 - amount / 2] = 255

    return out


# ==========================================
# 4. Filters
# ==========================================

def filter_none(gray):
    return gray.copy()


def filter_gaussian(gray):
    return cv2.GaussianBlur(gray, (3, 3), 0)


def filter_median(gray):
    return cv2.medianBlur(gray, 3)


def filter_bilateral(gray):
    return cv2.bilateralFilter(gray, 9, 75, 75)


def filter_equalize(gray):
    return cv2.equalizeHist(gray)


filters = {
    "none": filter_none,
    "gauss": filter_gaussian,
    "median": filter_median,
    "bilateral": filter_bilateral,
    "equalize": filter_equalize,
}


# ==========================================
# 5. Image Preparation
# ==========================================

def prepare(img_color, filter_name, L):
    gray = cv2.cvtColor(img_color, cv2.COLOR_BGR2GRAY)
    gray = filters[filter_name](gray)
    q = quantize(gray, L)

    return q


# ==========================================
# 6. Tests
# ==========================================

if __name__ == "__main__":

    # --------------------------------------
    # Test 1: Template Generation
    # --------------------------------------

    pattern_gray = cv2.imread("pattern/pattern.png", 0)

    templates = make_templates(
        pattern_gray,
        10,
        0.5,
        1.5,
        0.1
    )

    print("تعداد قالب‌ها:", len(templates))

    print(
        "زاویه‌ها:",
        sorted(set(t["angle"] for t in templates))[:5],
        "..."
    )

    print(
        "اندازه‌ها:",
        sorted(set(t["scale"] for t in templates))
    )

    # --------------------------------------
    # Test 2: Template Visualization
    # --------------------------------------

    pieces = []

    for t in templates[:6]:

        canvas = np.zeros((200, 200), np.uint8)

        h, w = t["img"].shape
        canvas[:h, :w] = t["img"]

        pieces.append(canvas)

    cv2.imwrite(
        "templates_check.png",
        np.hstack(pieces)
    )

    # --------------------------------------
    # Test 3: Quantization
    # --------------------------------------

    gradient = np.tile(
        np.arange(256, dtype=np.uint8),
        (50, 1)
    )

    for L in [2, 3, 4, 8, 16, 64, 256]:

        q = quantize(gradient, L)

        count = len(np.unique(q))

        print(
            "L =", L,
            "تعداد سطوح =", count,
            "کمینه =", q.min(),
            "بیشینه =", q.max()
        )

    # --------------------------------------
    # Test 4: Quantization Visualization
    # --------------------------------------

    gray = cv2.imread("pattern/pattern.png", 0)

    pieces = []

    for L in [2, 4, 8, 16, 256]:
        pieces.append(quantize(gray, L))

    montage = np.hstack(pieces)

    cv2.imwrite("quantize_check.png", montage)

    # --------------------------------------
    # Test 5: Filtering and PSNR
    # --------------------------------------

    clean = cv2.imread(
        "dataset/mixed/img_000.png", 0
    )

    np.random.seed(0)

    noisy_list = {
        "gaussian noise": add_gaussian_noise(clean, 20),
        "salt-pepper noise": add_salt_pepper_noise(clean, 0.05),
    }

    for noise_name, noisy in noisy_list.items():

        print("---", noise_name, "---")

        print(
            "بدون فیلتر: %.1f" % cv2.PSNR(clean, noisy)
        )

        for f_name, f in filters.items():

            print(
                f_name,
                ": %.1f" % cv2.PSNR(clean, f(noisy))
            )

    # --------------------------------------
    # Test 6: Filter Visualization
    # --------------------------------------

    noisy = add_salt_pepper_noise(clean, 0.05)

    pieces = [noisy]

    for f_name in ["gauss", "median", "bilateral", "equalize"]:
        pieces.append(filters[f_name](noisy))

    cv2.imwrite(
        "filters_check.png",
        np.hstack(pieces)
    )
