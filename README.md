# Rotarod Comparison

Statistical analysis and visualization for rotarod behavioral test data. Compares two mouse groups (e.g. WT vs CREB5 KO) across trial days using ANOVA and per-day Welch t-tests.

## Requirements

```
pandas
numpy
matplotlib
scipy
statsmodels
openpyxl
```

Install with:

```bash
pip install pandas numpy matplotlib scipy statsmodels openpyxl
```

## Data format

The script reads from an Excel workbook (default: `C:/Users/alan8/Desktop/rotarod test.xlsx`).

Each group occupies its own sheet, named by date and genotype, e.g. `20260318 WT` and `20260318 KO`.

| Column | Description |
|--------|-------------|
| `day` | Trial day number (integer) |
| `lat` | Latency in seconds |
| `sex` | `M`/`F`, `Male`/`Female`, `1`/`0`, or `♂`/`♀` (required for sex-aware modes) |

Row 0 of each sheet is treated as a title row; column headers are expected on row 1 (controlled by `HEADER_ROW_IS_SECOND_ROW`).

## Usage

Edit the `CONFIG` block at the top of `rotarod_compare.py`, then run:

```bash
python rotarod_compare.py
```

Or using the PowerShell launcher:

```powershell
.\run_compare.ps1
```

## Configuration

All settings are in the `CONFIG` block at the top of `rotarod_compare.py`. Only this block ever needs to be edited.

```python
EXCEL_PATH   = "C:/Users/alan8/Desktop/rotarod test.xlsx"

SHEET_A      = "20260318 WT"   # Excel sheet name for Group A
LABEL_A      = "WT week10"     # Display label for Group A

SHEET_B      = "20260318 KO"   # Excel sheet name for Group B
LABEL_B      = "KO week10"     # Display label for Group B

ANALYSIS_MODE = "sex_split"    # See modes below

PLOT_TITLE   = ""              # Leave "" to auto-generate
OUTPUT_PNG   = ""              # Leave "" to auto-generate
OUTPUT_FOLDER = "results"      # Output folder (created automatically)

Y_AXIS_LIMIT = None            # e.g. (0, 450), or None to auto-scale
HEADER_ROW_IS_SECOND_ROW = True
```

## Analysis modes

| `ANALYSIS_MODE` | ANOVA | Plot |
|-----------------|-------|------|
| `"basic"` | 2-way (Group × Day) | 2 lines — one per group |
| `"sex_pooled"` | 3-way (Group × Day × Sex) | 2 lines — group means, sexes pooled |
| `"sex_split"` | 3-way (Group × Day × Sex) | 4 lines — WT-Female, WT-Male, KO-Female, KO-Male |

`"sex_pooled"` and `"sex_split"` both produce the same output files (see below).

## Output

Each run saves two PNG files to the `results/` folder:

| File | Contents |
|------|----------|
| `<name>.png` | Line plot with SEM error bars and significance stars (300 dpi) |
| `<name>_table.png` | Stats tables image: ANOVA results, per-day t-tests, sample counts (200 dpi) |

When `PLOT_TITLE` and `OUTPUT_PNG` are left empty, filenames are auto-generated from the sheet date, labels, and mode. The date prefix is extracted from `SHEET_A` (e.g. `"20260331 WT"` → `20260331`):

```
results/20260331_WT_week12_vs_KO_week12_sex_split.png
results/20260331_WT_week12_vs_KO_week12_sex_split_table.png
```

The stats table image includes (per mode):

| Section | `basic` | `sex_pooled` / `sex_split` |
|---------|---------|---------------------------|
| Sample counts by Group × Sex | — | ✓ |
| ANOVA table | 2-way | 3-way |
| Per-day Group A vs B t-test | ✓ | ✓ |
| Per-day Male vs Female t-test | — | ✓ |
