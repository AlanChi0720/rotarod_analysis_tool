# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project is

Rotarod behavioral test analysis for comparing two mouse groups (e.g. WT vs CREB5 KO). Scripts load latency data from an Excel workbook, run ANOVA, perform per-day Welch t-tests, and produce publication-quality line plots.

The data file lives outside the repo: `C:/Users/alan8/Desktop/rotarod test.xlsx`

## Running the script

```powershell
# PowerShell launcher (uses the local Python 3.11 install)
.\run_compare.ps1

# Or directly
python rotarod_compare.py
```

## The only file that matters for day-to-day use

**`rotarod_compare.py`** — the single unified script. The three older files (`compare.py`, `compare-2.py`, `compare-3.py`) are superseded by it and kept only for reference.

### How to configure a run

Edit only the `CONFIG` block at the top of `rotarod_compare.py`:

| Variable | Purpose |
|----------|---------|
| `SHEET_A` / `LABEL_A` | Excel sheet name and display label for Group A |
| `SHEET_B` / `LABEL_B` | Excel sheet name and display label for Group B |
| `ANALYSIS_MODE` | `"basic"` / `"sex_pooled"` / `"sex_split"` (see below) |
| `PLOT_TITLE` | Leave `""` to auto-generate from labels + mode |
| `OUTPUT_PNG` | Leave `""` to auto-generate (e.g. `20260331_WT_week12_vs_KO_week12_sex_split.png`) |
| `OUTPUT_FOLDER` | Subfolder for output PNGs, default `"results"` — created automatically |
| `Y_AXIS_LIMIT` | `None` to auto-scale, or e.g. `(0, 450)` |
| `HEADER_ROW_IS_SECOND_ROW` | `True` if row 0 of each sheet is a title row and headers are on row 1 |

### Analysis modes

| Mode | ANOVA | Plot |
|------|-------|------|
| `"basic"` | 2-way (Group × Day) | 2 lines — one per group |
| `"sex_pooled"` | 3-way (Group × Day × Sex) | 2 lines — group means, sexes pooled |
| `"sex_split"` | 3-way (Group × Day × Sex) | 4 lines — WT-Female, WT-Male, KO-Female, KO-Male |

`"sex_pooled"` and `"sex_split"` both save to the stats table PNG: sample counts, 3-way ANOVA table, per-day group t-test table, and per-day within-group Male vs Female t-test table.

## Code architecture

All logic lives in `rotarod_compare.py`, organized in dependency order:

1. **Utilities** (`_normalize_sex`, `_p_to_stars`, `_nice_ylim`, `_slugify`, `_build_title`, `_build_output_path`, `_format_anova_table`)
2. **Data loading** — `load_rotarod_sheet()`: single unified loader; pass `load_sex=True` to read and normalize the sex column
3. **Statistics** — `two_way_anova_group_day`, `three_way_anova_group_day_sex`, `per_day_group_comparison`, `per_day_sex_comparison`
4. **Summarization** — `summarize_mean_sem` (Group × Day), `summarize_mean_sem_by_sex` (Group × Sex × Day)
5. **Plots** — `plot_groups_over_days` (2-line), `plot_group_sex_over_days` (4-line), `save_stats_table_png` (stats tables image)
6. **Orchestrators** — `run_basic`, `run_sex_pooled`, `run_sex_split`; each wires together steps 2–5 for one mode
7. **`__main__` dispatch** — reads CONFIG, calls the right `run_*` function

## Excel sheet naming convention

Sheets are named `YYYYMMDD Genotype`, e.g. `"20260318 WT"` and `"20260318 KO"`. The date encodes the experimental cohort/week. Each sheet is expected to have at minimum `day` and `lat` columns (and `sex` for the sex-aware modes), with headers on row 1 (row 0 is a title row).
