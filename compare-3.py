"""
rotarod_compare_three_way_anova_plot_by_sex.py

Same stats as compare-2.py:
- 3-way ANOVA: Group × Day × Sex
- Per-day WT vs KO (Welch t-test, pooling sexes)
- Per-day Male vs Female within each group (Welch t-test)

But the plot shows **each sex separately**:
WT-Male, WT-Female, KO-Male, KO-Female across days with SEM error bars.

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
PLOT_TITLE = "Rotarod: WT vs KO (3-way ANOVA; plot split by Sex)"
OUTPUT_PNG = "20260318 WT week10_vs_KO week10_plot_by_sex.png"

# Optional: fix y-axis range. Leave as None to auto-scale from data.
Y_AXIS_LIMIT = None  # e.g. (0, 450) or None


def _normalize_sex(value: str) -> str:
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
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return "ns"


def three_way_anova_group_day_sex(df: pd.DataFrame):
    model = smf.ols("lat ~ C(Group) * C(Day) * C(Sex)", data=df).fit()
    table = anova_lm(model, typ=2)
    print("\n" + "=" * 70)
    print("3-way ANOVA (Group × Day × Sex)")
    print("=" * 70)
    print(table)
    for effect in table.index:
        p = table.loc[effect, "PR(>F)"]
        if pd.notna(p) and p < 0.05:
            print(f"  → {effect}: p = {p:.4f} {_p_to_stars(p)}")
    return model, table


def per_day_group_comparison(
    df: pd.DataFrame,
    group_a: str,
    group_b: str,
    day_order: list,
) -> pd.DataFrame:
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
    if day_order is None:
        day_order = sorted(df["Day"].unique(), key=lambda x: int(x.replace("Day", "")))
    if group_order is None:
        group_order = sorted(df["Group"].unique())

    rows = []
    for g in group_order:
        for day in day_order:
            a = df[
                (df["Group"] == g) & (df["Day"] == day) & (df["Sex"] == sex_a)
            ]["lat"].values
            b = df[
                (df["Group"] == g) & (df["Day"] == day) & (df["Sex"] == sex_b)
            ]["lat"].values
            if len(a) < 2 or len(b) < 2:
                rows.append({"Group": g, "Day": day, "p": np.nan, "sig": "—"})
                continue
            stat, p = stats.ttest_ind(a, b, equal_var=False)
            rows.append({"Group": g, "Day": day, "p": p, "sig": _p_to_stars(p)})
    return pd.DataFrame(rows)


def summarize_mean_sem_by_sex(df: pd.DataFrame, day_order=None, sex_order=None):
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


def _nice_ylim(data_max: float, margin_frac: float = 0.15) -> tuple:
    top = data_max * (1 + margin_frac)
    step = 60 if top > 200 else 30
    top = int(np.ceil(top / step) * step)
    return (0, max(top, 60))


def plot_group_sex_over_days(
    summary_df: pd.DataFrame,
    group_order: list,
    sex_order: list,
    day_order: list,
    title: str,
    out_png: str,
    y_lim=None,
):
    x = np.arange(len(day_order))
    fig, ax = plt.subplots(figsize=(8.2, 4.6))

    # two colors for groups; marker style for sex (easy to read)
    group_colors = {group_order[0]: "#1f77b4", group_order[1]: "#d62728"}  # blue/red
    sex_markers = {"Female": "o", "Male": "s"}
    sex_linestyles = {"Female": "-", "Male": "--"}

    for g in group_order:
        for sex in sex_order:
            s = summary_df[(summary_df["Group"] == g) & (summary_df["Sex"] == sex)]
            if len(s) == 0:
                continue
            s = s.set_index("Day").reindex(day_order)
            label = f"{g} - {sex}"
            ax.errorbar(
                x,
                s["mean_lat"].values,
                yerr=s["sem"].values,
                marker=sex_markers.get(str(sex), "o"),
                linestyle=sex_linestyles.get(str(sex), "-"),
                capsize=3,
                color=group_colors.get(g, None),
                label=label,
            )

    if y_lim is None:
        data_max = summary_df["mean_lat"].max() + (summary_df["sem"].max() or 0)
        y_lim = _nice_ylim(float(data_max))

    ax.set_xticks(x, day_order)
    ax.set_xlabel("Day")
    ax.set_ylabel("Latency (s)")
    ax.set_ylim(*y_lim)
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(frameon=False, ncol=2)
    if title:
        ax.set_title(title)

    fig.tight_layout()
    fig.savefig(out_png, dpi=200)
    print(f"Saved plot to: {out_png}")


def compare_two_sets_with_sex_plot_split(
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

    three_way_anova_group_day_sex(df)

    day_order = sorted(df["Day"].unique(), key=lambda x: int(x.replace("Day", "")))
    sex_order = [s for s in ["Female", "Male"] if s in df["Sex"].unique()]
    if len(sex_order) == 0:
        sex_order = sorted(df["Sex"].unique())

    # same printed tables as compare-2.py
    sig_df_group = per_day_group_comparison(df, label_a, label_b, day_order)
    print("\n" + "=" * 70)
    print("Per-day comparison (Welch t-test: " + label_a + " vs " + label_b + ")")
    print("  * p<0.05, ** p<0.01, *** p<0.001, ns = not significant")
    print("=" * 70)
    print(sig_df_group.to_string(index=False))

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

    summ = summarize_mean_sem_by_sex(df, day_order=day_order, sex_order=sex_order)
    plot_group_sex_over_days(
        summ,
        group_order=[label_a, label_b],
        sex_order=sex_order,
        day_order=day_order,
        title=title,
        out_png=out_png,
        y_lim=y_lim,
    )


if __name__ == "__main__":
    compare_two_sets_with_sex_plot_split(
        excel_path=EXCEL_PATH,
        sheet_a=SHEET_A,
        label_a=LABEL_A,
        sheet_b=SHEET_B,
        label_b=LABEL_B,
        title=PLOT_TITLE,
        out_png=OUTPUT_PNG,
        y_lim=Y_AXIS_LIMIT,
    )

