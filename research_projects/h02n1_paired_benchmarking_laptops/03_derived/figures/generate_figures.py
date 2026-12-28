"""generate_figures.py - the three figures of the H02N1 paper, redrawn from the raw folders and the two result files.

Figures (vector PDF with embedded fonts, plus a 300 dpi PNG; no title or caption inside a figure, as the venue asks). Every figure is exactly the width of the
text block of the venue template (372 TeX pt = 5.147 in), is saved WITHOUT cropping, and is meant to be placed at scale 1:1; all lettering is 8 to 9 pt; the
height stays under 5.6 in. The three figures are written together: they replace the old ones only when all three succeeded.
  fig_01_errors_by_layout_state   absolute error |e| of every valid A/A comparison, per layout and machine-state label, one panel per series
                                  (points are read from raw/ and raw_rep/ through the approved loader compute_metrics.py; the mean-error
                                  tick of each layout is the id mae_<layout>_<series> of the result file)
  fig_02_rho_intervals            rho = MAE_SEQ / MAE_DUET with its intervals: (a) both series and the three replication blocks,
                                  (b) per workload, (c) leave-one-session-out; every plotted number is an id of a result file
  fig_03_duet_pair_relation       the two sides of the DUET pairs of the valid A/A comparisons, each side centred on its own mean over the
                                  ten pairs of the comparison; kappa and its interval are ids of the result files

It computes no estimate that is printed or stored. Two things are done only as checks and are never drawn as numbers: the points of Fig. 1 are
compared with the result files (their count with n_aa_valid_<series>, their mean with mae_<layout>_<series>), and kappa recomputed from the
points of Fig. 3 is compared with kappa_duet_<series>; a difference stops the script. The two series are always in panels or rows of their own.

Needs matplotlib (see requirements.txt; install it in a virtual environment outside the repository). Run from the repository root:
    <venv>/bin/python research_projects/h02n1_paired_benchmarking_laptops/03_derived/figures/generate_figures.py
Test-only flags: --metrics FILE, --metrics-rep FILE, --raw DIR, --raw-rep DIR, --out DIR.
--only fig_02 (repeatable) redraws the named figures alone. The others are kept as they are on disk: their hashes must match figures_manifest.json, their
id reads and their plotting library stay as recorded there. Used when the machine has another matplotlib version than the one that drew the kept figures.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import hashlib
import json
import math
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
DERIVED = os.path.dirname(HERE)
TOPIC = os.path.dirname(DERIVED)
sys.path.insert(0, DERIVED)
import compute_metrics as CM  # noqa: E402  (the approved loader of the raw folders)

L = CM.L
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator  # noqa: E402

LAYOUTS = ("SEQ", "RMIT", "DUET")
FIGURES = ("fig_01", "fig_02", "fig_03")
WORKLOADS = L.WORKLOADS
USAGE = ("CÓ NGƯỜI", "NỀN BẬN", "YÊN", "KHÔNG RÕ")
USAGE_EN = {"YÊN": "quiet", "CÓ NGƯỜI": "user present", "NỀN BẬN": "background busy", "KHÔNG RÕ": "unclear"}
USAGE_MARK = {"CÓ NGƯỜI": "^", "NỀN BẬN": "o", "YÊN": "s", "KHÔNG RÕ": "x"}
LAYOUT_GREY = {"SEQ": "#4d4d4d", "RMIT": "#9a9a9a", "DUET": "#000000"}      # distinct in grey scale; the x position also names the layout
LAYOUT_COLOR = {"SEQ": "#0072B2", "RMIT": "#E69F00", "DUET": "#009E73"}
SERIES = (("mac", "main series"), ("rep", "replication"))
BLOCKS = ((1, "Block 1 (101-106)"), (2, "Block 2 (107-112)"), (3, "Block 3 (113-118)"))
BAR_GREY = "#b3b3b3"
W_IN = 372.0 / 72.27                          # 5.147 in: the text block of the venue template (372 TeX pt), the figures are placed at scale 1:1
PDF_META = {"Creator": None, "Producer": None, "CreationDate": None, "Title": None}
MAX_HEIGHT_IN = 5.6
PNG_META = {"Software": None}


class FigureError(Exception):
    pass


class Metrics:
    def __init__(self, main_path, rep_path):
        self.entries = {}
        for tag, path in (("metrics.json", main_path), ("metrics_replication.json", rep_path)):
            with open(path, "rb") as f:
                doc = json.loads(f.read().decode("utf-8"))
            self.entries[tag] = {e["id"]: e for e in doc["metrics"]}
        self.used = []
        self.fig = "?"

    def v(self, i, ser):
        tag = "metrics.json" if ser == "mac" else "metrics_replication.json"
        e = self.entries[tag].get(i)
        if e is None or e["value"] is None:
            raise FigureError("id %s is not in (or is null in) %s" % (i, tag))
        self.used.append({"figure": self.fig, "id": i, "file": tag})
        return e["value"]


def setup_style():
    plt.rcParams.update({
        "pdf.fonttype": 42, "ps.fonttype": 42, "font.family": "DejaVu Sans", "font.size": 8, "axes.labelsize": 8, "xtick.labelsize": 8,
        "ytick.labelsize": 8, "legend.fontsize": 8, "axes.linewidth": 0.8, "lines.linewidth": 1.0, "xtick.major.width": 0.8,
        "ytick.major.width": 0.8, "savefig.dpi": 300, "figure.dpi": 150, "axes.spines.top": False, "axes.spines.right": False,
        "legend.frameon": False, "axes.unicode_minus": True, "text.color": "black", "axes.labelcolor": "black",
        "xtick.color": "black", "ytick.color": "black"})


# ---------------------------------------------------------------------------------------------------- raw points
def load_points(raw_dir):
    """Valid A/A comparisons of a raw folder, through the approved loader: |e| per layout, machine-state label, workload, session,
    and the DUET pairs that the main analysis used (the first ten that started within the skew limit)."""
    names = sorted(n for n in os.listdir(raw_dir) if CM.SESS_RE.fullmatch(n))
    pts = []
    for n in names:
        m = CM.SESS_RE.fullmatch(n)
        if m.group(1) != "mac":
            continue
        sess = CM.load_session(os.path.join(raw_dir, n))
        for t in CM.build_triples(sess):
            if t["kind"] != "aa" or not t["valid"]:
                continue
            pairs = CM._used_pairs(t)
            lnA = [math.log(p["A"]["wall_ns"]) for p in pairs]
            lnB = [math.log(p["B"]["wall_ns"]) for p in pairs]
            pts.append({"session": sess["k"], "workload": t["workload"], "usage": t["usage"], "abs_e": {lay: abs(t["e"][lay]) for lay in LAYOUTS},
                        "lnA": lnA, "lnB": lnB})
    return names, pts


def raw_manifest(raw_dir, names):
    out = []
    for n in names:
        p = os.path.join(raw_dir, n, "SHA256SUMS.txt")
        with open(p, "rb") as f:
            out.append({"folder": n, "sha256sums_sha256": hashlib.sha256(f.read()).hexdigest()})
    return out


def check_points(M, ser, pts):
    n = M.v("n_aa_valid_%s" % ser, ser)
    if len(pts) != n:
        raise FigureError("%s: %d points read from the raw folders, the result file says n_aa_valid = %s" % (ser, len(pts), n))
    for lay in LAYOUTS:
        mean = math.fsum(p["abs_e"][lay] for p in pts) / len(pts)
        ref = M.v("mae_%s_%s" % (lay.lower(), ser), ser)
        if abs(mean - ref) > 1e-12 * max(1.0, abs(ref)):
            raise FigureError("%s %s: mean |e| of the points %r differs from mae_ %r" % (ser, lay, mean, ref))


def var1(v):
    m = math.fsum(v) / len(v)
    return math.fsum((x - m) ** 2 for x in v) / (len(v) - 1)


def check_kappa(M, ser, pts):
    num = den = 0.0
    for p in pts:
        d = [b - a for a, b in zip(p["lnA"], p["lnB"])]
        num += var1(d)
        den += var1(p["lnA"]) + var1(p["lnB"])
    ref = M.v("kappa_duet_%s" % ser, ser)
    if abs(num / den - ref) > 1e-9 * max(1.0, abs(ref)):
        raise FigureError("%s: kappa from the plotted pairs %r differs from kappa_duet %r" % (ser, num / den, ref))


# ---------------------------------------------------------------------------------------------------- drawing helpers
def log_axis_ticks(ax, axis, ticks, fmt="%g"):
    f = FixedLocator(ticks)
    fm = FuncFormatter(lambda x, _p: fmt % x)
    if axis == "x":
        ax.set_xscale("log")
        ax.xaxis.set_major_locator(f)
        ax.xaxis.set_major_formatter(fm)
        ax.xaxis.set_minor_locator(NullLocator())
    else:
        ax.set_yscale("log")
        ax.yaxis.set_major_locator(f)
        ax.yaxis.set_major_formatter(fm)
        ax.yaxis.set_minor_locator(NullLocator())


def panel_letter(ax, text):
    ax.text(-0.02, 1.02, text, transform=ax.transAxes, fontsize=9, fontweight="bold", va="bottom", ha="right")


def interval_bars(ax, y, lo97, hi97, lo94, hi94, marker, filled, horizontal=True, color="black", ms=5.5):
    """97.5% interval as a thick bar, 94% interval as a thin line with end caps, estimate as a marker (hollow when not filled)."""
    face = color if filled else "white"
    if horizontal:
        ax.plot([lo97, hi97], [y, y], color=BAR_GREY, lw=5.0, solid_capstyle="butt", zorder=2)
        if lo94 is not None:
            ax.plot([lo94, hi94], [y, y], color=color, lw=1.2, zorder=3)
            for e in (lo94, hi94):
                ax.plot([e, e], [y - 0.14, y + 0.14], color=color, lw=1.2, zorder=3)
    else:
        ax.plot([y, y], [lo97, hi97], color=BAR_GREY, lw=5.0, solid_capstyle="butt", zorder=2)
    return face


def save(fig, out_dir, name):
    """no bbox_inches: the file has exactly the size the figure was made with"""
    w, h = fig.get_size_inches()
    if abs(w - W_IN) > 1e-9 or h > MAX_HEIGHT_IN:
        raise FigureError("%s: figure size %.3f x %.3f in is outside the plan (width %.3f, height at most %.1f)" % (name, w, h, W_IN, MAX_HEIGHT_IN))
    paths = []
    for ext, meta in (("pdf", PDF_META), ("png", PNG_META)):
        p = os.path.join(out_dir, "%s.%s" % (name, ext))
        fig.savefig(p, format=ext, metadata=meta)
        paths.append(p)
    plt.close(fig)
    return paths


# ---------------------------------------------------------------------------------------------------- Fig. 1
def fig1(M, data, out_dir):
    M.fig = "fig_01"
    fig, axes = plt.subplots(1, 2, figsize=(W_IN, 3.3), sharey=True, layout="constrained")
    lo = min(p["abs_e"][lay] for ser in data for p in data[ser] for lay in LAYOUTS)
    hi = max(p["abs_e"][lay] for ser in data for p in data[ser] for lay in LAYOUTS)
    if lo <= 0:
        raise FigureError("an absolute error is zero: not drawable on a log axis")
    for ax, (ser, name), letter in zip(axes, SERIES, ("(a)", "(b)")):
        pts = data[ser]
        for i, lay in enumerate(LAYOUTS):
            order = sorted(range(len(pts)), key=lambda j: (pts[j]["session"], pts[j]["workload"], j))
            for rank, j in enumerate(order):
                p = pts[j]
                off = ((rank * 0.6180339887498949) % 1.0 - 0.5) * 0.56            # deterministic spread, no random numbers
                ax.scatter([i + off], [p["abs_e"][lay]], s=9, marker=USAGE_MARK[p["usage"]], facecolor=LAYOUT_COLOR[lay] if p["usage"] != "KHÔNG RÕ" else "none",
                           edgecolor="black", linewidths=0.4, alpha=0.8, zorder=2)
            mae = M.v("mae_%s_%s" % (lay.lower(), ser), ser)
            ax.hlines(mae, i - 0.36, i + 0.36, color="black", lw=2.4, zorder=3)
        ax.set_yscale("log")
        ax.set_xticks(range(3))
        ax.set_xticklabels(LAYOUTS)
        ax.set_xlim(-0.6, 2.6)
        ax.set_xlabel("%s, n = %d" % (name, len(pts)))
        panel_letter(ax, letter)
    axes[0].set_ylabel("|e| of one A/A comparison (ln units)")
    axes[0].set_ylim(lo / 1.6, hi * 1.6)
    handles = [Line2D([], [], color="black", lw=2.4, label="mean of |e| (the MAE)")]
    for u in USAGE:
        if any(p["usage"] == u for ser in data for p in data[ser]):
            handles.append(Line2D([], [], marker=USAGE_MARK[u], ls="", markerfacecolor="#9a9a9a", markeredgecolor="black", markersize=5, label=USAGE_EN[u]))
    fig.legend(handles=handles, loc="outside lower center", ncol=len(handles), handlelength=1.4, columnspacing=1.0, handletextpad=0.4)
    return save(fig, out_dir, "fig_01_errors_by_layout_state")


# ---------------------------------------------------------------------------------------------------- Fig. 2
def fig2(M, out_dir):
    M.fig = "fig_02"
    fig = plt.figure(figsize=(W_IN, 5.3), layout="constrained")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 0.95], width_ratios=[1.0, 1.0])
    axa, axb, axc = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, :])
    # (a) the series and the three replication blocks
    rows = [("Main series", "mac", None, True, "o"), ("Replication", "rep", None, False, "D")] + [(n, "rep", b, False, "D") for b, n in BLOCKS]
    for k, (name, ser, blk, filled, mk) in enumerate(rows):
        y = len(rows) - 1 - k
        if blk is None:
            r = M.v("rho_seq_duet_%s" % ser, ser)
            a97 = (M.v("rho_seq_duet_adv_lo_%s" % ser, ser), M.v("rho_seq_duet_adv_hi_%s" % ser, ser))
            a94 = (M.v("rho_seq_duet_eq_lo_%s" % ser, ser), M.v("rho_seq_duet_eq_hi_%s" % ser, ser))
        else:
            r = M.v("rep_block_%d_rho" % blk, ser)
            a97 = (M.v("rep_block_%d_rho_adv_lo" % blk, ser), M.v("rep_block_%d_rho_adv_hi" % blk, ser))
            a94 = (M.v("rep_block_%d_rho_eq_lo" % blk, ser), M.v("rep_block_%d_rho_eq_hi" % blk, ser))
        face = interval_bars(axa, y, a97[0], a97[1], a94[0], a94[1], mk, filled, color="black")
        axa.plot([r], [y], marker=mk, ms=6, markerfacecolor=face, markeredgecolor="black", markeredgewidth=1.0, ls="", zorder=4)
    axa.axvline(1.0, color="#555555", lw=0.8, ls="--", zorder=1)
    axa.axvline(1.5, color="#555555", lw=0.8, ls=":", zorder=1)
    axa.set_yticks(range(len(rows)))
    axa.set_yticklabels([r[0] for r in rows][::-1])
    axa.set_ylim(-0.6, len(rows) - 0.4)
    log_axis_ticks(axa, "x", [1, 1.5, 2, 3, 5, 8], "%g")
    axa.set_xlabel(r"$\rho$ = MAE of SEQ / MAE of DUET")
    panel_letter(axa, "(a)")
    # (b) per workload
    for i, w in enumerate(WORKLOADS):
        for ser, off, filled, mk in (("mac", 0.17, True, "o"), ("rep", -0.17, False, "D")):
            y = len(WORKLOADS) - 1 - i + off
            r = M.v("rho_workload_%s_%s" % (w, ser), ser)
            lo, hi = M.v("rho_workload_%s_d95_lo_%s" % (w, ser), ser), M.v("rho_workload_%s_d95_hi_%s" % (w, ser), ser)
            axb.plot([lo, hi], [y, y], color="black", lw=1.4, zorder=2)
            axb.plot([r], [y], marker=mk, ms=5, markerfacecolor="black" if filled else "white", markeredgecolor="black", markeredgewidth=1.0, ls="", zorder=3)
    axb.axvline(1.0, color="#555555", lw=0.8, ls="--", zorder=1)
    axb.set_yticks(range(len(WORKLOADS)))
    axb.set_yticklabels(WORKLOADS[::-1], fontfamily="DejaVu Sans Mono", fontsize=8)
    axb.set_ylim(-0.6, len(WORKLOADS) - 0.4)
    log_axis_ticks(axb, "x", [0.5, 1, 5, 50], "%g")
    axb.set_xlabel(r"$\rho$, 95% nominal interval")
    panel_letter(axb, "(b)")
    # (c) leave one session out
    x_of, labels, groups = {}, {}, []
    pos = 0
    for ser, ks in (("mac", list(range(1, 7))), ("rep", list(range(101, 119)))):
        start = pos
        for k in ks:
            x_of[(ser, k)] = pos
            pos += 1
        groups.append((ser, start, pos - 1))
        pos += 1.5
    for ser, ks in (("mac", range(1, 7)), ("rep", range(101, 119))):
        for k in ks:
            key = ("%02d" % k) if ser == "mac" else ("%d" % k)
            r = M.v("s4_rho_without_session_%s_%s" % (key, ser), ser)
            lo = M.v("s4_rho_without_session_%s_adv_lo_%s" % (key, ser), ser)
            hi = M.v("s4_rho_without_session_%s_adv_hi_%s" % (key, ser), ser)
            x = x_of[(ser, k)]
            axc.plot([x, x], [lo, hi], color=BAR_GREY, lw=4.0, solid_capstyle="butt", zorder=2)
            axc.plot([x], [r], marker="o" if ser == "mac" else "D", ms=4.5, markerfacecolor="black" if ser == "mac" else "white", markeredgecolor="black", markeredgewidth=1.0, ls="", zorder=3)
    for ser, a, b in groups:
        full = M.v("rho_seq_duet_%s" % ser, ser)
        axc.hlines(full, a - 0.45, b + 0.45, color="#555555", lw=1.0, ls="-", zorder=1)
    axc.axhline(1.0, color="#555555", lw=0.8, ls="--", zorder=1)
    # thin dashed line in the middle of the gap between the last session of the main series and the first of the replication
    axc.axvline((groups[0][2] + groups[1][1]) / 2.0, color="#555555", lw=0.6, ls=(0, (4, 3)), zorder=1)
    axc.set_xticks([x_of[key] for key in sorted(x_of, key=lambda q: x_of[q])])
    axc.set_xticklabels([str(key[1]) for key in sorted(x_of, key=lambda q: x_of[q])], rotation=90, fontsize=8)
    log_axis_ticks(axc, "y", [1, 1.5, 2, 3, 5, 8], "%g")
    axc.set_ylabel(r"$\rho$ without one session")
    axc.set_xlabel("Session left out (main series 1-6, replication 101-118)")
    axc.set_xlim(-0.8, pos - 1.5 + 0.2)
    panel_letter(axc, "(c)")
    h1 = [Line2D([], [], color=BAR_GREY, lw=5.0, label="97.5% interval (ADV/REV)"),
          Line2D([], [], color="black", lw=1.2, marker="|", markersize=7, label="94% interval (EQ)"),
          Line2D([], [], color="#555555", lw=0.8, ls="--", label=r"$\rho$ = 1"),
          Line2D([], [], color="#555555", lw=0.8, ls=":", label=r"$\rho$ = 1.5")]
    h2 = [Line2D([], [], ls="", marker="o", markerfacecolor="black", markeredgecolor="black", ms=5, label="main series"),
          Line2D([], [], ls="", marker="D", markerfacecolor="white", markeredgecolor="black", ms=5, label="replication, blocks"),
          Line2D([], [], color="#555555", lw=1.0, label=r"$\rho$ of the whole series (c)")]
    fig.legend(handles=h1 + h2, loc="outside lower center", ncol=3, handlelength=1.6, columnspacing=1.0, handletextpad=0.4)
    return save(fig, out_dir, "fig_02_rho_intervals")


# ---------------------------------------------------------------------------------------------------- Fig. 3
def fig3(M, data, out_dir):
    M.fig = "fig_03"
    from matplotlib.ticker import MultipleLocator
    fig, axes = plt.subplots(1, 2, figsize=(W_IN, 2.55), sharex=True, sharey=True, layout="constrained")
    centred = {}
    for ser, _name in SERIES:
        xs, ys = [], []
        for p in data[ser]:
            ma, mb = math.fsum(p["lnA"]) / len(p["lnA"]), math.fsum(p["lnB"]) / len(p["lnB"])
            xs += [a - ma for a in p["lnA"]]
            ys += [b - mb for b in p["lnB"]]
        centred[ser] = (xs, ys)
    lim = 1.05 * max(max(abs(v) for v in vs) for ser in centred for vs in centred[ser])          # one limit for both panels: the larger series sets it
    for ax, (ser, name), letter in zip(axes, SERIES, ("(a)", "(b)")):
        xs, ys = centred[ser]
        ax.scatter(xs, ys, s=3, marker="o", facecolor="#666666", edgecolor="none", alpha=0.35, rasterized=True, zorder=2)
        ax.plot([-lim, lim], [-lim, lim], color="black", lw=0.9, ls="--", zorder=3)
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.xaxis.set_major_locator(MultipleLocator(0.1))
        ax.yaxis.set_major_locator(MultipleLocator(0.1))
        ax.set_aspect("equal", adjustable="box")
        k = M.v("kappa_duet_%s" % ser, ser)
        klo, khi = M.v("kappa_duet_d95_lo_%s" % ser, ser), M.v("kappa_duet_d95_hi_%s" % ser, ser)
        ax.text(0.04, 0.96, r"$\kappa$ = %.2f [%.2f, %.2f]" % (k, klo, khi), transform=ax.transAxes, va="top", ha="left", fontsize=8,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5, "alpha": 0.85})
        ax.set_xlabel("side A, centred (%s)" % name)
        if letter == "(a)":
            ax.set_ylabel("side B, centred (ln wall time)")
        panel_letter(ax, letter)
    return save(fig, out_dir, "fig_03_duet_pair_relation")


def sha256_file(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def kept_figures(out_dir, drawn, raw_main, raw_rep):
    """What the existing manifest says about the figures that are not redrawn; refuses if a kept file or a raw folder has changed."""
    path = os.path.join(out_dir, "figures_manifest.json")
    if not os.path.exists(path):
        raise FigureError("--only needs an existing figures_manifest.json in %s" % out_dir)
    with open(path, "rb") as f:
        doc = json.loads(f.read().decode("utf-8"))
    if doc["raw_folders_main"] != raw_main or doc["raw_folders_replication"] != raw_rep:
        raise FigureError("--only: the raw folders differ from those of the kept figures")
    kept = [f for f in FIGURES if f not in drawn]
    outputs = {o["file"]: o["sha256"] for o in doc["outputs"] if o["file"][:6] in kept}
    if len(outputs) != 2 * len(kept):
        raise FigureError("--only: the manifest does not list a PDF and a PNG for every kept figure")
    for name, h in outputs.items():
        if sha256_file(os.path.join(out_dir, name)) != h:
            raise FigureError("--only: kept file %s differs from figures_manifest.json" % name)
    prog = doc.get("graphics_program_by_figure") or {f: doc["graphics_program"].split(" (")[0] for f in FIGURES}
    return {"outputs": outputs, "by_figure": {f: prog[f] for f in kept}, "ids_read": [u for u in doc["ids_read"] if u["figure"] in kept]}


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--metrics", default=os.path.join(DERIVED, "metrics.json"))
    ap.add_argument("--metrics-rep", default=os.path.join(DERIVED, "metrics_replication.json"))
    ap.add_argument("--raw", default=os.path.join(TOPIC, "02_experiments", "raw"))
    ap.add_argument("--raw-rep", default=os.path.join(TOPIC, "02_experiments", "raw_rep"))
    ap.add_argument("--out", default=HERE)
    ap.add_argument("--only", action="append", choices=FIGURES, default=None)
    args = ap.parse_args(argv)
    drawn = [f for f in FIGURES if args.only is None or f in args.only]
    setup_style()
    M = Metrics(args.metrics, args.metrics_rep)
    try:
        names_main, pts_main = load_points(args.raw)
        names_rep, pts_rep = load_points(args.raw_rep)
        data = {"mac": pts_main, "rep": pts_rep}
        M.fig = "checks"
        for ser in ("mac", "rep"):
            check_points(M, ser, data[ser])
            check_kappa(M, ser, data[ser])
        os.makedirs(args.out, exist_ok=True)
        tmp = os.path.join(args.out, ".figures_tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        try:
            draw = {"fig_01": lambda: fig1(M, data, tmp), "fig_02": lambda: fig2(M, tmp), "fig_03": lambda: fig3(M, data, tmp)}
            old = None
            if len(drawn) < len(FIGURES):
                old = kept_figures(args.out, drawn, raw_manifest(args.raw, names_main), raw_manifest(args.raw_rep, names_rep))
            made = [p for f in drawn for p in draw[f]()]
        except Exception:
            shutil.rmtree(tmp, ignore_errors=True)       # a failed figure leaves the committed ones untouched
            raise
        files = []
        for p in made:
            dst = os.path.join(args.out, os.path.basename(p))
            os.replace(p, dst)
            files.append(dst)
        shutil.rmtree(tmp, ignore_errors=True)
    except FigureError as e:
        print("FIGURES REFUSED: %s" % e)
        return 2
    here = "matplotlib %s" % matplotlib.__version__
    by_fig = {f: here for f in drawn}
    used, outputs = list(M.used), {os.path.basename(p): sha256_file(p) for p in files}
    if old is not None:
        by_fig.update(old["by_figure"])
        outputs.update(old["outputs"])
        used += old["ids_read"]
    used.sort(key=lambda u: (["checks"] + list(FIGURES)).index(u["figure"]))        # stable: the reads of one figure stay in order
    versions = [(v, [f for f in FIGURES if by_fig[f] == v]) for v in dict.fromkeys(by_fig[f] for f in FIGURES)]
    program = versions[0][0] if len(versions) == 1 else "; ".join("%s for %s" % (v, ", ".join(fs)) for v, fs in versions)
    manifest = {"_note": "ids read from the result files for each figure, the raw folders read through compute_metrics.py, and the plotting library",
                "graphics_program": "%s (Agg backend), fonts embedded as TrueType (pdf.fonttype 42)" % program,
                "graphics_program_by_figure": {f: by_fig[f] for f in FIGURES},
                "raw_folders_main": raw_manifest(args.raw, names_main), "raw_folders_replication": raw_manifest(args.raw_rep, names_rep),
                "ids_read": used, "outputs": [{"file": n, "sha256": outputs[n]} for n in sorted(outputs)]}
    L.write_text_lf(os.path.join(args.out, "figures_manifest.json"), json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")
    print("FIGURES OK: %d files; points read: main %d, replication %d A/A comparisons; %d id reads%s" % (
        len(files), len(pts_main), len(pts_rep), len(M.used), "" if old is None else " (only %s redrawn; the manifest holds %d reads)" % (", ".join(drawn), len(used))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
