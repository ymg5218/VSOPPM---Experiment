# Time series and random strings

This directory contains the inputs, C++ implementation, Python drivers and reference results for Figures 4 and 5 of *Variable-Scaled Order-Preserving Pattern Matching*. Run the commands from the repository root with Python 3.11 or later and a C++17 compiler on the system path.

## Reproduce the figures

Use the published measurements to draw both figures without repeating the searches.

```sh
python -m pip install -r requirements.txt
python benchmark/src/plot_paper.py benchmark/reference/summary.csv --out results/benchmark_figures
```

The script writes four panels as PDF and PNG files. The time-series panel contains the shared legend for each figure. Figure 4 shows mean occurrences per pattern and Figure 5 shows mean running time per query.

## Run the experiment

```sh
python benchmark/src/run.py --repeats 5 --warmup 1 --no-plots
```

The paper used one warm-up and five timed runs. Specify five repeats explicitly because the driver defaults to three. The driver compiles [benchmark.cpp](src/benchmark.cpp) using `g++`. Use `--compiler` to select a compatible executable.

Each run writes individual measurements, a summary and environment metadata under `benchmark/src/results/`. To plot a new run, pass its timestamped directory in place of `benchmark/reference/summary.csv`. The paper plotter requires all 168 combinations of text, pattern length and method. For a quick check of the driver alone, run

```sh
python benchmark/src/run.py --dataset DowJones --lengths 5 --limit 2 --repeats 1 --no-plots
```

## Inputs

The [data directory](data/) contains seven integer texts. Each text has 1,000 patterns of each length 5, 7, 9 and 11. Duplicate queries are retained. Each time-series pattern occurs as an exact substring of its text.

| Text | Length | Source and preparation |
|---|---:|---|
| [DowJones](data/OMPM_DowJones_input/) | 38,613 | Samuel H. Williamson, [Daily Closing Values of the DJA in the United States, 1885 to Present](https://www.measuringworth.com/datasets/DJA/index.php), MeasuringWorth. Daily closing values were scaled to integers. |
| [PM2.5](data/OMPM_PM2.5_input/) | 41,757 | S. Chen (2015), [Beijing PM2.5](https://doi.org/10.24432/C5JS49), UCI Machine Learning Repository. Missing hourly concentration measurements were removed. |
| [Power](data/OMPM_Power_input/) | 2,049,280 | G. Hebrail and A. Berard (2006), [Individual Household Electric Power Consumption](https://doi.org/10.24432/C58K54), UCI Machine Learning Repository. The text contains integer values of the minute-averaged Global_active_power series after removing missing observations. |

Both UCI datasets are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). MeasuringWorth permits non-profit educational use with proper credit. Its [terms](https://www.measuringworth.com/datasets/DJA/index.php) do not explicitly address public redistribution of the processed sequence. [Contact MeasuringWorth](https://www.measuringworth.com/sendcomment.php) for other uses.

Another researcher provided the [four random texts and patterns](data/OMPM_Random_input/). Each text has 1,000,000 characters over an alphabet of size 2, 4, 26 or 2³⁰. The generator and seed are unavailable.

The files contain whitespace-separated integers. Text files begin with the text length. Pattern files begin with the pattern length and query count. Random files prepend the alphabet size to these headers.

## Methods and reference results

The 28,000 pattern–text pairs were evaluated under six settings. Method IDs 0 and 1 denote OPPM with filtration and Scaled OPPM. IDs 2–5 denote VSOPPM with [1, 1], [1, 2], [0.5, 2] and [0.5, 3], respectively. The driver rotates the execution order and measures preprocessing, search and storage of the matches in memory. File I/O is excluded.

The [raw measurements](reference/raw/) and [summary](reference/summary.csv) preserve the original experiment. The current VSOPPM implementation selects the rightmost previous position for tied LMin values, consistent with the music implementation. The original benchmark selected the leftmost position in the internal cusp string. The change preserved the occurrence counts and matching intervals in the affected queries. The original timing measurements have been retained. New timings depend on the implementation, hardware and compiler.

Use [plot_paper.py](src/plot_paper.py) for the current paper. The optional [plot_average_occurrences.py](src/plot_average_occurrences.py) generates per-text charts from the reference table. [original/plot.py](src/original/plot.py) reproduces the earlier figure layout. [replot.py](src/replot.py) refreshes labels, summary files and plots in completed local runs under `benchmark/src/results/`.
