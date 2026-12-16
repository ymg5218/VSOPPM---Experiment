"""Run the music evaluation from three directories of stored 16 Hz samples."""
import argparse
import csv
import os
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import median

from openpyxl import Workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from plot_results import GRID, ORDER, METRICS, EXAMPLES, scores, total, group, grouped, representative, plot

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from run import read_sequence, rows, digest
from evaluate import evaluate, read_intervals, classify, HZ, METHODS


def load_inputs(args):
    texts = {f.stem: read_sequence(f) for f in sorted(args.texts.glob("*.txt"))}
    files = {f.stem: f for f in args.intervals.glob("*.txt")}
    if not texts or not files:
        raise ValueError("Empty texts or intervals directory")
    manifest = args.covers
    adjacent = args.patterns.parent / "covers.csv"
    if manifest is None and adjacent.is_file() and args.patterns.name == "patterns":
        manifest = adjacent
    pairs = rows(manifest) if manifest else [
        dict(id=k, pattern=(k + "_16Hz.txt" if not (args.patterns / (k + ".txt")).exists()
                            and (args.patterns / (k + "_16Hz.txt")).exists() else k + ".txt")) for k in sorted(files)]
    keys = [r["id"] for r in pairs]
    if len(set(keys)) != len(keys) or set(keys) != files.keys():
        raise ValueError("Cover IDs must be unique and match the interval filenames")
    patterns, labels, artists = {}, {}, {}
    for r in pairs:
        k = r["id"]
        if k not in texts or Path(r["pattern"]).name != r["pattern"]:
            raise ValueError(f"Check text ID and pattern filename for {k}")
        patterns[k] = read_sequence(args.patterns / r["pattern"])
        labels[k] = read_intervals(files[k])
        if any(b > len(texts[k]) for a, b in labels[k]):
            raise ValueError(f"Target outside {k}")
        artists[k] = r.get("artist") or r.get("midi", "").split("/")[0].replace("_", " ")
    return patterns, texts, labels, artists


def features(x):
    signs = [(b > a) - (b < a) for a, b in zip(x, x[1:])]
    cusps = 1 + bool(signs) + sum(a != b for a, b in zip(signs, signs[1:]))
    return [len(x), len(set(x)), cusps, signs.count(0) / max(1, len(signs))]


def target_variants(labels, shift):
    """Shift each endpoint in seconds, retaining exact sample coordinates."""
    if shift < 0:
        raise ValueError("--boundary-shift must be nonnegative")
    for key, targets in labels.items():
        if any(b - a < 2 * shift * HZ for a, b in targets):
            raise ValueError(f"{key}: target too short. Reduce --boundary-shift or use 0.")
    return {delta: {k: [(a - delta * HZ, b + delta * HZ) for a, b in targets]
                    for k, targets in labels.items()}
            for delta in sorted({-shift, Fraction(0), shift})}


def sensitivity(out, variants):
    """Reassign paired detections from scratch. All other detections remain FP."""
    paired = defaultdict(list)
    detections = Counter()
    with (out / "occurrences.csv").open(encoding="utf8", newline="") as f:
        for row in csv.DictReader(f):
            m, k = row["method"], row["pattern"]
            detections[m] += 1
            if k == row["song"]:
                paired[m, k].append((int(row["start_sample"]), int(row["end_sample"])))
    results = []
    for delta, labels in variants.items():
        n = sum(map(len, labels.values()))
        for m in ORDER:
            tp = sum(classify(paired[m, k], targets)[2]["TP"] for k, targets in labels.items())
            results.append((float(delta), m, (tp, detections[m] - tp, n - tp)))
    return results


