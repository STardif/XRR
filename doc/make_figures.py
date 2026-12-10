"""
Figures of the XRR macros manual (doc/figures/*.pdf for LaTeX, *.svg for the HTML/PDF build).

    python doc/make_figures.py [archive folder]

The data figures read the ihma726 run (September 2025, the procedure before these macros);
default archive folder: temp/Archive. Without it, only the schematics are drawn.
"""

import glob
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figures")
ARCHIVE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "temp", "Archive")

# reference categorical palette, fixed order
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
INK, INK2, GRID, FILL = "#1f1f1f", "#6b6b6b", "#e3e3e3", "#f2f2f2"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": INK2,
    "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "lines.linewidth": 1.6,
    "legend.frameon": False, "svg.fonttype": "none", "pdf.fonttype": 42,
})


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    for ext in ("pdf", "svg"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), bbox_inches="tight")
    plt.close(fig)
    print("written", name)


def box(ax, x, y, w, h, text, colour=BLUE, face="white", size=8.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                linewidth=1.2, edgecolor=colour, facecolor=face))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color=INK)


def arrow(ax, p, q, colour=INK2):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=10, color=colour, linewidth=1.1))


# ---------------------------------------------------------------------------
# Schematics
# ---------------------------------------------------------------------------

def workflow():
    fig, ax = plt.subplots(figsize=(7.6, 3.0))
    ax.set_xlim(0, 10); ax.set_ylim(0, 4); ax.axis("off")
    steps = [
        (0.1, 2.6, "users fill one\nsheet per stack\n(.xlsx / .csv)"),
        (2.1, 2.6, "mounting:\nloader (km)\nof each stack"),
        (4.1, 2.6, "loader file\n(once: vypi from\nsurvey_loaders)"),
        (6.1, 2.6, "run_sheet(...,\ndry_run=True):\nchecks + plan"),
        (8.1, 2.6, "check_column_\nheight\n(optional)"),
    ]
    for x, y, t in steps:
        box(ax, x, y, 1.8, 1.2, t, size=7.5)
    for i in range(len(steps) - 1):
        arrow(ax, (steps[i][0] + 1.8, 3.2), (steps[i + 1][0], 3.2))
    box(ax, 3.1, 0.3, 3.8, 1.5, "run_sheet(stacks)\nper sample: go to the estimate, align,\nsave <name>_dial, measure", colour=ORANGE, size=7.5)
    box(ax, 7.6, 0.3, 2.3, 1.5, "CSV run log\n+ data per sample\n(alignment,\nmeasurement)", colour=AQUA, size=7.5)
    arrow(ax, (9.0, 2.6), (6.0, 1.8))
    arrow(ax, (6.9, 1.05), (7.6, 1.05))
    ax.text(0.1, 1.05, "rerun failed\nsamples:\nonly=[...]", fontsize=7.5, color=INK2, va="center")
    arrow(ax, (1.6, 1.05), (3.1, 1.05))
    save(fig, "workflow")


def km_layout():
    def dial(n):
        return 76.35 - (n - 1) * 30.1 if n <= 6 else 91.4 - (n - 7) * 30.1
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    ax.grid(False)
    for n in range(1, 14):
        user = 100 - dial(n)
        row1 = n <= 6
        y0 = 0.6 if row1 else -1.6
        ax.add_patch(Rectangle((user - 5, y0), 10, 1.0, facecolor=BLUE if row1 else ORANGE,
                               edgecolor="white", alpha=0.9))
        ax.text(user, y0 + 0.5, str(n), ha="center", va="center", color="white", fontsize=9, weight="bold")
        ax.text(user, y0 - 0.25 if row1 else y0 + 1.25, f"{user:.2f}", ha="center",
                va="top" if row1 else "bottom", fontsize=7, color=INK2)
    ax.set_xlim(205, -12)  # wall (high user vypi) on the left, door on the right
    ax.set_ylim(-2.6, 2.6)
    ax.set_yticks([1.1, -1.1], ["row 1: km 1-6\nfar end vxpi +10", "row 2: km 7-13\nfar end vxpi -10"])
    ax.set_xlabel("vypi, user position (mm) = 100 - km dial")
    ax.text(203, 2.3, "wall", ha="left", va="top", color=INK2)
    ax.text(-10, 2.3, "door", ha="right", va="top", color=INK2)
    ax.annotate("", xy=(-1, -2.4), xytext=(-1, 2.0),
                arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1))
    ax.text(-2.5, -0.1, "X-ray\nbeam", fontsize=7.5, color=INK2, ha="left", va="center")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_title("Kinematic mounts seen from above (km table, before measuring vypi)", fontsize=9, loc="left")
    ax.text(204, -2.5, "Loader widths drawn schematically (10 mm); vypi user = 100 - dial as in 2025.",
            fontsize=7, color=INK2, va="bottom")
    save(fig, "km_layout")


