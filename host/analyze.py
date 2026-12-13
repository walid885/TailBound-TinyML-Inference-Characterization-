"""
analyze.py - turn the serial logs into the results table and plots.

Usage:
    pip install numpy matplotlib
    python host/analyze.py data/raw --out-dir results --deadline-ms 50   (a folder: every .txt inside)
    python analyze.py stm32.txt esp32_E1.txt --deadline-ms 50   (or explicit files / globs)

Each log holds lines "TAG,cycles" (lines starting with '#' are ignored).
Tags starting with S are converted at 168 MHz, tags starting with E at 240 MHz.
Tags E2r<hz> / S2r<hz> are the interrupt-rate sweep (step 4, firmware/common/bench_config.h).

Writes results.md (tables), latency_ecdf.png, latency_box.png and, when sweep data exists,
latency_sweep.png.

Sweep model (response-time analysis with one periodic interrupt of period T = 1/f and cost c):
    R = C0 + ceil(R / T) * c
C0 = baseline latency (E1/S1). Per rate, the implied cost per interrupt is
(R_mean - C0_mean) / (f * R_mean); if the model holds it is the same at every rate. A straight line
R_mean = a + c * (interrupts per inference) is also fitted with a free intercept: c is the marginal
cost per interrupt, a - C0_mean a fixed offset the constant-cost model does not explain. The model
bound uses the baseline observed maximum and the largest per-rate cost: a bound derived from
measurements, not a WCET.

Firmware builds: a log's build is the ELF SHA-256 from the ESP-IDF boot banner, or the flashed
binary's SHA-256 recorded by log_serial --firmware (STM32), or, if neither, the header's commit. Per board, the main tables and plots use only the newest build
(one build per board, CLAUDE.md rule 4). Older builds are summarised in a separate table: a different
code layout alone can shift latency, so builds are never pooled.
"""
import argparse
import glob
import math
import os
import re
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
ap.add_argument("--model", help=".tflite model: counts MACs per inference for the cross-board table")
args = ap.parse_args()
os.makedirs(args.out_dir, exist_ok=True)
OUT = lambda name: os.path.join(args.out_dir, name)

paths = []
for a in args.logs:
    if os.path.isdir(a):
        paths += sorted(glob.glob(os.path.join(a, "*.txt")))
    else:
        paths += sorted(glob.glob(a)) or [a]

# per log: board, firmware build, time, samples
logs = []
for path in paths:
    board, build, stamp, samples = None, None, "", defaultdict(list)
    with open(path, errors="ignore") as f:
        for line in f:
            line = re.sub(r"\x1b\[[0-9;]*m", "", line).strip()
            h = re.match(r"# log_serial: (\S+) .*commit=(\S+)", line)
            if h:
                stamp, commit = h.group(1), h.group(2)
                fw = re.search(r"firmware=([0-9a-f]+)", line)
                if fw:
                    build = "bin " + fw.group(1)
            e = re.search(r"ELF file SHA256:\s*([0-9a-f]+)", line)
            if e:
                build = "elf " + e.group(1)
            # only "S<n>,<cycles>" / "E<n>,<cycles>" / "E2r<hz>,<cycles>" samples;
            # skips '#' info and boot-ROM text
            m = re.fullmatch(r"([ES]\d+(?:r\d+)?),(\d+)", line)
            if m:
                samples[m.group(1)].append(int(m.group(2)))
                board = m.group(1)[0]
    if board:
        logs.append(dict(path=path, board=board, build=build or f"commit {commit}", stamp=stamp,
                         samples=samples))

newest = {}                                   # board -> build of its most recent log
for lg in sorted(logs, key=lambda lg: lg["stamp"]):
    newest[lg["board"]] = lg["build"]

data = defaultdict(list)
for lg in logs:
    if lg["build"] == newest[lg["board"]]:
        for tag, v in lg["samples"].items():
            data[tag] += v

