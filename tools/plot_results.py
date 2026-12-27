"""
plot_results.py - draws the graphs from the CSV lines in the Keil output.
Used by check_results.py.
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
Q16_LSB = 1 / 65536

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "xtick.color": INK2, "ytick.color": INK2, "font.size": 10,
    "legend.frameon": False, "lines.linewidth": 2,
})


def load_keil(paths):
    stats, sc, it, perf = {}, [], [], []
    for path in paths:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                p = line.strip().split(",")
                if not p or p[0] != "CSV":
                    continue
                if p[1] == "STAT":
                    stats[p[2]] = (int(p[3]), float(p[4]), float(p[5]))
                elif p[1] == "SC":
                    sc.append((int(p[2]), float(p[3]), float(p[4])))
                elif p[1] == "ITER":
                    it.append((int(p[2]), float(p[3]), int(p[4])))
                elif p[1] == "PERF":
                    perf.append((p[2], p[3], int(p[4])))
    if not (stats or perf):
        sys.exit(f"No CSV lines found in {paths}")
    return {"stats": stats, "sc": sc, "iter": it, "perf": perf}


def chart_sincos(d, out):
    deg = [r[0] for r in d["sc"]]
    es = [r[1] / 1e-5 for r in d["sc"]]
    ec = [r[2] / 1e-5 for r in d["sc"]]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.plot(deg, es, color=BLUE, linewidth=1.2, label="sin")
    ax.plot(deg, ec, color=ORANGE, linewidth=1.2, label="cos")
    ax.axhline(0, color=INK2, linewidth=0.8)
    ax.set_title("sin / cos error across four full turns")
    ax.set_xlabel("Angle (degrees)")
    ax.set_ylabel("Error (x 1e-5)")
    ax.set_xticks(range(-360, 361, 90))
    ax.legend(loc="upper right", ncol=2)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def chart_iterations(d, out):
    n = [r[0] for r in d["iter"]]
    err = [r[1] for r in d["iter"]]
    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.semilogy(n, err, color=BLUE, marker="o", markersize=6,
                markeredgecolor=SURFACE, markeredgewidth=1.5)
    ax.axhline(Q16_LSB, color=INK2, linewidth=1, linestyle="--")
    ax.text(n[0], Q16_LSB * 1.25, "Q16.16 resolution (1 LSB)", color=INK2, fontsize=8)
    ax.annotate(f"{err[-1]:.1e}", (n[-1], err[-1]), textcoords="offset points",
                xytext=(0, 8), ha="center", color=INK, fontsize=8)
    ax.annotate(f"{err[0]:.3f}", (n[0], err[0]), textcoords="offset points",
                xytext=(8, 0), va="center", color=INK, fontsize=8)
    ax.set_title("Max sin/cos error vs number of iterations")
    ax.set_xlabel("Iterations")
    ax.set_ylabel("Max error (log scale)")
    ax.set_xticks(n)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def chart_cycles(d, out):
    rows = [r for r in d["iter"] if len(r) > 2]
    if not rows:
        return False
    n = [r[0] for r in rows]
    cyc = [r[2] for r in rows]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.plot(n, cyc, color=BLUE, marker="o", markersize=6,
            markeredgecolor=SURFACE, markeredgewidth=1.5)
    for x, y in ((n[0], cyc[0]), (n[-1], cyc[-1])):
        ax.annotate(str(y), (x, y), textcoords="offset points", xytext=(0, 8),
                    ha="center", color=INK, fontsize=8)
    ax.set_ylim(0, max(cyc) * 1.15)
    ax.set_title("cordic_core cycles vs number of iterations")
    ax.set_xlabel("Iterations")
    ax.set_ylabel("Cycles")
    ax.set_xticks(n)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return True


def chart_summary(d, out):
    order = ("sin", "cos", "tan", "atan2", "magnitude", "mul", "div")
    names = [k for k in order if k in d["stats"]]
    mx = [d["stats"][k][1] / 1e-5 for k in names]
    mean = [d["stats"][k][2] / 1e-5 for k in names]
    y = range(len(names))
    h = 0.38
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.barh([i - h / 2 for i in y], mx, height=h - 0.04, color=BLUE, label="max")
    ax.barh([i + h / 2 for i in y], mean, height=h - 0.04, color=ORANGE, label="mean")
    for i, v in zip(y, mx):
        ax.text(v + 0.4, i - h / 2, f"{v:.1f}", va="center", color=INK, fontsize=8)
    ax.set_yticks(list(y))
    ax.set_yticklabels(names)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(mx) * 1.15)
    ax.set_title("Error per function")
    ax.set_xlabel("Error (x 1e-5)")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def chart_perf(d, out):
    rows = [(f, c) for f, impl, c in d.get("perf", []) if impl == "CORDIC"]
    if not rows:
        return False
    names = [r[0] for r in rows]
    cyc = [r[1] for r in rows]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.barh(names, cyc, color=BLUE, height=0.6)
    for i, c in enumerate(cyc):
        ax.text(c + 12, i, str(c), va="center", color=INK, fontsize=8)
    ax.invert_yaxis()
    ax.set_axisbelow(True)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(cyc) * 1.12)
    ax.set_title("Average cycles per call")
    ax.set_xlabel("Cycles (Cortex-M4, 64 inputs each)")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return True