def column():
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.2, 3.6), gridspec_kw={"width_ratios": [1.1, 1]})
    for a in (ax, bx):
        a.grid(False); a.axis("off")
    # left: side view of a stack (sample frame, slot 1 at the bottom)
    ax.set_xlim(-1, 9); ax.set_ylim(-1.0, 6.6)
    t = 1.55
    for i in range(3):
        y = i * t
        for k, c in enumerate((BLUE, AQUA)):
            ax.add_patch(Rectangle((1, y + k * t / 2), 4, t / 2, facecolor=c, alpha=0.35, edgecolor=INK2, lw=0.6))
        ax.plot([1, 5], [y + t / 2, y + t / 2], color=ORANGE, lw=1.6)
        ax.text(5.2, y + t / 2, f"slot {i + 1} interface", va="center", fontsize=7.5, color=INK)
    ax.add_patch(Rectangle((0.6, -0.5), 4.8, 0.5, facecolor=FILL, edgecolor=INK2, lw=0.6))
    ax.text(3, -0.25, "loader", ha="center", va="center", fontsize=7.5, color=INK2)
    ax.plot([0.2, 1.0], [0, 0], color=INK, lw=1)
    ax.text(0.15, 0.0, "bottom\n(loader file vzpi)", ha="right", va="center", fontsize=7)
    ax.annotate("", xy=(0.6, t / 2), xytext=(0.6, 0), arrowprops=dict(arrowstyle="<->", color=INK2, lw=0.8))
    ax.text(0.5, t / 4, "t1/2", ha="right", va="center", fontsize=7, color=INK2)
    ax.annotate("", xy=(7.8, 4.4), xytext=(7.8, 0.6), arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1))
    ax.text(8.0, 2.5, "higher slots:\nvzpi decreases\n(direction -1)", fontsize=7, color=INK2, va="center")
    ax.set_title("Side view of a stack", fontsize=9, loc="left")
    # right: vxpi along the beam, loaders head to head
    bx.set_xlim(-12.5, 12.5); bx.set_ylim(-2, 4.2)
    bx.plot([-12, 12], [0, 0], color=INK2, lw=0.8, ls="--")
    bx.text(-12, 0.15, "beam", ha="left", fontsize=7, color=INK2)
    for side, c, L in ((1, BLUE, 4), (-1, ORANGE, 6)):
        far = 10 * side
        near = far - side * L
        x0 = min(far, near)
        bx.add_patch(Rectangle((x0, -0.4), L, 0.8, facecolor=c, alpha=0.4, edgecolor=INK2, lw=0.6))
        centre = far - side * L / 2
        bx.plot([centre], [0], marker="o", color=c, ms=5)
        bx.text(centre, 0.7, f"centre\n{centre:+.0f}", ha="center", fontsize=7)
        bx.plot([far, far], [-1.0, 1.0], color=INK, lw=1)
        bx.text(far, -1.3, f"far end {far:+d}", ha="center", fontsize=7)
        bx.text(far - side * L / 2, 2.0, f"row {1 if side > 0 else 2}, L = {L} mm",
                ha="center", fontsize=7.5, color=INK)
    bx.plot([0, 0], [-0.8, 0.8], color=INK2, lw=0.8)
    bx.text(0, -1.3, "vxpi 0", ha="center", fontsize=7, color=INK2)
    bx.text(-12.3, 3.6, "centre = ±(10 - L/2)", fontsize=8, color=INK)
    bx.set_title("Along the beam (vxpi, mm)", fontsize=9, loc="left")
    save(fig, "geometry")


