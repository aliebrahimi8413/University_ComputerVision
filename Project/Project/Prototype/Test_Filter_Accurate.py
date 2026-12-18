import cv2
import numpy as np
import glob
from tools import add_gaussian_noise, add_salt_pepper_noise

np.random.seed(0)
files = sorted(glob.glob("dataset/mixed/*.png"))[:30]
clean_list = [cv2.imread(p, 0) for p in files]

# نویز فقط یک بار ساخته شود تا همه‌ی فیلترها روی همان تصاویر نویزی سنجیده شوند
noisy_sets = {
    "gaussian noise": [add_gaussian_noise(c, 20) for c in clean_list],
    "salt-pepper noise": [add_salt_pepper_noise(c, 0.05) for c in clean_list],
}

test_filters = {
    "none": lambda g: g,
    "gauss 3x3": lambda g: cv2.GaussianBlur(g, (3, 3), 0),
    "gauss 5x5": lambda g: cv2.GaussianBlur(g, (5, 5), 0),
    "median 3": lambda g: cv2.medianBlur(g, 3),
    "median 5": lambda g: cv2.medianBlur(g, 5),
    "bilateral": lambda g: cv2.bilateralFilter(g, 9, 75, 75),
}

for noise_name, noisy_list in noisy_sets.items():
    print("---", noise_name, "---")
    for f_name, f in test_filters.items():
        total = 0
        for clean, noisy in zip(clean_list, noisy_list):
            total += cv2.PSNR(clean, f(noisy))
        print(f_name, ": %.2f" % (total / len(clean_list)))