import numpy as np

method_list = ["orb", "sift", "akaze", "hu"]

for method in method_list:
    data = np.load("results_%s_none_L256.npz" % method)
    true_vals = data["true_vals"]
    found_vals = data["found_vals"]
    scores = data["scores"]
    times = data["times"]
    no_scores = data["no_scores"]

    failed = np.isnan(found_vals[:, 0])
    ok = ~failed
    pos_errors = np.hypot(found_vals[ok, 0] - true_vals[ok, 0], found_vals[ok, 1] - true_vals[ok, 1])
    angle_errors = np.abs((found_vals[ok, 2] - true_vals[ok, 2] + 180) % 360 - 180)
    scale_errors = np.abs(found_vals[ok, 3] - true_vals[ok, 3])
    success = (pos_errors < 10) & (angle_errors < 10) & (scale_errors < 0.15)

    print("=====", method, "=====")
    print("شکست: %d از %d | نرخ موفقیت: %.1f%%" % (failed.sum(), len(failed), success.sum() / len(failed) * 100))
    print("محل: میانه %.2f، بیشینه %.2f px" % (np.median(pos_errors), pos_errors.max()))
    print("زاویه: میانه %.2f، بیشینه %.2f درجه" % (np.median(angle_errors), angle_errors.max()))
    print("اندازه: میانه %.3f" % np.median(scale_errors))
    print("زمان (میانه): %.4f s" % np.median(times))
    print("جفت درست: الگودار کمینه %d | بدون الگو بیشینه %d" % (scores.min(), no_scores.max()))
    for threshold in [5, 10, 15, 20, 30, 50, 60, 70, 80, 90]:
        print("  آستانه %2d | الگودار %5.1f%% | بدون الگو %5.1f%%" % (
            threshold, np.mean(scores >= threshold) * 100, np.mean(no_scores >= threshold) * 100))
    
    # تصاویری که جفت درست کمی دارند: اندازه و زاویه‌شان چیست؟
    low = np.where(scores < 10)[0]
    for i in low:
        print("  تصویر", i, "| جفت درست:", scores[i],
              "| اندازه‌ی واقعی: %.2f" % true_vals[i, 3],
              "| زاویه‌ی واقعی: %.0f" % true_vals[i, 2])