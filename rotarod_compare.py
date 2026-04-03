"""
rotarod_compare.py

Single unified script replacing compare.py, compare-2.py, and compare-3.py.
Set ANALYSIS_MODE in the CONFIG section to choose what to run.
"""

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats
import statsmodels.formula.api as smf
from statsmodels.stats.anova import anova_lm


# =============================================================================
# CONFIG — edit only this section
# =============================================================================
EXCEL_PATH = "C:/Users/alan8/Desktop/rotarod test.xlsx"

# Group A (e.g. WT)
SHEET_A = "20260331 WT"
LABEL_A = "WT week12"

# Group B (e.g. KO)
SHEET_B = "20260331 KO"
LABEL_B = "KO week12"

# Analysis mode — pick one:
#   "basic"      — 2-way ANOVA (Group × Day), no sex column required, 2-line plot
#   "sex_pooled" — 3-way ANOVA (Group × Day × Sex), 2-line plot (sexes pooled)
#   "sex_split"  — 3-way ANOVA (Group × Day × Sex), 4-line plot (split by sex)
ANALYSIS_MODE = "sex_split"

# Plot title. Leave as "" to auto-generate from labels + mode.
PLOT_TITLE = ""

# Output PNG filename. Leave as "" to auto-generate from labels + mode.
OUTPUT_PNG = ""

# Output folder — created automatically if it does not exist.
OUTPUT_FOLDER = "results"

# Y-axis limits. Leave as None to auto-scale from data.
# Example: (0, 450)
Y_AXIS_LIMIT = None

# Set to True if row 0 of each sheet is a title/description row
# and the actual column headers are on row 1.
# Set to False if row 0 is the column header row.
HEADER_ROW_IS_SECOND_ROW = True
# =============================================================================


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def _normalize_sex(value) -> str:
    """Map various sex encodings to 'Male' or 'Female'."""
    if value is None:
        return "Unknown"
    v = str(value).strip().lower()
    if v in {"m", "male", "1", "♂"}:
        return "Male"
    if v in {"f", "female", "0", "♀"}:
        return "Female"
    return v.capitalize() if v else "Unknown"


def _p_to_stars(p: float) -> str:
    """Convert p-value to significance stars."""
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return "ns"


def _nice_ylim(data_max: float, margin_frac: float = 0.15) -> tuple:
    """Return a clean y-axis upper limit from 0 to a bit above data_max."""
    top = data_max * (1 + margin_frac)
    step = 60 if top > 200 else 30
    top = int(np.ceil(top / step) * step)
    return (0, max(top, 60))


def _slugify(text: str) -> str:
    """Convert a label to a filename-safe slug, e.g. 'WT week10' → 'WT_week10'."""
    return text.strip().replace(" ", "_").replace("/", "-")


def _build_title(label_a: str, label_b: str, mode: str, override: str) -> str:
    """Return PLOT_TITLE if set, otherwise auto-generate from labels and mode."""
    if override.strip():
        return override
    mode_desc = {
        "basic":      "2-way ANOVA",
        "sex_pooled": "3-way ANOVA with Sex (pooled plot)",
        "sex_split":  "3-way ANOVA with Sex (sex-split plot)",
    }
    return f"Rotarod: {label_a} vs {label_b} — {mode_desc.get(mode, mode)}"


def _build_output_path(label_a: str, label_b: str, mode: str, folder: str, override: str, date_prefix: str = "") -> str:
    """Return full output path. Creates folder if needed. Uses override or auto-name."""
    os.makedirs(folder, exist_ok=True)
    if override.strip():
        filename = override.strip()
    else:
        base = f"{_slugify(label_a)}_vs_{_slugify(label_b)}_{mode}.png"
        filename = f"{date_prefix}_{base}" if date_prefix else base
    return os.path.join(folder, filename)


