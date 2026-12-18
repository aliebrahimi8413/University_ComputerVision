import numpy as np

data = np.load("results_template_none_L256.npz")
true_vals = data["true_vals"]
found_vals = data["found_vals"]
scores = data["scores"]
times = data["times"]
no_scores = data["no_scores"]

# خطاها
pos_errors = np.hypot(found_vals[:, 0] - true_vals[:, 0], found_vals[:, 1] - true_vals[:, 1])
angle_errors = np.abs((found_vals[:, 2] - true_vals[:, 2] + 180) % 360 - 180)
scale_errors = np.abs(found_vals[:, 3] - true_vals[:, 3])

print("خطای محل (میانه): %.2f px، بیشینه: %.2f px" % (np.median(pos_errors), pos_errors.max()))
print("خطای زاویه (میانه): %.2f°، بیشینه: %.2f°" % (np.median(angle_errors), angle_errors.max()))
print("خطای اندازه (میانه): %.3f" % np.median(scale_errors))
print("زمان هر تصویر (میانه): %.2f s" % np.median(times))

# جدول آستانه
print("آستانه | الگودار پذیرفته | بدون‌الگو پذیرفته")
for threshold in np.arange(0.3, 1.01, 0.05):
    accept_true = np.mean(scores < threshold) * 100
    accept_false = np.mean(no_scores < threshold) * 100
    print("%.2f   |  %5.1f%%  |  %5.1f%%" % (threshold, accept_true, accept_false))

# همبستگی با فاصله‌ی زاویه (گام ۱۰ درجه)
a = true_vals[:, 2] % 10
angle_dist = np.minimum(a, 10 - a)
print("همبستگی امتیاز و فاصله‌ی زاویه: %.2f" % np.corrcoef(scores, angle_dist)[0, 1])

################ Update #################

# امتیاز تصاویر بدون الگو به تفکیک پس‌زمینه (هر ۱۰ تصویر یک پس‌زمینه است)
for b in range(len(no_scores) // 10):
    group = no_scores[b * 10:(b + 1) * 10]
    print("پس‌زمینه‌ی", b, "| کمینه: %.3f | میانگین: %.3f" % (min(group), np.mean(group)))