import cv2
import os
import glob
import shutil
import numpy as np
from tools import add_gaussian_noise, add_salt_pepper_noise

np.random.seed(3)

# هر سطح: (برچسب، sigma نویز گاوسی، درصد نمک‌فلفلی)
levels = [("noisy2", 30, 0.05)]

for tag, sigma, amount in levels:
    for src_name in ["mixed", "no_pattern"]:
        src = "dataset/" + src_name
        dst = "dataset/" + src_name + "_" + tag
        os.makedirs(dst, exist_ok=True)
        if src_name == "mixed":
            shutil.copy(src + "/truth.csv", dst + "/truth.csv")   # حقیقت مبنا همان است
        for path in sorted(glob.glob(src + "/*.png")):
            img = cv2.imread(path)
            img = add_gaussian_noise(img, sigma)
            img = add_salt_pepper_noise(img, amount)
            cv2.imwrite(dst + "/" + os.path.basename(path), img)
        print("ساخته شد:", dst)