def _format_anova_table(table: pd.DataFrame) -> pd.DataFrame:
    """Prepare a statsmodels ANOVA table for display (reset index, round numbers)."""
    t = table.reset_index().rename(columns={
        "index": "Effect",
        "sum_sq": "SS",
        "df": "df",
        "F": "F",
        "PR(>F)": "p",
    })
    keep = [c for c in ["Effect", "SS", "df", "F", "p"] if c in t.columns]
    t = t[keep].copy()
    for col, fmt in [("SS", "{:.1f}"), ("F", "{:.3f}"), ("p", "{:.4f}")]:
        if col in t.columns:
            t[col] = t[col].apply(lambda v: fmt.format(v) if pd.notna(v) else "—")
    if "df" in t.columns:
        t["df"] = t["df"].apply(lambda v: f"{v:.1f}" if pd.notna(v) else "—")
    return t


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_rotarod_sheet(
    excel_path: str,
    sheet_name: str,
    group_label: str,
    day_col: str = "day",
    lat_col: str = "lat",
    sex_col: str = "sex",
    load_sex: bool = False,
    header_row_is_second_row: bool = True,
) -> pd.DataFrame:
    """
    Load one Excel sheet and return a standardized DataFrame.

    Returns columns [Group, Day, lat] when load_sex=False,
    or [Group, Day, Sex, lat] when load_sex=True.
    """
    header = 1 if header_row_is_second_row else 0
    df = pd.read_excel(excel_path, sheet_name=sheet_name, header=header)
    df.columns = [str(c).strip().lower() for c in df.columns]

    needed = {day_col, lat_col}
    if load_sex:
        needed.add(sex_col)
    if not needed.issubset(df.columns):
        raise ValueError(
            f"[{sheet_name}] Missing columns. Need {needed}. "
            f"Found: {df.columns.tolist()}"
        )

    cols = [day_col, lat_col] + ([sex_col] if load_sex else [])
    df = df[cols].copy()

    df[day_col] = pd.to_numeric(df[day_col], errors="coerce")
    df[lat_col] = pd.to_numeric(df[lat_col], errors="coerce")
    df = df.dropna(subset=[day_col, lat_col])

    df[day_col] = df[day_col].astype(int)
    df["Day"] = df[day_col].map(lambda d: f"Day{d}")
    df["Group"] = group_label
    df = df.rename(columns={lat_col: "lat"})

    if load_sex:
        df["Sex"] = df[sex_col].map(_normalize_sex)
        return df[["Group", "Day", "Sex", "lat"]]
    return df[["Group", "Day", "lat"]]


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------

def two_way_anova_group_day(df: pd.DataFrame):
    """2-way ANOVA: lat ~ Group * Day."""
    model = smf.ols("lat ~ C(Group) * C(Day)", data=df).fit()
    table = anova_lm(model, typ=2)
    return model, table


def three_way_anova_group_day_sex(df: pd.DataFrame):
    """3-way ANOVA: lat ~ Group * Day * Sex."""
    model = smf.ols("lat ~ C(Group) * C(Day) * C(Sex)", data=df).fit()
    table = anova_lm(model, typ=2)
    return model, table


def per_day_group_comparison(
    df: pd.DataFrame,
    group_a: str,
    group_b: str,
    day_order: list,
) -> pd.DataFrame:
    """Welch t-test between group_a and group_b for each day (sexes pooled)."""
    rows = []
    for day in day_order:
        a = df[(df["Group"] == group_a) & (df["Day"] == day)]["lat"].values
        b = df[(df["Group"] == group_b) & (df["Day"] == day)]["lat"].values
        if len(a) < 2 or len(b) < 2:
            rows.append({"Day": day, "p": np.nan, "sig": "—"})
            continue
        _, p = stats.ttest_ind(a, b, equal_var=False)
        rows.append({"Day": day, "p": p, "sig": _p_to_stars(p)})
    return pd.DataFrame(rows)


