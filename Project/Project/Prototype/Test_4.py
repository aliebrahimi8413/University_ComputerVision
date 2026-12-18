import numpy as np

a = np.load("results_template_none_L256_clean.npz")
b = np.load("results_template_none_L256_noisy.npz")
print("محل‌های یافته‌شده یکی است؟", np.allclose(a["found_vals"], b["found_vals"]))
print("بیشینه‌ی اختلاف امتیاز: %.4f" % np.abs(a["scores"] - b["scores"]).max())