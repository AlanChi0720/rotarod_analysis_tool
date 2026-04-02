"""
rotarod_compare_three_way_anova.py

Compare two groups (e.g. WT vs KO) from rotarod Excel sheets
using a **3-way ANOVA (Group × Day × Sex)**.

Assumes each sheet has columns:
- day  (trial day number)
- lat  (latency, seconds)
- sex  (M/F or Male/Female, case-insensitive)
"""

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
SHEET_A = "20260318 WT"
LABEL_A = "WT week10"

# Group B (e.g. KO)
SHEET_B = "20260318 KO"
LABEL_B = "KO week10"

# Output
PLOT_TITLE = "Rotarod: WT week10 vs KO week10 (3-way ANOVA with Sex)"
OUTPUT_PNG = "20260318_WT_week10_vs_KO_week10_sex.png"

# Optional: fix y-axis range. Leave as None to auto-scale from data.
# Example: (0, 450) if you want 0–450 s
Y_AXIS_LIMIT = None  # e.g. (0, 450) or None


def _normalize_sex(value: str) -> str:
    """Map various sex encodings to 'Male' or 'Female' where possible."""
    if value is None:
        return "Unknown"
    v = str(value).strip().lower()
    if v in {"m", "male", "1", "♂"}:
        return "Male"
    if v in {"f", "female", "0", "♀"}:
        return "Female"
    return v.capitalize() if v else "Unknown"


def load_rotarod_sheet(
    excel_path: str,
    sheet_name: str,
    group_label: str,
    day_col: str = "day",
    lat_col: str = "lat",
    sex_col: str = "sex",
    header_row_is_second_row: bool = True,
) -> pd.DataFrame:
    """
    Load one sheet and return standardized columns: Group, Day, Sex, lat.
    Latency is used as-is (no capping).
    """
    header = 1 if header_row_is_second_row else 0
    df = pd.read_excel(excel_path, sheet_name=sheet_name, header=header)

    df.columns = [str(c).strip().lower() for c in df.columns]

    needed = {day_col, lat_col, sex_col}
    if not needed.issubset(df.columns):
        raise ValueError(
            f"[{sheet_name}] Missing columns. Need {needed}. "
            f"Found: {df.columns.tolist()}"
        )

    df = df[[day_col, lat_col, sex_col]].copy()
    df[day_col] = pd.to_numeric(df[day_col], errors="coerce")
    df[lat_col] = pd.to_numeric(df[lat_col], errors="coerce")
    df = df.dropna(subset=[day_col, lat_col])

    df[day_col] = df[day_col].astype(int)
    df["Day"] = df[day_col].map(lambda d: f"Day{d}")
    df["Group"] = group_label
    df["Sex"] = df[sex_col].map(_normalize_sex)
    df = df.rename(columns={lat_col: "lat"})

    return df[["Group", "Day", "Sex", "lat"]]


def _p_to_stars(p: float) -> str:
    """Convert p-value to significance stars."""
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return "ns"


def per_day_group_comparison(
    df: pd.DataFrame,
    group_a: str,
    group_b: str,
    day_order: list,
) -> pd.DataFrame:
    """
    For each day, run Welch t-test (Group A vs B), pooling both sexes.
    """
    rows = []
    for day in day_order:
        a = df[(df["Group"] == group_a) & (df["Day"] == day)]["lat"].values
        b = df[(df["Group"] == group_b) & (df["Day"] == day)]["lat"].values
        if len(a) < 2 or len(b) < 2:
            rows.append({"Day": day, "p": np.nan, "sig": "—"})
            continue
        stat, p = stats.ttest_ind(a, b, equal_var=False)
        rows.append({"Day": day, "p": p, "sig": _p_to_stars(p)})
    return pd.DataFrame(rows)


