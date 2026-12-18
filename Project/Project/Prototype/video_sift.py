import numpy as np

d = np.load("video_sift.npz")
tv, fv = d["true_vals"], d["found_vals"]
ok = ~np.isnan(fv[:, 0])

dx = fv[ok, 0] - tv[ok, 0]
dy = fv[ok, 1] - tv[ok, 1]
print("در قاب تصویر | میانگین (%.2f, %.2f) | انحراف معیار (%.2f, %.2f)" % (dx.mean(), dy.mean(), dx.std(), dy.std()))

# همان انحراف در دستگاه مختصات خود الگو (با زاویه‌ی واقعی چرخانده و بر اندازه تقسیم می‌شود)
a = np.radians(tv[ok, 2])
s = tv[ok, 3]
px = (np.cos(a) * dx - np.sin(a) * dy) / s
py = (np.sin(a) * dx + np.cos(a) * dy) / s
print("در قاب الگو  | میانگین (%.2f, %.2f) | انحراف معیار (%.2f, %.2f)" % (px.mean(), py.mean(), px.std(), py.std()))