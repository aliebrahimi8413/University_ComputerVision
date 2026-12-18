import numpy as np

path = "results_template_none_L256_clean.npz"
data = np.load(path)
true_vals = data["true_vals"]
found_vals = data["found_vals"]
scores = data["scores"]

pos_err = np.hypot(found_vals[:, 0] - true_vals[:, 0], found_vals[:, 1] - true_vals[:, 1])
angle_err = np.abs((found_vals[:, 2] - true_vals[:, 2] + 180) % 360 - 180)
scale_err = np.abs(found_vals[:, 3] - true_vals[:, 3])

bad = np.where((pos_err >= 10) | (angle_err >= 10) | (scale_err >= 0.15))[0]
for i in bad:
    print("تصویر %2d | خطای محل %6.1f px | خطای زاویه %5.1f° | اندازه‌ی واقعی %.2f، یافته %.2f"
          " | زاویه‌ی واقعی %3.0f | مرکز واقعی (%3.0f, %3.0f) | امتیاز %.3f" % (
              i, pos_err[i], angle_err[i], true_vals[i, 3], found_vals[i, 3],
              true_vals[i, 2], true_vals[i, 0], true_vals[i, 1], scores[i]))