def run(args):
    out = args.out
    if args.scale:
        representative({}, args.scale)
    if out.exists():
        raise FileExistsError(f"Choose a new --out directory: {out}")
    patterns, texts, labels, artists = load_inputs(args)
    variants = target_variants(labels, args.boundary_shift)
    if args.songs and (len(set(args.songs)) != len(args.songs) or not set(args.songs) <= patterns.keys()):
        raise ValueError("Check --songs")
    print(f"{len(patterns)} patterns x {len(texts)} texts x {len(METHODS)} settings", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        binary = args.binary
        if binary is None:
            binary = Path(tmp) / ("search.exe" if os.name == "nt" else "search")
            subprocess.run([os.environ.get("CXX", "g++"), "-std=c++17", "-O2", "-DNDEBUG",
                            str(ROOT / "src/search.cpp"), "-o", str(binary)], check=True)
        evaluate(binary, patterns, texts, labels, out)
    report(out, patterns, texts, labels, artists, args, sensitivity(out, variants))


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("texts", "patterns", "intervals"):
        p.add_argument("--" + name, type=Path, default=ROOT / "inputs" / name)
    p.add_argument("--covers", type=Path, help="Optional CSV with id,pattern and optional midi or artist")
    p.add_argument("--binary", type=Path, help="Reuse a compatible search executable")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--boundary-shift", type=Fraction, default=Fraction(1, 2),
                   help="Seconds to shorten and extend each end (default 0.5, 0 for baseline only)")
    p.add_argument("--scale", help="Common min,max for Figures 5 and 6 (default: best pooled F1)")
    p.add_argument("--songs", nargs="+", help="Figure 5 query IDs")
    return p

def table(wb, name, title, note, headers, records, percent=(), highlight=None, freeze="B5"):
    ws = wb.create_sheet(name)
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = freeze
    ws.sheet_view.zoomScale = 85
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "1:4"
    ws.append([None, title])
    ws.append([None, note])
    ws.append([])
    ws.append(headers)
    end = get_column_letter(len(headers))
    for i in [1, 2]:
        ws.merge_cells(f"B{i}:{end}{i}")
        ws.row_dimensions[i].height = 24
        ws[f"B{i}"].font = Font(name="Calibri", size=15 if i == 1 else 11,
                                 bold=i == 1, color="163752")
    ws.row_dimensions[3].height = 5
    ws.row_dimensions[4].height = 25
    ws.sheet_properties.tabColor = "168679" if name in ("Search", "Groups", "Songs") else "385572"
    for cell in ws[4]:
        cell.fill = PatternFill("solid", fgColor="193C58")
        cell.font = Font(name="Calibri", size=10, color="FFFFFF", bold=True)
        cell.alignment = Alignment(vertical="center", indent=1)
    widths = [max(len(h)+6, 11) for h in headers]
    stripe = PatternFill("solid", fgColor="EFF5F8")
    accent = PatternFill("solid", fgColor="BFE9DA")
    for i, row in enumerate(records, 5):
        if i > 1048576:
            raise ValueError(f"{name} exceeds Excel row capacity. Use the exported CSV.")
        ws.append(row)
        shade = accent if highlight and highlight(row) else stripe if i % 2 == 0 else None
        for j, value in enumerate(row, 1):
            cell = ws.cell(i, j)
            if shade:
                cell.fill = shade
            if isinstance(value, str):
                cell.data_type = "s"
                widths[j-1] = max(widths[j-1], len(value)+4)
            elif headers[j-1] in percent:
                cell.number_format = "0.00%"
            elif isinstance(value, int):
                cell.number_format = "#,##0"
    widths[1] += max(0, max(len(title)*1.45, len(note)*1.07) - sum(widths[1:]))
    for j, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(j)].width = min(80, width)
    ws.auto_filter.ref = f"A4:{end}{ws.max_row}"
    return ws


