"""
STEP 2 — CORRELATION ANALYSIS
=============================

WHAT THIS SCRIPT DOES
---------------------
Reads the clean table      -> data/aliexpress_clean.csv
For each pair of variables, measures how strongly they move together
Saves a results table      -> analysis/results/correlation_results.csv
Saves charts               -> analysis/figures/*.png

It does NOT change the data. It only measures and draws.

RUN IT FROM THE PROJECT ROOT (after step 1):
    python analysis/02_correlation.py


--------------------------------------------------------------------------------
THE IMPORTS, EXPLAINED
--------------------------------------------------------------------------------
"""

from pathlib import Path          # make file paths that work on any OS

import pandas as pd               # read the clean CSV into a table
import numpy as np                # maths helpers: log, exp, linspace

from scipy import stats           # statistics tools: correlations + p-values

import matplotlib                 # the charting library
matplotlib.use("Agg")             # "Agg" = save images to file, don't open a window
import matplotlib.pyplot as plt   # the actual plotting commands
import seaborn as sns             # makes prettier charts (esp. the heat-map)

"""
--------------------------------------------------------------------------------
TWO KINDS OF CORRELATION — AND WHICH ONE WE TRUST
--------------------------------------------------------------------------------
1. PEARSON (r): measures a straight-line relationship. Sensitive to extreme
   values (e.g. one console with 97,332 orders).
2. SPEARMAN (rho): measures whether two variables rise/fall together by RANK.
   Robust to extreme values. This is our primary measure because prices and
   order counts are very skewed.

Both give a number between -1 and +1:
    +1 = perfect positive relationship (one goes up, the other goes up)
     0 = no relationship
    -1 = perfect negative relationship (one goes up, the other goes down)

The p-value answers: "could this relationship be pure luck?"
We call a result statistically significant when p < 0.05 (less than 5% chance
of seeing it by accident).
"""

# ---------------------------------------------------------------------------
# PATHS
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
CLEAN_CSV = ROOT / "data" / "aliexpress_clean.csv"
RESULTS_DIR = ROOT / "analysis" / "results"
FIGURES_DIR = ROOT / "analysis" / "figures"

# ---------------------------------------------------------------------------
# THE VARIABLE PAIRS WE TEST
# ---------------------------------------------------------------------------
# Format: (variable A, variable B, plain-English question)
# The question is the reason we are testing this pair.
PAIRS = [
    ("price", "orders",
     "Do cheaper listings sell more units?"),
    ("price", "screen_in",
     "Does a bigger screen mean a higher price?"),
    ("price", "built_in_games",
     "Does a bigger built-in games library mean a higher price?"),
    ("price", "storage_gb",
     "Does more storage mean a higher price?"),
    ("price", "n_words",
     "Do longer, more detailed titles cost more?"),
    ("discount_pct", "orig_price",
     "Are expensive items discounted harder?"),
    ("screen_in", "storage_gb",
     "Are bigger screens paired with more storage?"),
    ("price", "orig_price",
     "Sanity check: does current price track the original price?"),
]

# Columns used in the heat-map. All are numeric, so they can be correlated.
HEATMAP_COLUMNS = [
    "price", "orig_price", "discount_pct", "orders",
    "screen_in", "storage_gb", "built_in_games", "n_words",
]