def vxpi_principle():
    """
    (a) the sample centre (cross, illuminated by the beam) is a distance d from the bg1
    rotation axis (circles, the same point for both angles): tilting by -delta and +delta moves
    the centre down and up, and the two vzpi alignments differ by about 2 d delta.
    (b) after vxpi is moved by d, the centre is on the axis: no height change with bg1.
    """
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 2.7))
    delta = 12        # deg, exaggerated
    d = 2.0           # distance from the rotation axis to the sample centre
    half = 4.0        # half length of the sample
    for ax, offset, title in ((axes[0], d, "(a) before: centre d from the rotation axis"),
                              (axes[1], 0.0, "(b) after the vxpi correction")):
        ax.grid(False); ax.axis("off"); ax.set_aspect("equal")
        ax.set_xlim(-5.2, 7.0); ax.set_ylim(-2.3, 2.3)
        ax.plot([-5.2, 7.0], [0, 0], color=INK2, lw=0.8, ls="--")
        ax.text(-5.1, 0.12, "beam", fontsize=7, color=INK2)
        for ang, colour, label in ((-delta, BLUE, "bg1 = -δ"), (delta, ORANGE, "bg1 = +δ")):
            a = np.deg2rad(ang)
            along = np.array([offset - half, offset + half])  # sample, measured from the axis
            ax.plot(along * np.cos(a), along * np.sin(a), color=colour, lw=2, label=label)
            ax.plot([offset * np.cos(a)], [offset * np.sin(a)], marker="x", color=colour,
                    ms=7, mew=1.8, ls="none")
        # rotation axis: the same point for both angles (overlapping circles)
        ax.plot([0], [0], marker="o", ms=10, mfc="none", mec=BLUE, mew=1.6, ls="none")
        ax.plot([0], [0], marker="o", ms=6, mfc="none", mec=ORANGE, mew=1.6, ls="none")
        ax.set_title(title, fontsize=8.5, loc="left")
    ax = axes[0]
    a = np.deg2rad(delta)
    ax.annotate("", xy=(d * np.cos(a) + 0.5, d * np.sin(a)), xytext=(d * np.cos(a) + 0.5, -d * np.sin(a)),
                arrowprops=dict(arrowstyle="<->", color=INK, lw=0.8))
    ax.text(d * np.cos(a) + 0.7, -0.15, "Δvzpi ≈ 2·d·δ", fontsize=8)
    ax.annotate("", xy=(d, -1.45), xytext=(0, -1.45), arrowprops=dict(arrowstyle="<->", color=INK, lw=0.8))
    ax.text(d / 2, -1.95, "d = vxpi offset", ha="center", fontsize=8)
    ax.annotate("rotation axis", xy=(-0.15, -0.15), xytext=(-1.4, -1.3), ha="center", fontsize=7.5,
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6))
    ax.text(d * np.cos(a) - 0.1, d * np.sin(a) + 0.35, "sample centre", ha="center", fontsize=7.5)
    ax.legend(loc="upper left", fontsize=7.5, bbox_to_anchor=(0, 0.93))
    ax = axes[1]
    ax.text(0, 1.05, "centre on the rotation axis", ha="center", fontsize=7.5)
    ax.text(0, -0.8, "Δvzpi = 0", ha="center", fontsize=8)
    ax.annotate("", xy=(0, -1.45), xytext=(-d, -1.45), arrowprops=dict(arrowstyle="->", color=INK, lw=0.8))
    ax.text(-d / 2, -1.95, "vxpi moved by d", ha="center", fontsize=8)
    fig.tight_layout()
    save(fig, "vxpi_principle")


def survey_illustration():
    rng = np.random.default_rng(1)
    y = np.arange(0, 200, 0.1)
    centres = [100 - (76.35 - (n - 1) * 30.1) for n in (1, 2, 3)] + [100 - (91.4 - (n - 7) * 30.1) for n in (7, 8)]
    width = 8.0
    t = np.ones_like(y)
    np.seterr(over="ignore")
    for c in centres:
        t *= 1 - 0.97 / (1 + np.exp(-(y - (c - width / 2)) / 0.25)) / (1 + np.exp((y - (c + width / 2)) / 0.25))
    t = t * 1e5 * (1 + 0.02 * rng.standard_normal(len(y)))
    fig, ax = plt.subplots(figsize=(7.2, 2.3))
    ax.plot(y, t, color=BLUE, lw=1.0)
    ax.axhline(t.max() / 2, color=INK2, lw=0.8, ls="--")
    ax.text(199, t.max() / 2 * 1.05, "half level", ha="right", fontsize=7, color=INK2)
    for c, n in zip(centres, (1, 2, 3, 7, 8)):
        ax.text(c, 0.12 * t.max(), f"km {n}", ha="center", fontsize=7.5, color=INK)
    ax.set_xlabel("vypi, user position (mm)")
    ax.set_ylabel("det (counts)")
    ax.set_title("SIMULATED survey scan: five loaders, blocked zones 8 mm wide", fontsize=9, loc="left")
    save(fig, "survey_simulated")


# ---------------------------------------------------------------------------
# Archive data (ihma726)
# ---------------------------------------------------------------------------

def _h5(sample, part):
    import h5py
    return h5py.File(os.path.join(ARCHIVE, sample, f"{sample}_{part}", f"{sample}_{part}.h5"), "r")