def per_day_sex_comparison(
    df: pd.DataFrame,
    sex_a: str = "Male",
    sex_b: str = "Female",
    day_order: list = None,
    group_order: list = None,
) -> pd.DataFrame:
    """
    For each group and day, compare Male vs Female (Welch t-test).
    Returns table with Group, Day, p, sig.
    """
    if day_order is None:
        day_order = sorted(df["Day"].unique(), key=lambda x: int(x.replace("Day", "")))
    if group_order is None:
        group_order = sorted(df["Group"].unique())

    rows = []
    for g in group_order:
        for day in day_order:
            a = df[
                (df["Group"] == g)
                & (df["Day"] == day)
                & (df["Sex"] == sex_a)
            ]["lat"].values
            b = df[
                (df["Group"] == g)
                & (df["Day"] == day)
                & (df["Sex"] == sex_b)
            ]["lat"].values
            if len(a) < 2 or len(b) < 2:
                rows.append({"Group": g, "Day": day, "p": np.nan, "sig": "—"})
                continue
            stat, p = stats.ttest_ind(a, b, equal_var=False)
            rows.append({"Group": g, "Day": day, "p": p, "sig": _p_to_stars(p)})
    return pd.DataFrame(rows)


def three_way_anova_group_day_sex(df: pd.DataFrame):
    """3-way ANOVA: lat ~ Group * Day * Sex."""
    model = smf.ols("lat ~ C(Group) * C(Day) * C(Sex)", data=df).fit()
    table = anova_lm(model, typ=2)
    print("\n" + "=" * 70)
    print("3-way ANOVA (Group × Day × Sex)")
    print("=" * 70)
    print(table)
    # Highlight significant effects
    for effect in table.index:
        p = table.loc[effect, "PR(>F)"]
        if pd.notna(p) and p < 0.05:
            print(f"  → {effect}: p = {p:.4f} {_p_to_stars(p)}")
    return model, table


def summarize_mean_sem(df: pd.DataFrame, day_order=None) -> pd.DataFrame:
    out = (
        df.groupby(["Group", "Day"], as_index=False)
        .agg(mean_lat=("lat", "mean"), sd=("lat", "std"), n=("lat", "count"))
    )
    out["sem"] = out["sd"] / np.sqrt(out["n"])

    if day_order is None:
        days = sorted(out["Day"].unique(), key=lambda x: int(x.replace("Day", "")))
        day_order = days

    out["Day"] = pd.Categorical(out["Day"], categories=day_order, ordered=True)
    return out.sort_values(["Group", "Day"])


def _nice_ylim(data_max: float, margin_frac: float = 0.15) -> tuple:
    """Suggest y-axis limits from data (0 to a bit above max)."""
    top = data_max * (1 + margin_frac)
    # round to something readable
    step = 60 if top > 200 else 30
    top = int(np.ceil(top / step) * step)
    return (0, max(top, 60))