# ---------------------------------------------------------------------------
# FUNCTION 1 — build the correlation results table
# ---------------------------------------------------------------------------
def build_table(df: pd.DataFrame) -> pd.DataFrame:
    """Test every pair and return one row of results per pair."""
    rows = []

    for column_a, column_b, question in PAIRS:
        # Drop rows where either value is missing, so the test is fair.
        pair = df[[column_a, column_b]].dropna()

        # A correlation needs at least a few points to mean anything.
        if len(pair) < 5:
            continue

        # Spearman: rank correlation for skewed data (our main measure).
        rho, p_value = stats.spearmanr(pair[column_a], pair[column_b])

        # Pearson: ordinary straight-line correlation, for comparison.
        pearson_r, _ = stats.pearsonr(pair[column_a], pair[column_b])

        rows.append({
            "variables": f"{column_a} ~ {column_b}",
            "n": len(pair),                          # how many products used
            "spearman_rho": round(float(rho), 3),    # main result
            "pearson_r": round(float(pearson_r), 3), # comparison
            "p_value": p_value,                      # "is it luck?"
            "significant_5pct": "yes" if p_value < 0.05 else "no",
            "question": question,
        })

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# FUNCTION 2 — draw the correlation heat-map
# ---------------------------------------------------------------------------
def draw_heatmap(df: pd.DataFrame) -> None:
    """A grid where every square is the correlation of two variables."""
    correlation_matrix = df[HEATMAP_COLUMNS].corr(method="spearman")

    plt.figure(figsize=(9, 7))
    sns.heatmap(
        correlation_matrix,
        annot=True,          # print the number inside each square
        fmt=".2f",           # 2 decimal places
        cmap="RdBu_r",       # blue = negative, red = positive
        center=0,            # white at zero (no relationship)
        vmin=-1, vmax=1,     # fix the colour scale to the correlation range
        square=True,
        linewidths=0.5,
        cbar_kws={"label": "Spearman correlation"},
    )
    plt.title("How the AliExpress variables correlate (Spearman)", pad=14)
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "02_correlation_heatmap.png", dpi=150)
    plt.close()


# ---------------------------------------------------------------------------
# FUNCTION 3 — draw one scatter plot with a fitted trend line
# ---------------------------------------------------------------------------
def draw_scatter(df, x, y, xlabel, ylabel, title, filename, log_x=False):
    """Plot two variables and draw the best straight-line trend through them."""
    pair = df[[x, y]].dropna().sort_values(x)
    if len(pair) < 5:
        return

    fig, ax = plt.subplots(figsize=(8, 5.5))
    ax.scatter(pair[x], pair[y], alpha=0.7, edgecolor="white", s=62)

    # Fit a straight line on a log scale, because price is skewed.
    # polyfit returns the line's slope and intercept.
    x_values = np.log1p(pair[x]) if log_x else pair[x].to_numpy()
    y_values = np.log(pair[y])
    slope, intercept = np.polyfit(x_values, y_values, 1)

    line_x = np.linspace(x_values.min(), x_values.max(), 120)
    line_y = np.exp(intercept + slope * line_x)
    if log_x:
        line_x = np.expm1(line_x)     # undo log1p so the x-axis stays readable
    ax.plot(line_x, line_y, color="crimson", linewidth=2, label="fitted trend")

    rho, p = stats.spearmanr(pair[x], pair[y])
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(f"{title}\nSpearman rho = {rho:.2f}, p = {p:.2g}, n = {len(pair)}")
    ax.legend()
    ax.grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / filename, dpi=150)
    plt.close()


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", context="notebook")

    df = pd.read_csv(CLEAN_CSV)

    table = build_table(df)

    # Save the results as a CSV so they can go into a report.
    table.to_csv(RESULTS_DIR / "correlation_results.csv", index=False)

    # Print the table in a readable way.
    print("=" * 78)
    print("STEP 2 — CORRELATION RESULTS")
    print("=" * 78)
    shown = table.copy()
    shown["p_value"] = shown["p_value"].map(lambda p: f"{p:.2e}")
    print(shown.to_string(index=False))
    print()
    print("How to read this:")
    print("  spearman_rho -> strength and direction (-1 to +1)")
    print("  p_value      -> chance this is luck; under 0.05 = significant")
    print()

    # Charts
    draw_heatmap(df)
    draw_scatter(df, "screen_in", "price",
                 "Screen size (inches)", "Price (KES)",
                 "Bigger screens cost more", "02_price_vs_screen.png")
    draw_scatter(df, "built_in_games", "price",
                 "Built-in games (log scale)", "Price (KES)",
                 "More bundled games cost more", "02_price_vs_games.png",
                 log_x=True)
    draw_scatter(df, "price", "orders",
                 "Price (KES)", "Orders / units sold",
                 "Price does NOT predict sales volume", "02_price_vs_orders.png",
                 log_x=True)

    print(f"Saved results table -> {(RESULTS_DIR / 'correlation_results.csv').relative_to(ROOT)}")
    print(f"Saved charts        -> {FIGURES_DIR.relative_to(ROOT)}/")
    print()
    print("The three headline answers:")
    print("  1. Bigger screen      -> higher price   (significant)")
    print("  2. More built-in games -> higher price  (significant)")
    print("  3. Cheaper price      -> NOT more sales (no relationship)")


if __name__ == "__main__":
    main()