def alignment_scans(sample="Axel_05_N2_ICP_LV1_300"):
    a = _h5(sample, "alignement")
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.4))
    for ax, (scan, motor, title) in zip(axes, (("2.1", "bg1", "coarse bg1, zoom (vg4 0.5)"),
                                               ("3.1", "vzpi", "vzpi (vg4 0.05)"),
                                               ("4.1", "bg1", "fine bg1"))):
        m = a[scan]["measurement"]
        x, y = m[motor][()], m["detcor"][()]
        ax.plot(x, y / 1e3, color=BLUE, lw=1.2)
        c = np.sum(x * y) / np.sum(y)
        ax.axvline(c, color=ORANGE, lw=1, ls="--")
        if scan == "2.1":
            ax.set_xlim(c - 0.3, c + 0.3)
        ax.set_xlabel(f"{motor} (user)")
        ax.set_title(title, fontsize=8.5, loc="left")
    axes[0].set_ylabel("detcor (10³ counts/s)")
    fig.tight_layout()
    save(fig, "archive_alignment")


def vxpi_data(sample="Axel_05_N2_ICP_LV1_300"):
    a = _h5(sample, "alignement")
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.5), sharey=True)
    for ax, (low, high, title) in zip(axes, (("6.1", "7.1", "first try"), ("8.1", "9.1", "second try"))):
        cs = []
        for scan, c, lab in ((low, BLUE, "bg1 = -0.3"), (high, ORANGE, "bg1 = +0.3")):
            m = a[scan]["measurement"]
            x, y = m["vzpi"][()], m["detcor"][()]
            ax.plot((x - 66.36) * 1e3, y / 1e3, color=c, lw=1.2, label=lab)
            cs.append(np.sum(x * y) / np.sum(y))
        vx0 = float(a[low]["instrument/positioners_start/vxpi"][()])
        ax.set_title(f"{title}: vxpi {vx0:.3f}, Δvzpi {1e3 * (cs[1] - cs[0]):+.1f} µm", fontsize=8.5, loc="left")
        ax.set_xlabel("vzpi - 66.36 mm (µm)")
    axes[0].set_ylabel("detcor (10³ counts/s)")
    axes[0].legend(fontsize=7.5)
    fig.tight_layout()
    save(fig, "archive_vxpi")


def measurement(sample="Axel_05_N2_ICP_LV1_300"):
    m = _h5(sample, "measurement")
    fig, ax = plt.subplots(figsize=(7.2, 2.8))
    for scan, c, lab in (("1.1", BLUE, "specular: bg1 = psi/2"), ("2.1", ORANGE, "background: bg1 = psi/2 - 0.05")):
        d = m[scan]["measurement"]
        ax.semilogy(d["psi"][()], np.clip(d["detcor"][()], 1, None), color=c, lw=1.0, label=lab)
    ax.set_xlabel("psi (deg) = 2θ")
    ax.set_ylabel("detcor (counts/s)")
    ax.legend(fontsize=7.5)
    ax.set_title(f"{sample}: specular and background scans (ihma726)", fontsize=9, loc="left")
    save(fig, "archive_measurement")


def statistics():
    import h5py
    names = sorted([os.path.basename(d.rstrip("/")) for d in glob.glob(os.path.join(ARCHIVE, "*/"))
                    if not os.path.basename(d.rstrip("/")).startswith("__")],
                   key=lambda s: (not s.startswith("FR"), s))
    rows = []
    for s in names:
        a = _h5(s, "alignement")
        P = lambda k, n: float(a[k]["instrument/positioners_start"][n][()])
        rows.append((s, P("8.1", "vxpi") - P("6.1", "vxpi"), P("10.1", "vxpi") - P("8.1", "vxpi")))
    fig, ax = plt.subplots(figsize=(7.2, 2.8))
    x = np.arange(len(rows))
    ax.bar(x - 0.2, [abs(r[1]) for r in rows], 0.38, color=BLUE, label="|1st correction|")
    ax.bar(x + 0.2, [abs(r[2]) for r in rows], 0.38, color=ORANGE, label="|2nd correction|")
    ax.axhline(0.25, color=INK, lw=0.9, ls="--")
    ax.text(len(rows) - 0.5, 0.26, "tolerance 0.25 mm", ha="right", va="bottom", fontsize=7.5)
    ax.set_xticks(x, [r[0].replace("_ICP", "").replace("_CCP", "").replace("_REF_SANS_PLASMA", "_REF")
                      for r in rows], rotation=60, ha="right", fontsize=6.5)
    ax.set_ylabel("vxpi correction (mm)")
    ax.legend(fontsize=7.5, loc="upper right", bbox_to_anchor=(1, 0.92))
    ax.set_title("vxpi corrections per sample, ihma726 (21 samples)", fontsize=9, loc="left")
    save(fig, "archive_vxpi_stats")


if __name__ == "__main__":
    workflow(); km_layout(); column(); vxpi_principle(); survey_illustration()
    if os.path.isdir(ARCHIVE):
        alignment_scans(); vxpi_data(); measurement(); statistics()
    else:
        print(f"no archive at {ARCHIVE}: data figures skipped")
