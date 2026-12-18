import cv2
import os
import shutil
import numpy as np
from tools import add_gaussian_noise, add_salt_pepper_noise

np.random.seed(1)

src = "dataset/mixed"
dst = "dataset/mixed_noisy"
os.makedirs(dst, exist_ok=True)
shutil.copy(src + "/truth.csv", dst + "/truth.csv")   # حقیقت مبنا همان است

for i in range(200):
    name = "img_%03d.png" % i
    img = cv2.imread(src + "/" + name)
    img = add_gaussian_noise(img, 15)                  # نویز گاوسی روی هر سه کانال
    img = add_salt_pepper_noise(img, 0.02)             # نویز نمک‌فلفلی ملایم
    cv2.imwrite(dst + "/" + name, img)