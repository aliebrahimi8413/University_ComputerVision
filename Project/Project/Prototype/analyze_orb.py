import numpy as np

data = np.load("results_orb_none_L256.npz")
true_vals = data["true_vals"]
found_vals = data["found_vals"]
scores = data["scores"]
times = data["times"]
no_scores = data["no_scores"]

failed = np.isnan(found_vals[:, 0])      # تصاویری که ORB پیدا نکرد
print("تعداد شکست (پیدا نشد): %d از %d" % (failed.sum(), len(failed)))

ok = ~failed
pos_errors = np.hypot(found_vals[ok, 0] - true_vals[ok, 0], found_vals[ok, 1] - true_vals[ok, 1])
angle_errors = np.abs((found_vals[ok, 2] - true_vals[ok, 2] + 180) % 360 - 180)
scale_errors = np.abs(found_vals[ok, 3] - true_vals[ok, 3])

# معیار موفقیت (قبل از دیدن نتایج ثابت شده است)
success = (pos_errors < 10) & (angle_errors < 10) & (scale_errors < 0.15)
print("نرخ موفقیت (محل<10px، زاویه<10°، اندازه<0.15): %.1f%%" % (success.sum() / len(failed) * 100))

print("خطای محل (میانه): %.2f px، بیشینه: %.2f px" % (np.median(pos_errors), pos_errors.max()))
print("خطای زاویه (میانه): %.2f°، بیشینه: %.2f°" % (np.median(angle_errors), angle_errors.max()))
print("خطای اندازه (میانه): %.3f" % np.median(scale_errors))
print("زمان هر تصویر (میانه): %.4f s" % np.median(times))

# جدول آستانه: اینجا امتیاز بزرگ‌تر یعنی بهتر، پس شرط پذیرش «بزرگ‌تر یا مساوی» است
print("آستانه (جفت درست) | الگودار پذیرفته | بدون‌الگو پذیرفته")
for threshold in [5, 8, 10, 15, 20, 30, 50]:
    accept_true = np.mean(scores >= threshold) * 100
    accept_false = np.mean(no_scores >= threshold) * 100
    print("%3d               |  %5.1f%%  |  %5.1f%%" % (threshold, accept_true, accept_false))

######################## Update ########

print("کمینه‌ی جفت درست (الگودار):", scores.min())
print("بیشینه‌ی جفت درست (بدون الگو):", no_scores.max())
# رابطه‌ی تعداد جفت درست با اندازه‌ی واقعی الگو
print("همبستگی جفت درست و اندازه‌ی واقعی: %.2f" % np.corrcoef(scores, true_vals[:, 3])[0, 1])