def sweep_hz(tag):
    m = re.fullmatch(r"[ES]2r(\d+)", tag)
    return int(m.group(1)) if m else None


def tag_order(tag):                       # S1 S2 S3 ... then the sweep by rate, per board
    hz = sweep_hz(tag)
    return (tag[0], hz is not None, hz or 0, tag)


def label(tag):
    hz = sweep_hz(tag)
    if hz is None:
        return LABELS.get(tag, tag)
    board = "STM32" if tag[0] == "S" else "ESP32"
    return f"{board} sweep: {hz / 1000:g} kHz ISR, same core"


rows = []
us = {}
for tag in sorted(data, key=tag_order):
    c = np.array(data[tag], dtype=np.float64)
    t = c / CLOCK_HZ[tag[0]] * 1e6          # microseconds
    us[tag] = t
    mean, p50, p99, mx = t.mean(), np.percentile(t, 50), np.percentile(t, 99), t.max()
    row = [tag, label(tag), len(t), mean / 1e3, p50 / 1e3, p99 / 1e3, mx / 1e3,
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

# ---- firmware builds ---------------------------------------------------------------------------
md += ["", "### Firmware builds", "",
       "| Board | Build | Logs | In main tables | E1/S1 mean (ms) | E2/S2 mean (ms) | E3/S3 mean (ms) |",
       "|---|---|---|---|---|---|---|"]
builds = defaultdict(list)
for lg in logs:
    builds[(lg["board"], lg["build"])].append(lg)
for (board, build), lgs in sorted(builds.items(), key=lambda kv: min(lg["stamp"] for lg in kv[1])):
    def mean_ms(tag):
        v = [x for lg in lgs for x in lg["samples"].get(tag, [])]
        return f"{np.mean(v) / CLOCK_HZ[board]  * 1e3:.3f}" if v else "–"
    names = ", ".join(os.path.basename(lg["path"]) for lg in lgs)
    md.append(f"| {'STM32' if board == 'S' else 'ESP32'} | `{build}` | {names} | "
              f"{'yes' if newest[board] == build else 'no'} | {mean_ms(board + '1')} | "
              f"{mean_ms(board + '2')} | {mean_ms(board + '3')} |")
md += ["", "Builds are never pooled: the same inference code at a different code layout can run at a "
           "different speed."]

# ---- step 4: interrupt-rate sweep -------------------------------------------------------------
sweep_boards = []
sweep_fit = {}                                # board -> fitted sweep numbers, for the comparison
for board in ["S", "E"]:
    base = f"{board}1"
    pts = sorted((sweep_hz(k), k) for k in us if k[0] == board and sweep_hz(k))
    if base not in us or not pts:
        continue
    c0_mean, c0_max = us[base].mean(), us[base].max()              # microseconds
    f = np.array([hz for hz, _ in pts], dtype=float)
    r_mean = np.array([us[k].mean() for _, k in pts])
    r_max = np.array([us[k].max() for _, k in pts])
    n_isr = f * r_mean / 1e6                                         # interrupts per inference
    c_rate = (r_mean - c0_mean) / n_isr                              # per-interrupt cost, us
    c_fit, a_fit = np.polyfit(n_isr, r_mean, 1)                     # free intercept
    c_fit, a_fit = float(c_fit), float(a_fit)
    pred = a_fit + c_fit * n_isr
    ss_res = float(np.sum((r_mean - pred) ** 2))
    ss_tot = float(np.sum((r_mean - r_mean.mean()) ** 2))
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    c_bound = float(c_rate.max())

    def rta(hz, c0=c0_max, c=c_bound):                              # fixed-point iteration, us
        r = c0
        for _ in range(1000):
            r_next = c0 + math.ceil(r * hz / 1e6) * c
            if abs(r_next - r) < 1e-9:
                break
            r = r_next
        return r_next

    bound = np.array([rta(hz) for hz in f])
    name = "STM32F407" if board == "S" else "ESP32"
    md += ["", f"### Interrupt-rate sweep, {name} (interrupt on the inference core)", "",
           f"Baseline {base}: mean {c0_mean / 1e3:.3f} ms, observed max {c0_max / 1e3:.3f} ms. "
           f"Line fit over the sweep: marginal cost per interrupt c = {c_fit:.3f} µs, intercept "
           f"{a_fit / 1e3:.3f} ms = baseline + {(a_fit - c0_mean) / 1e3:.3f} ms fixed offset "
           f"(R² = {r2:.4f}).", "",
           f"Constant-cost check: the implied cost per interrupt ranges from {c_rate.min():.3f} to "
           f"{c_rate.max():.3f} µs across rates"
           + (" - roughly constant, as the model assumes." if c_rate.max() < 1.1 * c_rate.min() else
              " - not constant: the simple model R = C0 + ceil(R·f)·c with one fixed c does not hold "
              "for this board."), "",
           "| Rate (kHz) | Runs | Interrupts / inference | Mean (ms) | Overhead vs baseline (%) "
           "| Cost per interrupt (µs) | Model mean (ms) | Observed max (ms) | Model bound (ms) "
           "| Bound ≥ observed max |",
           "|" + "---|" * 10]
    for i, (hz, k) in enumerate(pts):
        md.append(f"| {hz / 1000:g} | {len(us[k])} | {n_isr[i]:.1f} | {r_mean[i] / 1e3:.3f} | "
                  f"{(r_mean[i] / c0_mean - 1) * 100:.2f} | {c_rate[i]:.3f} | {pred[i] / 1e3:.3f} | "
                  f"{r_max[i] / 1e3:.3f} | {bound[i] / 1e3:.3f} | "
                  f"{'yes' if bound[i] >= r_max[i] else 'NO'} |")
    ref = f"{board}2"
    if ref in us and f"{board}2r10000" in us:
        md += ["", f"Consistency: {ref} (10 kHz, earlier in the same boot) mean "
                   f"{us[ref].mean() / 1e3:.3f} ms vs {board}2r10000 mean "
                   f"{us[board + '2r10000'].mean() / 1e3:.3f} ms."]
    md += ["", f"Model bound: R = C0 + ceil(R·f)·c with C0 = {base} observed max and c = largest "
               f"per-rate cost ({c_bound:.3f} µs). Derived from these measurements: not a WCET."]
    sweep_boards.append((name, f, r_mean, r_max, bound, c0_mean, c_fit, a_fit))
    sweep_fit[board] = dict(c_fit=c_fit, offset=a_fit - c0_mean, c_min=float(c_rate.min()),
                            c_max=float(c_rate.max()), r2=r2,
                            ovh20=(r_mean[-1] / c0_mean - 1) * 100 if f[-1] == 20000 else None)


# ---- cross-board comparison --------------------------------------------------------------------
def count_macs(path):
    """Multiply-accumulates of one inference: CONV_2D, DEPTHWISE_CONV_2D, FULLY_CONNECTED."""
    try:
        from ai_edge_litert.interpreter import Interpreter
    except ImportError:
        import tensorflow as tf
        Interpreter = tf.lite.Interpreter
    it = Interpreter(model_path=path)
    it.allocate_tensors()
    t = {d["index"]: d for d in it.get_tensor_details()}
    macs = 0
    for op in it._get_ops_details():
        out = t[op["outputs"][0]]["shape"]
        w = t[op["inputs"][1]]["shape"] if len(op["inputs"]) > 1 else None
        if op["op_name"] == "CONV_2D":
            macs += int(np.prod(out)) * int(w[1] * w[2] * w[3])
        elif op["op_name"] == "DEPTHWISE_CONV_2D":
            macs += int(np.prod(out)) * int(w[1] * w[2])
        elif op["op_name"] == "FULLY_CONNECTED":
            macs += int(w[0] * w[1]) * int(out[0])
    return macs


if "S1" in us and "E1" in us:
    macs = count_macs(args.model) if args.model else None
    mhz = {b: CLOCK_HZ[b] / 1e6 for b in "SE"}

    def ms(tag, fn=np.mean):
        return fn(us[tag]) / 1e3 if tag in us else None

    def ovh(tag, base):
        return (us[tag].mean() / us[base].mean() - 1) * 100 if tag in us and base in us else None

    def fmt(v, spec):
        return "–" if v is None else format(v, spec)

    rows = [
        ("Core, clock", "Cortex-M4F, 168 MHz", "Xtensa LX6 (core 1 of 2), 240 MHz"),
        ("Baseline mean latency (ms)", fmt(ms("S1"), ".3f"), fmt(ms("E1"), ".3f")),
        ("Baseline observed max (ms)", fmt(ms("S1", np.max), ".3f"), fmt(ms("E1", np.max), ".3f")),
        ("Baseline max/mean", fmt(us["S1"].max() / us["S1"].mean(), ".4f"),
         fmt(us["E1"].max() / us["E1"].mean(), ".4f")),
        ("Cycles per inference (mean, millions)", fmt(us["S1"].mean() * mhz["S"] / 1e6, ".3f"),
         fmt(us["E1"].mean() * mhz["E"] / 1e6, ".3f")),
    ]
    if macs:
        rows.append((f"MACs per cycle ({macs / 1e6:.3f} M MACs per inference)",
                     fmt(macs / (us["S1"].mean() * mhz["S"]), ".3f"),
                     fmt(macs / (us["E1"].mean() * mhz["E"]), ".3f")))
    rows += [
        ("10 kHz ISR on the inference core: mean overhead (%)", fmt(ovh("S2", "S1"), ".2f"),
         fmt(ovh("E2", "E1"), ".2f")),
    ]
    sf = {b: sweep_fit.get(b) for b in "SE"}
    if sf["S"] or sf["E"]:
        g = lambda b, k, spec, scale=1.0: fmt(sf[b][k] * scale if sf[b] and sf[b][k] is not None else None, spec)
        rows += [
            ("Sweep: marginal cost per interrupt (µs)", g("S", "c_fit", ".3f"), g("E", "c_fit", ".3f")),
            ("Sweep: marginal cost per interrupt (cycles)", g("S", "c_fit", ".0f", mhz["S"]),
             g("E", "c_fit", ".0f", mhz["E"])),
            ("Sweep: fixed offset with the ISR active (ms)", g("S", "offset", ".3f", 1e-3),
             g("E", "offset", ".3f", 1e-3)),
            ("Sweep: implied cost per interrupt, min-max over rates (µs)",
             f"{g('S', 'c_min', '.2f')}–{g('S', 'c_max', '.2f')}",
             f"{g('E', 'c_min', '.2f')}–{g('E', 'c_max', '.2f')}"),
            ("Sweep: 20 kHz mean overhead (%)", g("S", "ovh20", ".2f"), g("E", "ovh20", ".2f")),
        ]
    rows += [
        ("Step 3 (board-specific): mean change vs baseline (%)",
         f"{fmt(ovh('S3', 'S1'), '+.2f')} (ART flash cache off)",
         f"{fmt(ovh('E3', 'E1'), '+.2f')} (ISR moved to the other core)"),
    ]
    md += ["", "### Cross-board comparison (same model, runtime, input and interrupt load)", "",
           "| | STM32F407 | ESP32 |", "|---|---|---|"]
    md += [f"| {a} | {b} | {c} |" for a, b, c in rows]
    md += ["", "Latency ratio ESP32/STM32 at baseline: "
           f"{us['E1'].mean() / us['S1'].mean():.3f}; cycles ratio: "
           f"{(us['E1'].mean() * mhz['E']) / (us['S1'].mean() * mhz['S']):.3f}."]

open(OUT("results.md"), "w").write("\n".join(md) + "\n")
print("\n".join(md))

# ECDF per board: shows the whole distribution, the tail is what matters.
# Only boards with data get a panel; the x axis is zoomed to the data, and the deadline is drawn
# only when it falls inside that range (otherwise the title states how far away it is).
main_tags = [k for k in sorted(us, key=tag_order) if sweep_hz(k) is None]   # sweep has its own plot
boards = [b for b in ["S", "E"] if any(k.startswith(b) for k in main_tags)]
fig, axes = plt.subplots(1, len(boards), figsize=(5.5 * len(boards), 4), squeeze=False)
for ax, board in zip(axes[0], boards):
    tags_b = [k for k in main_tags if k.startswith(board)]
    for tag in tags_b:
        t = np.sort(us[tag]) / 1e3
        ax.step(t, np.arange(1, len(t) + 1) / len(t), where="post", label=LABELS.get(tag, tag))
    lo = min(us[k].min() for k in tags_b) / 1e3
    hi = max(us[k].max() for k in tags_b) / 1e3
    pad = (hi - lo) * 0.05 or 0.01
    ax.set_xlim(lo - pad, hi + pad)
    title = "STM32F407 (Cortex-M4 @168 MHz)" if board == "S" else "ESP32 (LX6 @240 MHz)"
    if args.deadline_ms:
        if lo - pad <= args.deadline_ms <= hi + pad:
            ax.axvline(args.deadline_ms, ls="--", c="k", lw=1)
        else:
            if lo > args.deadline_ms:
                title += f"\nevery run misses the {args.deadline_ms:g} ms deadline (observed min {lo:.3f} ms)"
            else:
                title += f"\nevery run meets the {args.deadline_ms:g} ms deadline (observed max {hi:.3f} ms)"
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("inference latency (ms)")
    ax.set_ylabel("fraction of runs ≤ x")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(OUT("latency_ecdf.png"), dpi=150)

fig, ax = plt.subplots(figsize=(9, 4))
tags = main_tags
ax.boxplot([us[k] / 1e3 for k in tags], whis=(0, 100), showfliers=False)
ax.set_xticks(range(1, len(tags) + 1), [label(k) for k in tags], rotation=20, ha="right",
              fontsize=8)
ax.set_ylabel("latency (ms), whiskers = min/max")
ax.grid(alpha=0.3, axis="y")
fig.tight_layout()
fig.savefig(OUT("latency_box.png"), dpi=150)
written = ["results.md", "latency_ecdf.png", "latency_box.png"]

if sweep_boards:
    fig, axes = plt.subplots(1, len(sweep_boards), figsize=(5.5 * len(sweep_boards), 4), squeeze=False)
    for ax, (name, f, r_mean, r_max, bound, c0_mean, c_fit, a_fit) in zip(axes[0], sweep_boards):
        fk = np.concatenate([[0.0], f]) / 1e3
        ff = np.linspace(f.min(), f.max(), 200)
        # line fit in interrupts per inference, drawn over the rate: R = a / (1 - f*c)
        ax.plot(ff / 1e3, a_fit / (1 - ff * c_fit / 1e6) / 1e3, c="0.5", lw=1,
                label=f"line fit: c = {c_fit:.2f} µs/interrupt + {(a_fit - c0_mean) / 1e3:.3f} ms offset")
        ax.plot(fk, np.concatenate([[c0_mean], r_mean]) / 1e3, "o", label="measured mean")
        ax.plot(f / 1e3, r_max / 1e3, "^", label="observed max")
        ax.plot(f / 1e3, bound / 1e3, "_", ms=14, mew=2, c="k", label="model bound (not a WCET)")
        ax.set_title(f"{name}: interrupt-rate sweep", fontsize=10)
        ax.set_xlabel("interrupt rate on the inference core (kHz)")
        ax.set_ylabel("inference latency (ms)")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT("latency_sweep.png"), dpi=150)
    written.append("latency_sweep.png")
print("wrote " + ", ".join(written))
