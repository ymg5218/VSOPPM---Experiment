# VSOPPM experiments

This repository contains two experiments from *Variable-Scaled Order-Preserving Pattern Matching*.

| Experiment | Data and instructions | Measurements |
|---|---|---|
| Time series and random strings (Figures 4–5) | [Datasets and benchmark](#time-series-and-random-strings) | Occurrences and running time |
| Music (Figures 6–8) | [Music experiment](#music-experiment) | Detection accuracy and boundary sensitivity |

## Time series and random strings

We compare OPPM, Scaled OPPM and VSOPPM on seven texts. Each text has 1,000 patterns of each length 5, 7, 9 and 11, giving 28,000 pattern–text pairs.

| Dataset | Text length | Measurements or alphabet | Source |
|---|---:|---|---|
| [DowJones](benchmark/data/OMPM_DowJones_input/) | 38,613 | Daily closing values of the Dow Jones Average | [MeasuringWorth](https://www.measuringworth.com/datasets/DJA/index.php) |
| [PM2.5](benchmark/data/OMPM_PM2.5_input/) | 41,757 | Hourly PM2.5 concentrations in Beijing | [UCI Machine Learning Repository](https://doi.org/10.24432/C5JS49) |
| [Power](benchmark/data/OMPM_Power_input/) | 2,049,280 | Minute-averaged household active power | [UCI Machine Learning Repository](https://doi.org/10.24432/C58K54) |
| [Random](benchmark/data/OMPM_Random_input/) | 1,000,000 each | Four strings with alphabet sizes 2, 4, 26 and 2³⁰ | Provided by another researcher |

Use the stored random strings and patterns for repeat runs. The generator and seed are unavailable. See the [benchmark guide](benchmark/README.md) for data preparation, usage terms and file formats.

### Reproduce Figures 4 and 5

Run these commands from the repository root with Python 3.11 or later to plot the [reference results](benchmark/reference/summary.csv) without repeating the searches.

```sh
python -m pip install -r requirements.txt
python benchmark/src/plot_paper.py benchmark/reference/summary.csv --out results/benchmark_figures
```

### Run the benchmark

With a C++17 compiler (`g++`) on the system path, run the [benchmark driver](benchmark/src/run.py) with the paper's settings.

```sh
python benchmark/src/run.py --repeats 5 --warmup 1 --no-plots
```

To plot the new measurements, replace `benchmark/reference/summary.csv` in the plotting command with the results directory printed by the driver.

## Music experiment

We compare Traditional OPPM, Scaled OPPM and VSOPPM on the same collection of MIDI-derived pitch sequences.

We listened to each original song and used a characteristic melodic phrase as the pattern.

Each of the 30 patterns is searched independently in all 100 songs, including its paired cover, the other 29 covers and 70 background songs. The 30 paired covers contain 191 annotated intervals. The experiment evaluates 3,000 pattern–text pairs under 18 settings, yielding 54,000 results. It does not measure running time.

### Quick start

Use Python 3.11 or later and a C++17 compiler. Run these commands from the repository root in a Python environment with `g++` on the system path. Set `CXX` to another compatible compiler executable if needed.

```sh
python -m pip install -r requirements.txt
python experiment.py --out results/run01
```

The script compiles the C++ matcher in a temporary directory, reads the stored sequences, prints per-query counts and writes [the report](#outputs). Each run requires a new output directory. There is no need to download MIDI files or install Microsoft Excel.

The reference run used Python 3.14.8, Matplotlib 3.11.2, openpyxl 3.1.5 and Pillow 12.3.0 on Windows.

### Reference results

| Method | Detections | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Traditional OPPM | 21 | 16 | 5 | 175 | 76.19% | 8.38% | 15.09% |
| Scaled OPPM | 21 | 16 | 5 | 175 | 76.19% | 8.38% | 15.09% |
| VSOPPM [0.5, 2] | 326 | 112 | 214 | 79 | 34.36% | 58.64% | 43.33% |
| VSOPPM [0.5, 3] | 427 | 116 | 311 | 75 | 27.17% | 60.73% | 37.54% |

The reference tables contain [18 pooled results](reference/overall.csv), [540 per-query results](reference/by_pattern.csv) and [54 boundary sensitivity results](reference/sensitivity.csv). To check all three tables, use the supplied inputs and the default 0.5-second shift.

```sh
python verify_results.py results/run01
```

### Target boundary sensitivity (Section 4.3.3)

The standard run includes the sensitivity analysis. To reproduce it explicitly, choose a fresh output directory and run

```sh
python experiment.py --boundary-shift 0.5 --out results/sensitivity01
```

The matcher runs once. For each signed shift `d` in seconds, the evaluator replaces each original closed target `[a, b]` with `[a - d, b + d]` and reassigns the same detections from scratch. The default shifts are −0.5, 0 and +0.5 seconds per end (eight samples per end at 16 Hz for the two changes). The annotations on disk stay unchanged. All methods use the same targets, full containment and one-to-one assignment. Detections in the other 99 songs remain false positives.

Open **Sensitivity** in `music.xlsx` or read `sensitivity.csv`. Each of the 54 rows reports the shift, method, detection count, TP, FP, FN, precision, recall and F1 pooled over the collection. The program checks the zero-shift counts against the original search. The other sheets and figures retain the original boundaries.

| Method | Shorter (−0.5 s) | Original | Longer (+0.5 s) |
|---|---:|---:|---:|
| Traditional OPPM | 14.15% | 15.09% | 15.09% |
| Scaled OPPM | 14.15% | 15.09% | 15.09% |
| VSOPPM [0.5, 2] | 40.23% | 43.33% | 44.10% |

These are pooled F1-scores for the published collection. VSOPPM [0.5, 2] has the highest F1-score among all 18 settings in each column. This check measures sensitivity to endpoint placement. It cannot establish whether every phrase was annotated correctly.

Use `--boundary-shift 0.25` for a quarter-second change or `--boundary-shift 0` for the original targets alone. The shift must be nonnegative and at most half the duration of the shortest target.

### Data and preprocessing

| Path | Contents |
|---|---|
| [inputs/patterns](inputs/patterns) | 30 original-song excerpts |
| [inputs/texts](inputs/texts) | 30 complete covers and 70 complete background songs |
| [inputs/intervals](inputs/intervals) | One file of annotated intervals per cover |
| [inputs/covers.csv](inputs/covers.csv) | Cover IDs, pattern filenames, MIDI paths and instrument indices |
| [inputs/backgrounds.csv](inputs/backgrounds.csv) | Background IDs, MIDI paths and instrument indices |
| [inputs/pattern_sources.csv](inputs/pattern_sources.csv) | Original MIDI paths, instrument indices and sample ranges |
| [inputs/provenance](inputs/provenance) | MIDI and pitch hashes, sample counts and preprocessing settings |
| [validation_30x100](validation_30x100) | Reference input and annotation checks |

The sequences were derived from Colin Raffel's [Lakh MIDI Dataset v0.1](https://colinraffel.com/projects/lmd/). The repository includes processed integer sequences and annotations. The source MIDI files are excluded.

Each recording uses a single non-drum instrument, indexed from zero in `pretty_midi`. At 16 Hz, each sample stores the MIDI pitch with the highest piano-roll velocity. Ties favor the lower pitch. Zero denotes silence. Rests of at most 12 samples are filled with the preceding pitch. A nonzero pitch lasting at most two samples (0.125 seconds) is then merged into the preceding adjacent note if one exists. This preserves the total length. The same procedure applies to all full tracks before cropping each pattern to its half-open sample range `[start, stop)`. The matcher reads the resulting files directly.

### Evaluation

Scaled OPPM uses a common positive integer scale. VSOPPM tests the 16 combinations of lower bounds **0.25, 0.5, 0.75, 1** and upper bounds **1, 2, 3, 5**.

- An annotation `[a,b]` is a closed interval in seconds from the start of the paired cover. A detection with inclusive sample indices `[s,e]` is eligible when `16a <= s <= e <= 16b`.
- Process detections in increasing order of start and then end. Assign each to one unused eligible target with the earliest end, breaking ties by file order. A detection inside two targets can earn only one TP.
- Count every unassigned detection as an FP, including partial overlaps, duplicate hits and all detections in other songs. Each unused target contributes one FN.
- Pool counts before computing precision = TP/(TP+FP), recall = TP/(TP+FN) and F1 = 2TP/(2TP+FP+FN). A zero denominator gives zero.

Figures 6 and 7 use the common VSOPPM setting with the highest pooled F1 on this collection. Ties favor the smaller upper bound, then the larger lower bound. The selected setting is a descriptive result on these data.

#### Pattern groups in Figure 7

For each method and scale range, sum TP, FP and FN over all texts for each pattern. Assign Group A first, then split the remaining patterns by the more frequent error. When FP and FN are equal and exceed TP, assign Group C.

| Group | Rule | Patterns at [0.5, 2] | TP | FP | FN |
|---|---|---:|---:|---:|---:|
| A | TP >= FP and TP >= FN | 16 | 94 | 9 | 32 |
| B | Outside A and FP > FN | 7 | 10 | 203 | 16 |
| C | Outside A and FN >= FP | 7 | 8 | 2 | 31 |

These counts describe VSOPPM on the paper dataset. Figure 7 uses pooled counts within each group to compute precision, recall and F1. An empty group has zero scores. When redrawing an older workbook, the plotter recomputes membership from the counts in Songs and leaves the workbook unchanged.

### Outputs

| File under the run directory | Contents |
|---|---|
| `music.xlsx` | Search metrics, paper Figures 6–8 (labeled 5–7 in the workbook), groups, query results, candidate counts, input profiles, targets and individual records |
| `overall.csv` | Counts, rates and candidate statistics for each method |
| `sensitivity.csv` | Pooled counts and rates by method and signed shift per end |
| `by_pattern.csv` | Each query pooled across all texts |
| `pairs.csv` | One row for each query, text and setting |
| `occurrences.csv` | Inclusive detection endpoints, target assignments and decisions |
| `misses.csv` | Unmatched annotations |
| `figures/` | PNG and PDF files for the seven example songs, group metrics and all 16 scale ranges |

In the workbook, **Songs** separates false positives on the paired cover, other covers and background songs. **Pairs** gives results for individual texts. The workbook stores a snapshot of the run. Each detail sheet can hold up to 1,048,572 data rows.

#### Redraw figures from Excel

The plotting script reads the **Songs** worksheet and the common setting in **Search!B2**. It can process multiple workbooks without running the matcher.

```sh
python plot_results.py results/run01/music.xlsx --out results/plots
python plot_results.py results/run01/music.xlsx --scale 0.5,3 --out results/plots_053
python plot_results.py results/run01/music.xlsx results/run02/music.xlsx --out results/comparison
```

Figure 6 uses Blue Suede Shoes (10 false positives at [0.5, 2]) in place of Lady Marmalade (56) so smaller counts remain legible. This changes only the illustrated examples. All 30 queries contribute to the pooled results. The plotting script also updates the original seven-song selection in earlier workbooks. Use `--songs` to override the selection.

Both scripts accept `--songs Go_West Words` to choose examples for Figure 6. Use `--scale 0.5,3` to override the common setting for Figures 6 and 7. All settings remain in the results.

### Use a different collection

```sh
python experiment.py --texts data/texts --patterns data/patterns --intervals data/intervals --out results/run02
```

Store each sequence as whitespace-separated integers from 0 to 127. For each query ID, provide `patterns/<id>.txt`, `texts/<id>.txt` and `intervals/<id>.txt`. Use one closed interval per line, for example `[36,42]`. Every text file enters the search. Texts without annotations are background songs.

For different pattern filenames use `--covers data/covers.csv` with columns `id,pattern` and optional `artist` or `midi`. A sibling `covers.csv` is detected automatically when the pattern directory is named `patterns`. The IDs must match the annotation filenames. Files outside this mapping are ignored in the pattern directory.

### Tests and optional MIDI preparation

The tests check the supplied collection, scoring rules and matcher behavior. Build a local test executable first. On Windows, g++ adds the .exe extension.

```sh
g++ -std=c++17 -O2 -DNDEBUG src/search.cpp -o search
python -m unittest discover -s tests -v
```

To regenerate pitch sequences from a local copy of the original MIDI archive, use the optional dependencies and the relative paths recorded in the manifests.

```sh
python -m pip install -r requirements-midi.txt
python src/run.py prepare --archive /path/to/archive --out results/prepared
```

This writes a separate set of sequences and provenance records. Compare the pitch hashes with `inputs/provenance/` before using the regenerated sequences.
