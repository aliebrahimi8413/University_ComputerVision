import cv2
import os
import glob
import numpy as np
from tools import add_gaussian_noise, add_salt_pepper_noise

np.random.seed(2)

src = "dataset/no_pattern"
dst = "dataset/no_pattern_noisy"
os.makedirs(dst, exist_ok=True)

for path in sorted(glob.glob(src + "/*.png")):
    img = cv2.imread(path)
    img = add_gaussian_noise(img, 15)          # همان نویز make_noisy.py
    img = add_salt_pepper_noise(img, 0.02)
    cv2.imwrite(dst + "/" + os.path.basename(path), img)

print("تعداد تصاویر ساخته‌شده:", len(glob.glob(dst + "/*.png")))   # انتظار: ۶۰