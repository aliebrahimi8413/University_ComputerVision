import csv
import glob
import os
import matplotlib.pyplot as plt

path = sorted(glob.glob("summary*.csv"), key=os.path.getmtime)[-1]
rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
print("خواندن از:", path)


def success(data, method, flt, L):
    for r in rows:
        if r["data"] == data and r["method"] == method and r["filter"] == flt and int(r["L"]) == L:
            return float(r["success"])
    return None


# ---------- نمودار ۱: موفقیت بر حسب L ----------
L_list = [2, 4, 8, 16, 256]
fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
for ax, flt in zip(axes, ["none", "gauss"]):
    for method in ["sift", "akaze", "orb", "hu"]:
        ys = [success("noisy", method, flt, L) for L in L_list]
        ax.plot(range(len(L_list)), ys, marker="o", label=method.upper())
    if flt == "none":
        pts = [(i, success("noisyA5", "template", "none", L)) for i, L in enumerate(L_list)]
        pts = [p for p in pts if p[1] is not None]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="s", linestyle="--",
                label="Template (step 5)")
    ax.set_xticks(range(len(L_list)))
    ax.set_xticklabels([str(L) for L in L_list])
    ax.set_xlabel("quantization levels L")
    ax.set_title("filter: " + flt)
    ax.grid(alpha=0.3)
axes[0].set_ylabel("success rate (%)")
axes[0].legend()
plt.tight_layout()
plt.savefig("plot_L.png", dpi=200)

# ---------- نمودار ۲: گام زاویه در تطبیق قالب ----------
steps = ["20", "10", "5", "2.5"]
succ = [success("noisyA20", "template", "none", 256), success("noisy", "template", "none", 256),
        success("noisyA5", "template", "none", 256), success("noisyA2p5", "template", "none", 256)]
time_s = [2.70, 5.15, 10.18, 21.04]      # از benchmark_time.py

fig, ax1 = plt.subplots(figsize=(6, 4))
ax1.plot(steps, succ, marker="o", color="tab:blue")
ax1.set_xlabel("angle step (deg)")
ax1.set_ylabel("success rate (%)", color="tab:blue")
ax1.set_ylim(0, 105)
ax2 = ax1.twinx()
ax2.plot(steps, time_s, marker="s", color="tab:red")
ax2.set_ylabel("time per image (s)", color="tab:red")
ax1.grid(alpha=0.3)
plt.tight_layout()
plt.savefig("plot_step.png", dpi=200)
print("ساخته شد: plot_L.png و plot_step.png")