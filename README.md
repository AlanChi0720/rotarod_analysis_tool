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

`"sex_pooled"` and `"sex_split"` produce the same console output:
1. Sample counts by Group × Sex
2. 3-way ANOVA table with significant effects highlighted
3. Per-day Group A vs Group B t-test table
4. Per-day Male vs Female t-test table (within each group)

## Output

All plots are saved to the `results/` folder as 300 dpi PNG files.

When `PLOT_TITLE` and `OUTPUT_PNG` are left empty, names are auto-generated from the labels and mode, e.g.:

```
results/WT_week10_vs_KO_week10_sex_split.png
```
