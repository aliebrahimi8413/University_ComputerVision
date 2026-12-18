import numpy as np

fail_sets = {}
for method in ["orb", "sift", "akaze"]:
    data = np.load("results_%s_equalize_L256_clean.npz" % method)
    fail_sets[method] = set(np.where(np.isnan(data["found_vals"][:, 0]))[0])
    print(method, "| تعداد شکست:", len(fail_sets[method]))
common = fail_sets["orb"] & fail_sets["sift"] & fail_sets["akaze"]
print("شکست مشترک در هر سه روش:", len(common), "تصویر")