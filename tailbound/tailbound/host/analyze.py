"""
analyze.py - turn the serial logs into the results table and plots.

Usage:
    pip install numpy matplotlib
    python host/analyze.py data/raw --out-dir results --deadline-ms 50   (a folder: every .txt inside)
    python analyze.py stm32.txt esp32_E1.txt --deadline-ms 50   (or explicit files / globs)

Each log holds lines "TAG,cycles" (lines starting with '#' are ignored).
Tags starting with S are converted at 168 MHz, tags starting with E at 240 MHz.

Writes results.md (table) and latency_ecdf.png, latency_box.png.
"""
import argparse
import glob
import os
from collections import defaultdict
import numpy as np
import matplotlib.pyplot as plt

CLOCK_HZ = {"S": 168e6, "E": 240e6}
LABELS = {
    "S1": "STM32 baseline (ART on)",
    "S2": "STM32 + 10 kHz ISR",
    "S3": "STM32 ART cache off",
    "E1": "ESP32 baseline (core 1)",
    "E2": "ESP32 + 10 kHz ISR, same core",
    "E3": "ESP32 + 10 kHz ISR, other core",
}

ap = argparse.ArgumentParser()
ap.add_argument("logs", nargs="+")
ap.add_argument("--deadline-ms", type=float, default=None,
                help="deadline per inference, to count misses")
ap.add_argument("--out-dir", default=".", help="where results.md and the plots are written")
args = ap.parse_args()
os.makedirs(args.out_dir, exist_ok=True)
OUT = lambda name: os.path.join(args.out_dir, name)

paths = []
for a in args.logs:
    if os.path.isdir(a):
        paths += sorted(glob.glob(os.path.join(a, "*.txt")))
    else:
        paths += sorted(glob.glob(a)) or [a]

data = defaultdict(list)
for path in paths:
    with open(path, errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "," not in line:
                continue
            tag, val = line.split(",", 1)
            try:
                data[tag].append(int(val))
            except ValueError:
                pass

rows = []
us = {}
for tag in sorted(data):
    c = np.array(data[tag], dtype=np.float64)
    t = c / CLOCK_HZ[tag[0]] * 1e6          # microseconds
    us[tag] = t
    mean, p50, p99, mx = t.mean(), np.percentile(t, 50), np.percentile(t, 99), t.max()
    row = [tag, LABELS.get(tag, tag), len(t), mean / 1e3, p50 / 1e3, p99 / 1e3, mx / 1e3,
           mx / mean, t.std() / mean * 100]
    if args.deadline_ms:
        row.append(int((t / 1e3 > args.deadline_ms).sum()))
    rows.append(row)

head = ["Tag", "Configuration", "Runs", "Mean (ms)", "p50 (ms)", "p99 (ms)", "Max (ms)",
        "Max/mean", "Jitter CV (%)"]
if args.deadline_ms:
    head.append(f"Misses @ {args.deadline_ms:g} ms")
md = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
for r in rows:
    cells = [r[0], r[1], str(r[2])] + [f"{v:.3f}" for v in r[3:7]] + [f"{r[7]:.3f}", f"{r[8]:.2f}"]
    if args.deadline_ms:
        cells.append(str(r[9]))
    md.append("| " + " | ".join(cells) + " |")
open(OUT("results.md"), "w").write("\n".join(md) + "\n")
print("\n".join(md))

# ECDF per board: shows the whole distribution, the tail is what matters
fig, axes = plt.subplots(1, 2, figsize=(11, 4))
for ax, board in zip(axes, ["S", "E"]):
    for tag in [k for k in sorted(us) if k.startswith(board)]:
        t = np.sort(us[tag]) / 1e3
        ax.step(t, np.arange(1, len(t) + 1) / len(t), where="post", label=LABELS.get(tag, tag))
    ax.set_title("STM32F407 (Cortex-M4 @168 MHz)" if board == "S" else "ESP32 (LX6 @240 MHz)")
    ax.set_xlabel("inference latency (ms)")
    ax.set_ylabel("fraction of runs ≤ x")
    ax.grid(alpha=0.3)
    if args.deadline_ms:
        ax.axvline(args.deadline_ms, ls="--", c="k", lw=1)
    ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(OUT("latency_ecdf.png"), dpi=150)

fig, ax = plt.subplots(figsize=(9, 4))
tags = sorted(us)
ax.boxplot([us[k] / 1e3 for k in tags], whis=(0, 100), showfliers=False)
ax.set_xticks(range(1, len(tags) + 1), [LABELS.get(k, k) for k in tags], rotation=20, ha="right",
              fontsize=8)
ax.set_ylabel("latency (ms), whiskers = min/max")
ax.grid(alpha=0.3, axis="y")
fig.tight_layout()
fig.savefig(OUT("latency_box.png"), dpi=150)
print("wrote results.md, latency_ecdf.png, latency_box.png")