def per_day_sex_comparison(
    df: pd.DataFrame,
    sex_a: str = "Male",
    sex_b: str = "Female",
    day_order: list = None,
    group_order: list = None,
) -> pd.DataFrame:
    """Welch t-test between sex_a and sex_b within each group and day."""
    if day_order is None:
        day_order = sorted(df["Day"].unique(), key=lambda x: int(x.replace("Day", "")))
    if group_order is None:
        group_order = sorted(df["Group"].unique())

    rows = []
    for g in group_order:
        for day in day_order:
            a = df[(df["Group"] == g) & (df["Day"] == day) & (df["Sex"] == sex_a)]["lat"].values
            b = df[(df["Group"] == g) & (df["Day"] == day) & (df["Sex"] == sex_b)]["lat"].values
            if len(a) < 2 or len(b) < 2:
                print(
                    f"  [WARNING] per_day_sex_comparison: insufficient data for "
                    f"Group={g!r}, Day={day} — "
                    f"n({sex_a})={len(a)}, n({sex_b})={len(b)}. Skipping t-test."
                )
                rows.append({"Group": g, "Day": day, "p": np.nan, "sig": "—"})
                continue
            _, p = stats.ttest_ind(a, b, equal_var=False)
            rows.append({"Group": g, "Day": day, "p": p, "sig": _p_to_stars(p)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Summarization
# ---------------------------------------------------------------------------

def summarize_mean_sem(df: pd.DataFrame, day_order=None) -> pd.DataFrame:
    """Mean ± SEM per Group × Day (sexes pooled)."""
    out = (
        df.groupby(["Group", "Day"], as_index=False)
        .agg(mean_lat=("lat", "mean"), sd=("lat", "std"), n=("lat", "count"))
    )
    out["sem"] = out["sd"] / np.sqrt(out["n"])

    if day_order is None:
        day_order = sorted(out["Day"].unique(), key=lambda x: int(x.replace("Day", "")))
    out["Day"] = pd.Categorical(out["Day"], categories=day_order, ordered=True)
    return out.sort_values(["Group", "Day"])


def summarize_mean_sem_by_sex(df: pd.DataFrame, day_order=None, sex_order=None) -> pd.DataFrame:
    """Mean ± SEM per Group × Sex × Day."""
    out = (
        df.groupby(["Group", "Sex", "Day"], as_index=False)
        .agg(mean_lat=("lat", "mean"), sd=("lat", "std"), n=("lat", "count"))
    )
    out["sem"] = out["sd"] / np.sqrt(out["n"])

    if day_order is None:
        day_order = sorted(out["Day"].unique(), key=lambda x: int(x.replace("Day", "")))
    out["Day"] = pd.Categorical(out["Day"], categories=day_order, ordered=True)

    if sex_order is None:
        preferred = ["Female", "Male"]
        existing = [s for s in preferred if s in out["Sex"].unique()]
        rest = [s for s in sorted(out["Sex"].unique()) if s not in existing]
        sex_order = existing + rest
    out["Sex"] = pd.Categorical(out["Sex"], categories=sex_order, ordered=True)

    return out.sort_values(["Group", "Sex", "Day"])


# ---------------------------------------------------------------------------
# Plots
# ---------------------------------------------------------------------------

def plot_groups_over_days(
    summary_df: pd.DataFrame,
    group_order=None,
    day_order=None,
    title: str = "",
    out_png: str = "comparison.png",
    y_lim=None,
    sig_df: pd.DataFrame = None,
):
    """2-line plot: one line per group, with SEM error bars and significance stars."""
    if day_order is None:
        day_order = (
            list(summary_df["Day"].cat.categories)
            if hasattr(summary_df["Day"], "cat")
            else sorted(summary_df["Day"].unique(), key=lambda x: int(x.replace("Day", "")))
        )
    if group_order is None:
        group_order = list(summary_df["Group"].unique())

    computed_ylim = y_lim is None
    if y_lim is None:
        data_max = summary_df["mean_lat"].max() + (summary_df["sem"].max() or 0)
        y_lim = _nice_ylim(data_max)
    if computed_ylim and sig_df is not None and len(sig_df) > 0:
        if sig_df["sig"].isin(["*", "**", "***"]).any():
            y_lim = (y_lim[0], y_lim[1] * 1.12)

    x = np.arange(len(day_order))
    fig, ax = plt.subplots(figsize=(8, 4.8))

    for g in group_order:
        s = summary_df[summary_df["Group"] == g].set_index("Day").reindex(day_order)
        ax.errorbar(
            x, s["mean_lat"].values, yerr=s["sem"].values,
            marker="o", linestyle="-", capsize=3, label=g,
        )

    if sig_df is not None and len(sig_df) > 0:
        for i, day in enumerate(day_order):
            row = sig_df[sig_df["Day"] == day]
            if len(row) == 0 or row["sig"].iloc[0] in ("ns", "—"):
                continue
            sig = row["sig"].iloc[0]
            day_vals = summary_df[summary_df["Day"] == day]
            top = (day_vals["mean_lat"] + day_vals["sem"]).max()
            y_plot = top + (y_lim[1] - y_lim[0]) * 0.04
            ax.text(i, y_plot, sig, ha="center", va="bottom", fontsize=11)

    ax.set_xticks(x, day_order)
    ax.set_xlabel("Day", fontsize=12)
    ax.set_ylabel("Latency (s)", fontsize=12)
    ax.tick_params(labelsize=10)
    ax.set_ylim(*y_lim)
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(frameon=False)
    if title:
        ax.set_title(title)

    fig.tight_layout()
    fig.savefig(out_png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved plot to: {out_png}")


def plot_group_sex_over_days(
    summary_df: pd.DataFrame,
    group_order: list,
    sex_order: list,
    day_order: list,
    title: str,
    out_png: str,
    y_lim=None,
):
    """4-line plot: one line per Group × Sex combination, with SEM error bars."""
    # Compute y_lim before drawing so the limit is established from data
    if y_lim is None:
        data_max = summary_df["mean_lat"].max() + (summary_df["sem"].max() or 0)
        y_lim = _nice_ylim(float(data_max))

    x = np.arange(len(day_order))
    fig, ax = plt.subplots(figsize=(9, 5))

    group_colors = {group_order[0]: "#1f77b4", group_order[1]: "#d62728"}
    sex_markers = {"Female": "o", "Male": "s"}
    sex_linestyles = {"Female": "-", "Male": "--"}

    for g in group_order:
        for sex in sex_order:
            s = summary_df[(summary_df["Group"] == g) & (summary_df["Sex"] == sex)]
            if len(s) == 0:
                continue
            s = s.set_index("Day").reindex(day_order)
            ax.errorbar(
                x, s["mean_lat"].values, yerr=s["sem"].values,
                marker=sex_markers.get(str(sex), "o"),
                linestyle=sex_linestyles.get(str(sex), "-"),
                capsize=3,
                color=group_colors.get(g, None),
                label=f"{g} - {sex}",
            )

    ax.set_xticks(x, day_order)
    ax.set_xlabel("Day", fontsize=12)
    ax.set_ylabel("Latency (s)", fontsize=12)
    ax.tick_params(labelsize=10)
    ax.set_ylim(*y_lim)
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(frameon=False, ncol=2)
    if title:
        ax.set_title(title)

    fig.tight_layout()
    fig.savefig(out_png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved plot to: {out_png}")


def save_stats_table_png(sections: list, out_png: str):
    """Render a list of (title, DataFrame) sections as a stacked table image.

    Saves to out_png with '.png' replaced by '_table.png'.
    """
    stem = out_png[:-4] if out_png.endswith(".png") else out_png
    table_png = stem + "_table.png"

    n = len(sections)
    fig = plt.figure(figsize=(10, 2.2 * n + 0.6))

    for i, (heading, df) in enumerate(sections):
        ax = fig.add_subplot(n, 1, i + 1)
        ax.axis("off")
        ax.set_title(heading, fontsize=9, fontweight="bold", loc="left", pad=4)

        col_labels = list(df.columns)
        cell_text = [[str(v) for v in row] for row in df.itertuples(index=False)]
        tbl = ax.table(
            cellText=cell_text,
            colLabels=col_labels,
            loc="center",
            cellLoc="center",
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(8)
        tbl.auto_set_column_width(range(len(col_labels)))
        for j in range(len(col_labels)):
            tbl[0, j].set_facecolor("#d0d8e8")
            tbl[0, j].set_text_props(fontweight="bold")

    fig.tight_layout(pad=1.2)
    fig.savefig(table_png, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved stats table to: {table_png}")


# ---------------------------------------------------------------------------
# Analysis orchestration
# ---------------------------------------------------------------------------

def run_basic(
    excel_path, sheet_a, label_a, sheet_b, label_b,
    title, out_png, y_lim, header_row_is_second_row,
):
    """2-way ANOVA (Group × Day). No sex column needed."""
    df_a = load_rotarod_sheet(excel_path, sheet_a, label_a,
                               load_sex=False, header_row_is_second_row=header_row_is_second_row)
    df_b = load_rotarod_sheet(excel_path, sheet_b, label_b,
                               load_sex=False, header_row_is_second_row=header_row_is_second_row)
    df = pd.concat([df_a, df_b], ignore_index=True)

    _, anova_tbl = two_way_anova_group_day(df)

    day_order = sorted(df["Day"].unique(), key=lambda x: int(x.replace("Day", "")))
    summ = summarize_mean_sem(df, day_order=day_order)

    sig_df = per_day_group_comparison(df, label_a, label_b, day_order)

    sections = [
        ("2-way ANOVA (Group × Day)", _format_anova_table(anova_tbl)),
        (f"Per-day Welch t-test: {label_a} vs {label_b}  (* p<0.05  ** p<0.01  *** p<0.001)", sig_df),
    ]
    save_stats_table_png(sections, out_png)

    plot_groups_over_days(
        summ, group_order=[label_a, label_b], day_order=day_order,
        title=title, out_png=out_png, y_lim=y_lim, sig_df=sig_df,
    )


def run_sex_pooled(
    excel_path, sheet_a, label_a, sheet_b, label_b,
    title, out_png, y_lim, header_row_is_second_row,
):
    """3-way ANOVA (Group × Day × Sex). Plot shows group means (sexes pooled)."""
    df_a = load_rotarod_sheet(excel_path, sheet_a, label_a,
                               load_sex=True, header_row_is_second_row=header_row_is_second_row)
    df_b = load_rotarod_sheet(excel_path, sheet_b, label_b,
                               load_sex=True, header_row_is_second_row=header_row_is_second_row)
    df = pd.concat([df_a, df_b], ignore_index=True)

    counts_df = df.groupby(["Group", "Sex"])["lat"].count().reset_index(name="n")
    _, anova_tbl = three_way_anova_group_day_sex(df)

    day_order = sorted(df["Day"].unique(), key=lambda x: int(x.replace("Day", "")))
    summ = summarize_mean_sem(df, day_order=day_order)

    sig_df_group = per_day_group_comparison(df, label_a, label_b, day_order)
    sex_sig_df = per_day_sex_comparison(
        df, sex_a="Male", sex_b="Female",
        day_order=day_order, group_order=[label_a, label_b],
    )

    sections = [
        ("Sample counts", counts_df),
        ("3-way ANOVA (Group × Day × Sex)", _format_anova_table(anova_tbl)),
        (f"Per-day Welch t-test: {label_a} vs {label_b}  (* p<0.05  ** p<0.01  *** p<0.001)", sig_df_group),
        ("Per-day Male vs Female t-test  (* p<0.05  ** p<0.01  *** p<0.001)", sex_sig_df),
    ]
    save_stats_table_png(sections, out_png)

    plot_groups_over_days(
        summ, group_order=[label_a, label_b], day_order=day_order,
        title=title, out_png=out_png, y_lim=y_lim, sig_df=sig_df_group,
    )


def run_sex_split(
    excel_path, sheet_a, label_a, sheet_b, label_b,
    title, out_png, y_lim, header_row_is_second_row,
):
    """3-way ANOVA (Group × Day × Sex). Plot shows all four Group × Sex lines."""
    df_a = load_rotarod_sheet(excel_path, sheet_a, label_a,
                               load_sex=True, header_row_is_second_row=header_row_is_second_row)
    df_b = load_rotarod_sheet(excel_path, sheet_b, label_b,
                               load_sex=True, header_row_is_second_row=header_row_is_second_row)
    df = pd.concat([df_a, df_b], ignore_index=True)

    counts_df = df.groupby(["Group", "Sex"])["lat"].count().reset_index(name="n")
    _, anova_tbl = three_way_anova_group_day_sex(df)

    day_order = sorted(df["Day"].unique(), key=lambda x: int(x.replace("Day", "")))
    sex_order = [s for s in ["Female", "Male"] if s in df["Sex"].unique()]
    if not sex_order:
        sex_order = sorted(df["Sex"].unique())

    sig_df_group = per_day_group_comparison(df, label_a, label_b, day_order)
    sex_sig_df = per_day_sex_comparison(
        df, sex_a="Male", sex_b="Female",
        day_order=day_order, group_order=[label_a, label_b],
    )

    sections = [
        ("Sample counts", counts_df),
        ("3-way ANOVA (Group × Day × Sex)", _format_anova_table(anova_tbl)),
        (f"Per-day Welch t-test: {label_a} vs {label_b}  (* p<0.05  ** p<0.01  *** p<0.001)", sig_df_group),
        ("Per-day Male vs Female t-test  (* p<0.05  ** p<0.01  *** p<0.001)", sex_sig_df),
    ]
    save_stats_table_png(sections, out_png)

    summ = summarize_mean_sem_by_sex(df, day_order=day_order, sex_order=sex_order)
    plot_group_sex_over_days(
        summ, group_order=[label_a, label_b], sex_order=sex_order,
        day_order=day_order, title=title, out_png=out_png, y_lim=y_lim,
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    _title = _build_title(LABEL_A, LABEL_B, ANALYSIS_MODE, PLOT_TITLE)
    _sheet_a_parts = SHEET_A.split()
    _date_prefix = _sheet_a_parts[0] if _sheet_a_parts and _sheet_a_parts[0].isdigit() else ""
    _out_png = _build_output_path(LABEL_A, LABEL_B, ANALYSIS_MODE, OUTPUT_FOLDER, OUTPUT_PNG, date_prefix=_date_prefix)

    _common = dict(
        excel_path=EXCEL_PATH,
        sheet_a=SHEET_A,
        label_a=LABEL_A,
        sheet_b=SHEET_B,
        label_b=LABEL_B,
        title=_title,
        out_png=_out_png,
        y_lim=Y_AXIS_LIMIT,
        header_row_is_second_row=HEADER_ROW_IS_SECOND_ROW,
    )

    if ANALYSIS_MODE == "basic":
        run_basic(**_common)
    elif ANALYSIS_MODE == "sex_pooled":
        run_sex_pooled(**_common)
    elif ANALYSIS_MODE == "sex_split":
        run_sex_split(**_common)
    else:
        raise ValueError(
            f"Unknown ANALYSIS_MODE: {ANALYSIS_MODE!r}. "
            f"Choose 'basic', 'sex_pooled', or 'sex_split'."
        )