def plot_groups_over_days(
    summary_df: pd.DataFrame,
    group_order=None,
    day_order=None,
    title: str = "",
    out_png: str = "comparison.png",
    y_lim=None,
    sig_df: pd.DataFrame = None,
):
    if day_order is None:
        day_order = (
            list(summary_df["Day"].cat.categories)
            if hasattr(summary_df["Day"], "cat")
            else sorted(
                summary_df["Day"].unique(), key=lambda x: int(x.replace("Day", ""))
            )
        )

    if group_order is None:
        group_order = list(summary_df["Group"].unique())

    computed_ylim = y_lim is None
    if y_lim is None:
        data_max = summary_df["mean_lat"].max() + (summary_df["sem"].max() or 0)
        y_lim = _nice_ylim(data_max)
    # Reserve headroom for significance stars when we auto-scaled y
    if computed_ylim and sig_df is not None and len(sig_df) > 0:
        has_sig = sig_df["sig"].isin(["*", "**", "***"]).any()
        if has_sig:
            y_lim = (y_lim[0], y_lim[1] * 1.12)

    x = np.arange(len(day_order))
    fig, ax = plt.subplots(figsize=(7, 4.2))

    for g in group_order:
        s = (
            summary_df[summary_df["Group"] == g]
            .set_index("Day")
            .reindex(day_order)
        )
        ax.errorbar(
            x,
            s["mean_lat"].values,
            yerr=s["sem"].values,
            marker="o",
            linestyle="-",
            capsize=3,
            label=g,
        )

    # Draw significance stars above each day (group comparison)
    if sig_df is not None and len(sig_df) > 0:
        for i, day in enumerate(day_order):
            row = sig_df[sig_df["Day"] == day]
            if len(row) == 0 or row["sig"].iloc[0] in ("ns", "—"):
                continue
            sig = row["sig"].iloc[0]
            # Position star above the higher mean+sem for this day
            day_vals = summary_df[summary_df["Day"] == day]
            top = (day_vals["mean_lat"] + day_vals["sem"]).max()
            y_plot = top + (y_lim[1] - y_lim[0]) * 0.04
            ax.text(i, y_plot, sig, ha="center", va="bottom", fontsize=10)

    ax.set_xticks(x, day_order)
    ax.set_xlabel("Day")
    ax.set_ylabel("Latency (s)")
    ax.set_ylim(*y_lim)
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(frameon=False)

    if title:
        ax.set_title(title)

    fig.tight_layout()
    fig.savefig(out_png, dpi=200)
    print(f"Saved plot to: {out_png}")


def compare_two_sets_with_sex(
    excel_path: str,
    sheet_a: str,
    label_a: str,
    sheet_b: str,
    label_b: str,
    title: str,
    out_png: str,
    y_lim=None,
):
    df_a = load_rotarod_sheet(excel_path, sheet_a, label_a)
    df_b = load_rotarod_sheet(excel_path, sheet_b, label_b)
    df = pd.concat([df_a, df_b], ignore_index=True)

    print("\n" + "=" * 70)
    print("Sample counts by Group and Sex")
    print("=" * 70)
    print(df.groupby(["Group", "Sex"])["lat"].count())

    # 3-way ANOVA (Group × Day × Sex)
    three_way_anova_group_day_sex(df)

    day_order = sorted(df["Day"].unique(), key=lambda x: int(x.replace("Day", "")))
    summ = summarize_mean_sem(df, day_order=day_order)

    # Per-day comparison (Welch t-test) Group A vs Group B (pooling sexes)
    sig_df_group = per_day_group_comparison(df, label_a, label_b, day_order)
    print("\n" + "=" * 70)
    print("Per-day comparison (Welch t-test: " + label_a + " vs " + label_b + ")")
    print("  * p<0.05, ** p<0.01, *** p<0.001, ns = not significant")
    print("=" * 70)
    print(sig_df_group.to_string(index=False))

    # Per-day, per-group Male vs Female comparison
    sex_sig_df = per_day_sex_comparison(
        df,
        sex_a="Male",
        sex_b="Female",
        day_order=day_order,
        group_order=[label_a, label_b],
    )
    print("\n" + "=" * 70)
    print("Per-day, per-group comparison (Male vs Female)")
    print("  * p<0.05, ** p<0.01, *** p<0.001, ns = not significant")
    print("=" * 70)
    print(sex_sig_df.to_string(index=False))

    plot_groups_over_days(
        summ,
        group_order=[label_a, label_b],
        day_order=day_order,
        title=title,
        out_png=out_png,
        y_lim=y_lim,
        sig_df=sig_df_group,
    )


if __name__ == "__main__":
    compare_two_sets_with_sex(
        excel_path=EXCEL_PATH,
        sheet_a=SHEET_A,
        label_a=LABEL_A,
        sheet_b=SHEET_B,
        label_b=LABEL_B,
        title=PLOT_TITLE,
        out_png=OUTPUT_PNG,
        y_lim=Y_AXIS_LIMIT,
    )

