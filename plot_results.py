"""Redraw paper figures using only the Songs sheet in each saved workbook."""
import argparse
from pathlib import Path
from fractions import Fraction
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
from openpyxl import load_workbook

GRID = [f"VSOPPM[{lo},{hi}]" for hi in (1, 2, 3, 5) for lo in (1, .75, .5, .25)]
ORDER = ["Traditional_OPPM", "Scaled_OPPM", *GRID]
EXAMPLES = ["Super_Trouper", "A_Love_So_Beautiful", "Cats_in_the_Cradle",
            "Cruel_Summer", "Blue_Suede_Shoes", "Go_West", "Take_On_Me"]
METRICS = ["Precision", "Recall", "F1-score"]


def scores(counts):
    tp, fp, fn = counts
    return (tp / (tp + fp) if tp + fp else 0, tp / (tp + fn) if tp + fn else 0,
            2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0)


def total(records):
    return tuple(sum(v[i] for v in records) for i in range(3))


def group(counts):
    tp, fp, fn = counts
    if tp >= fn and tp + fn:
        if fp <= 2:
            return "A"
        if fp >= 7:
            return "B"
    return "C"


def representative(data, scale=None):
    if scale:
        lo, hi = map(float, scale.strip("[]").split(","))
        method = f"VSOPPM[{lo:g},{hi:g}]"
        if method not in GRID:
            raise ValueError(f"Invalid scale {scale}")
        return method

    def f1(method):
        t, p, n = total(data[method].values())
        return Fraction(2*t, max(1, 2*t+p+n))
    return max(GRID, key=f1)


def grouped(records):
    yield "Overall", len(records), total(records.values())
    for name in "ABC":
        items = [v for v in records.values() if group(v) == name]
        yield "Group " + name, len(items), total(items)


def draw(folder, name, labels, values, kind):
    counts = kind == "songs"
    scale = kind == "ranges"
    colors = ["#1e90ff", "#dc143c", "#ff8c00"] if counts else ["#1e90ff", "#ff8c00", "#2ca02c"]
    legend = ["TP(Correct Matches)", "FP(False Alarms)", "FN(Miss Matches)"] if counts else METRICS
    fig, ax = plt.subplots(figsize=(max(12, len(labels)*1.95) if counts else (19 if scale else 12), 7),
                           layout="constrained")
    ax.grid(color="#cccccc", linewidth=.8)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color("#cccccc")
    for i, series in enumerate(zip(*values)):
        bars = ax.bar([j+(i-1)*.25 for j in range(len(labels))], series, .25,
                      color=colors[i], label=legend[i], edgecolor="black", linewidth=1)
        ax.bar_label(bars, labels=[str(x) if counts else f"{x:.1f}" for x in series],
                     padding=3, fontsize=8.5 if scale else 10, weight="bold")
    ax.set_xticks(range(len(labels)), labels, rotation=45 if scale else 0,
                  ha="right" if scale else "center", fontsize=10 if scale or counts else 14,
                  weight="normal" if scale else "bold")
    if scale:
        ax.set_xlabel(r"Scale Range [$K_{min}, K_{max}$]", weight="bold", fontsize=13)
    ax.tick_params(length=0)
    ax.set_ylabel("Number of Matches" if counts else "Percentage (%)", weight="bold", fontsize=13)
    if counts:
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_ylim(0, max(2, max(map(max, values))*1.26) if counts else 116)
    ax.legend(loc="upper right", frameon=False, ncol=1, fontsize=10)
    path = folder / ("Performance_Plot_" + name)
    for ext in (".png", ".pdf"):
        fig.savefig(path.with_suffix(ext), dpi=220)
    plt.close(fig)
    return path.with_suffix(".png")


def plot(book, folder, scale=None, songs=None):
    wb = load_workbook(book, read_only=True, data_only=True)
    data = {m: {} for m in ORDER}
    artists, chosen = {}, []
    try:
        it = wb["Songs"].iter_rows(min_row=4, values_only=True)
        fields = next(it)
        for line in it:
            r = dict(zip(fields, line))
            k, m = r["Query"], r["Method"]
            counts = tuple(r[x] for x in ("TP", "FP", "FN"))
            if k in data[m] or not all(isinstance(x, int) and x >= 0 for x in counts):
                raise ValueError(f"Invalid or duplicate counts for {k}, {m}")
            data[m][k] = counts
            artists[k] = r["Artist"] or ""
            if r["Fig 5"]:
                chosen.append((r["Fig 5"], k))
        saved = wb["Search"]["B2"].value
    finally:
        wb.close()
    if not artists or any(d.keys() != artists.keys() for d in data.values()):
        raise ValueError("Incomplete method matrix in Songs")
    method = representative(data, scale) if scale else saved
    saved_names = [k for _, k in sorted(chosen)]
    # Update only the former paper selection in older workbooks. Keep custom lists.
    legacy = ["Lady_Marmalade" if k == "Blue_Suede_Shoes" else k for k in EXAMPLES]
    if saved_names == legacy and "Blue_Suede_Shoes" in artists:
        saved_names = EXAMPLES
    names = songs or saved_names
    if not names or not set(names) <= artists.keys():
        raise ValueError("Check selected song IDs")
    folder.mkdir(parents=True, exist_ok=True)
    rec = data[method]
    labels = [artists[k] + '\n"' + k.replace("_", " ") + '"' for k in names]
    groups = list(grouped(rec))
    def pct(c):
        return [100*x for x in scores(c)]
    ranges = [f"[{float(m[7:-1].split(',')[0]):.2f}, {m[-2]}]" for m in GRID]
    paths = [
        draw(folder, "Selected_Songs", labels, [rec[k] for k in names], "songs"),
        draw(folder, "Group_Metrics", [g for g, _, _ in groups],
             [pct(c) for _, _, c in groups], "groups"),
        draw(folder, "Average", ranges, [pct(total(data[m].values())) for m in GRID], "ranges")]
    print(book, method, "->", folder)
    return paths


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("workbooks", type=Path, nargs="+")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--scale", help="Override common min,max, e.g. 0.5,3")
    p.add_argument("--songs", nargs="+", help="Override Figure 5 query IDs")
    args = p.parse_args()
    for i, book in enumerate(args.workbooks, 1):
        folder = args.out if len(args.workbooks) == 1 else args.out / f"{i:02}_{book.stem}"
        plot(book, folder, args.scale, args.songs)

