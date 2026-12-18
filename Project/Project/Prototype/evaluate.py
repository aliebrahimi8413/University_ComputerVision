import numpy as np
import csv
import glob
import os
import time

# ---------- معیار موفقیت (ثابت؛ بعد از دیدن نتایج تغییرش ندهید) ----------
POS_TOL = 10.0      # پیکسل
ANGLE_TOL = 10.0    # درجه
SCALE_TOL = 0.15    # اختلاف مطلق اندازه

# جهت امتیاز: True یعنی امتیاز بزرگ‌تر بهتر است
# (تطبیق قالب مقدار SQDIFF می‌دهد که کمتر = بهتر است)
higher_is_better = {"template": False, "orb": True, "sift": True, "akaze": True, "hu": True}


def safe_stat(values, func):
    # اگر هیچ تشخیصی نبود، به‌جای خطا nan برمی‌گرداند
    if len(values) == 0:
        return np.nan
    return func(values)


def evaluate(path, method):
    data = np.load(path)
    true_vals = data["true_vals"]
    found_vals = data["found_vals"]
    scores = data["scores"]
    times = data["times"]
    no_scores = data["no_scores"]

    n = len(true_vals)
    failed = np.isnan(found_vals[:, 0])      # تصاویری که روش چیزی پیدا نکرد
    ok = ~failed

    # خطاها فقط روی تصاویری حساب می‌شوند که روش چیزی پیدا کرده
    pos_err = np.hypot(found_vals[ok, 0] - true_vals[ok, 0],
                       found_vals[ok, 1] - true_vals[ok, 1])
    angle_err = np.abs((found_vals[ok, 2] - true_vals[ok, 2] + 180) % 360 - 180)
    scale_err = np.abs(found_vals[ok, 3] - true_vals[ok, 3])

    # نرخ موفقیت: شکست‌ها هم جزو کل تصاویرند
    success = (pos_err < POS_TOL) & (angle_err < ANGLE_TOL) & (scale_err < SCALE_TOL)
    success_rate = success.sum() / n * 100

    # هشدار اشتباه: آستانه‌ای که ۹۵٪ الگوهای واقعی را بپذیرد
    # (اگر بیش از ۵٪ شکست داشته باشیم، این عدد معنی ندارد)
    if higher_is_better[method]:
        threshold = np.percentile(scores, 5)
        false_alarm = np.mean(no_scores >= threshold) * 100
    else:
        threshold = np.percentile(scores, 95)
        false_alarm = np.mean(no_scores <= threshold) * 100

    # AUC: احتمال اینکه امتیاز یک تصویر الگودار از تصویر بدون الگو بهتر باشد.
    # تصویر الگودار فقط وقتی «درست» حساب می‌شود که محل، زاویه و اندازه هم درست باشند؛
    # وگرنه امتیازش بدترین مقدار می‌شود
    no_detection = 0.0 if higher_is_better[method] else 1e9
    eff_scores = np.full(n, no_detection)
    success_idx = np.where(ok)[0][success]          # شماره‌ی تصاویر موفق
    eff_scores[success_idx] = scores[success_idx]
    if higher_is_better[method]:
        better = eff_scores[:, None] > no_scores[None, :]
    else:
        better = eff_scores[:, None] < no_scores[None, :]
    equal = eff_scores[:, None] == no_scores[None, :]
    auc = (better.sum() + 0.5 * equal.sum()) / (n * len(no_scores))

    p95 = lambda v: np.percentile(v, 95)
    return {"n": n,
            "failures": int(failed.sum()),
            "success": success_rate,
            "pos_med": safe_stat(pos_err, np.median),
            "pos_p95": safe_stat(pos_err, p95),
            "ang_med": safe_stat(angle_err, np.median),
            "ang_p95": safe_stat(angle_err, p95),
            "scl_med": safe_stat(scale_err, np.median),
            "ms_med": np.median(times) * 1000,
            "false_alarm": false_alarm,
            "auc": auc}


# ---------- پیدا کردن همه‌ی فایل‌های نتیجه و ارزیابی ----------
rows = []
for path in sorted(glob.glob("results_*.npz")):
    name = os.path.basename(path)[:-4]        # مثلاً results_orb_none_L256_noisy2
    parts = name.split("_")                   # ["results", "orb", "none", "L256", "noisy2"]
    method = parts[1]
    filter_name = parts[2]
    L = int(parts[3][1:])
    tag = parts[4] if len(parts) > 4 else "clean"
    if method not in higher_is_better:
        print("روش ناشناخته، رد شد:", name)
        continue
    row = evaluate(path, method)
    row["method"] = method
    row["filter"] = filter_name
    row["L"] = L
    row["data"] = tag
    rows.append(row)

rows.sort(key=lambda r: (r["data"], r["method"], r["filter"], r["L"]))

# ---------- چاپ جدول ----------
print("%-6s %-9s %-9s %4s %4s %7s | %7s %7s | %7s %7s | %7s | %8s | %6s | %5s" % (
    "data", "method", "filter", "L", "fail", "succ%", "pos_med", "pos_p95",
    "ang_med", "ang_p95", "scl_med", "ms_med", "FA%", "AUC"))
for r in rows:
    print("%-6s %-9s %-9s %4d %4d %7.1f | %7.2f %7.2f | %7.2f %7.2f | %7.3f | %8.1f | %6.1f | %5.3f" % (
        r["data"], r["method"], r["filter"], r["L"], r["failures"], r["success"],
        r["pos_med"], r["pos_p95"], r["ang_med"], r["ang_p95"],
        r["scl_med"], r["ms_med"], r["false_alarm"], r["auc"]))

# ---------- ذخیره‌ی جدول در فایل CSV ----------
columns = ["data", "method", "filter", "L", "n", "failures", "success", "pos_med", "pos_p95",
           "ang_med", "ang_p95", "scl_med", "ms_med", "false_alarm", "auc"]
csv_name = "summary.csv"
try:
    f = open(csv_name, "w", newline="", encoding="utf-8-sig")
except PermissionError:
    # فایل در Excel باز است؛ با نام دیگری ذخیره می‌کنیم
    csv_name = "summary_%d.csv" % int(time.time())
    f = open(csv_name, "w", newline="", encoding="utf-8-sig")
writer = csv.DictWriter(f, fieldnames=columns)
writer.writeheader()
for r in rows:
    writer.writerow({c: r[c] for c in columns})
f.close()
print("جدول در", csv_name, "ذخیره شد")