def report(out, patterns, texts, labels, artists, args, boundary_results):
    data = {m: {} for m in ORDER}
    workload = {}
    for r in rows(out / "by_pattern.csv"):
        k, m = r["pattern"], r["method"]
        counts = tuple(int(r[x]) for x in ("TP", "FP", "FN"))
        if counts[0] + counts[2] != len(labels[k]) or sum(counts[:2]) != int(r["occurrences"]):
            raise ValueError(f"Scoring mismatch for {k}, {m}")
        data[m][k] = counts
        workload[k, m] = r
    pooled = {m: total(data[m].values()) for m in ORDER}
    overall = {r["method"]: r for r in rows(out / "overall.csv")}
    for m in ORDER:
        if data[m].keys() != patterns.keys() or pooled[m] != tuple(int(overall[m][f]) for f in ("TP","FP","FN")):
            raise ValueError(f"Inconsistent totals for {m}")
    main = representative(data, args.scale)
    selected = args.songs or [k for k in EXAMPLES if k in patterns] or list(patterns)[:7]
    wb = Workbook()
    wb.remove(wb.active)
    fields = ["Intervals", "TP", "FP", "FN", *METRICS]

    def metrics(c):
        return [sum(c[:2]), *c, *scores(c)]

    with (out / "sensitivity.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["shift_s", "method", "occurrences", "TP", "FP", "FN",
                         "precision_pct", "recall_pct", "F1_pct"])
        for delta, m, counts in boundary_results:
            if delta == 0 and counts != pooled[m]:
                raise ValueError(f"Boundary baseline mismatch for {m}")
            writer.writerow([delta, m, sum(counts[:2]), *counts,
                             *(round(100 * x, 6) for x in scores(counts))])

    description = (f"{len(patterns)} queries  /  {len(texts)} independent songs  /  "
                   f"{sum(map(len, labels.values()))} targets  /  {HZ} Hz")
    summary = table(wb, "Search", "Music search   |   Micro-averaged results", main,
                    ["Method", *fields], [[m, *metrics(pooled[m])] for m in ORDER],
                    METRICS, lambda row: row[0] == main)
    summary["A2"] = "Figure 5 & 6 setting"
    summary["A2"].font = Font(bold=True, color="12685D")
    for i, text in enumerate([description,
            "Green marks the common setting used for Figures 5 and 6. " +
            ("Selected by the user." if args.scale else "Selected by pooled F1 on this collection."),
            "Songs includes false alarms from every text. Pairs isolates each individual search.",
            "Precision and F1 are zero when there are no detections. Figures show a snapshot of this run.",
            "Group A   Recall ≥ 50% and FP ≤ 2.   Group B   Recall ≥ 50% and FP ≥ 7.   Group C   All others."], 25):
        summary.merge_cells(f"A{i}:H{i}")
        summary[f"A{i}"] = text
        summary.row_dimensions[i].height = 20
    for n in range(5, 8):
        wb.create_sheet(f"Figure {n}")
    table(wb, "Sensitivity", "Target boundary sensitivity",
          "Shift per end in seconds. Negative shortens, zero preserves and positive extends each target.",
          ["Shift (s)", "Method", *fields],
          [[delta, m, *metrics(c)] for delta, m, c in boundary_results],
          METRICS, lambda row: row[1] == main, freeze="C5")
    groups = [[m, g, n, *metrics(v)] for m in [main]+[x for x in ORDER if x != main]
              for g, n, v in grouped(data[m])]
    table(wb, "Groups", "Group results   |   Pooled counts within each setting",
          "Membership is recalculated for each method. Empty groups have zero counts.",
          ["Method", "Group", "Queries", *fields], groups, METRICS, lambda row: row[0] == main)
    paired = {}
    other = Counter()
    with (out / "pairs.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            k, t, m = r["pattern"], r["song"], r["method"]
            if k == t:
                paired[k, m] = int(r["FP"])
            elif t in patterns:
                other[k, m] += int(r["FP"])
    song_rows = []
    for k in patterns:
        for m in ORDER:
            c = data[m][k]
            fp = paired[k, m]
            rest = other[k, m]
            idx = selected.index(k)+1 if m == main and k in selected else None
            song_rows.append([k, artists[k], m, group(c), len(labels[k]), *metrics(c),
                              fp, rest, c[1]-fp-rest, idx])
            print(f"{k:27} {m:20} TP={c[0]:4} FP={c[1]:5} FN={c[2]:4}")
    table(wb, "Songs", "Per-query results   |   Each pattern against the entire collection",
          "FP is split across the paired song, other covers and background songs. Fig 5 gives the example order.",
          ["Query", "Artist", "Method", "Group", "Targets", *fields,
           "Paired FP", "Other cover FP", "Background FP", "Fig 5"],
          song_rows, METRICS, lambda row: row[2] == main, "D5")
    counts = []
    for m in GRID:
        r = overall[m]
        lo, hi = map(float, m[7:-1].split(","))
        full = sum(int(workload[k,m]["screened"])*max(0, features(x)[2]-3) for k,x in patterns.items())
        w, central, screened, tests, passed = [int(r[f]) for f in
                                               ("windows","central","screened","ratio_tests","boundary")]
        counts.append([m, lo, hi, w, central, central/w if w else 0, screened, full, tests,
                       1-tests/full if full else 0, passed, int(r["occurrences"])])
    table(wb, "Candidates", "Candidate verification   |   All pattern and text combinations",
          "Passing counts candidates entering boundary verification. Full tests assumes no early termination.",
          ["Method","K min","K max","Windows","Central","Central rate","Screened","Full tests",
           "Run pairs examined","Tests saved","Passing","Reported"], counts,
          ["Central rate","Tests saved"], lambda row: row[0] == main)
    profile, detail = [], []
    for role, items in (("Query", patterns), ("Text", texts)):
        sample = [features(x) for x in items.values()]
        for j, field in enumerate(["Length", "Distinct pitches", "Cusps", "Adjacent equality"]):
            values = [a[j] for a in sample]
            profile.append([role, field, len(values), min(values), median(values), max(values)])
        for (k, x), vals in zip(items.items(), sample):
            detail.append([role, k, *vals, digest(bytes(x))])
    ws = table(wb, "Profile", "Input characteristics", description,
               ["Role","Characteristic","Count","Minimum","Median","Maximum"], profile)
    for row in (8, 12):
        for col in (4,5,6):
            ws.cell(row, col).number_format = "0.00%"
    table(wb, "Inputs", "Stored pitch sequences", "Values include silence. Hashes cover the pitch bytes.",
          ["Role","ID","Length","Distinct pitches","Cusps","Adjacent equality","SHA-256"], detail,
          ["Adjacent equality"])
    table(wb, "Targets", "Ground truth   |   Closed intervals in seconds",
          "Each target can receive one TP. A detection must fit entirely inside the target.",
          ["Query","Target ID","Start (s)","End (s)","Duration (s)"],
          [[k,i,float(a/HZ),float(b/HZ),float((b-a)/HZ)] for k,g in labels.items()
           for i,(a,b) in enumerate(g,1)])
    book = out / "music.xlsx"
    with tempfile.TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / "music.xlsx"
        wb.save(snapshot)
        images = plot(snapshot, out / "figures")
    for n, path, title in zip(range(5,8), images, ["Selected songs", "Micro-averaged group metrics",
                                                  "Micro-averaged metrics across scale ranges"]):
        sheet = wb[f"Figure {n}"]
        sheet.sheet_view.showGridLines = False
        sheet.sheet_view.zoomScale = 75
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = sheet.page_setup.fitToHeight = 1
        sheet.merge_cells("B2:T2")
        sheet["B2"] = f"Figure {n}    {title}    |    " + (main if n < 7 else "VSOPPM")
        sheet["B2"].font = Font(size=16, bold=True, color="163752")
        sheet.row_dimensions[2].height = 27
        pic = Image(path)
        pic.height = round(pic.height * 1250 / pic.width)
        pic.width = 1250
        sheet.add_image(pic, "B4")
        sheet.print_area = f"A1:V{6+pic.height//20}"
    for filename, name in [("pairs","Pairs"), ("occurrences","Detections"), ("misses","Misses")]:
        with (out / (filename+".csv")).open(newline="", encoding="utf8") as f:
            reader = csv.reader(f)
            headers = next(reader)
            def convert(row):
                for key, val in zip(headers, row):
                    if key in ("pattern","song","method","result","reason"):
                        yield val
                    elif not val:
                        yield None
                    elif key.endswith("_pct"):
                        yield float(val)/100
                    else:
                        yield float(val) if "." in val else int(val)
            table(wb, name, name + "   |   Pattern and text detail",
                  "Sample indices and times include both endpoints. Only the paired cover has targets.",
                  headers, (list(convert(row)) for row in reader),
                  [h for h in headers if h.endswith("_pct")], freeze="D5")
    wb.save(book)
    print("Pooled results")
    for m in ORDER:
        print(m, pooled[m], "F1", format(scores(pooled[m])[2], ".2%"))
    print("Boundary sensitivity (shift per end in seconds, pooled F1)")
    for delta, m, counts in boundary_results:
        if m in ("Traditional_OPPM", "Scaled_OPPM", main):
            print(f"{delta:+g}  {m}  {scores(counts)[2]:.2%}")
    print("Saved", book)


if __name__ == "__main__":
    run(parser().parse_args())

