"""
STEP 3 — PREDICTION
===================

WHAT THIS SCRIPT DOES
---------------------
Reads the clean table        -> data/aliexpress_clean.csv
Fits a model that predicts   price from screen size + storage
Tests the model honestly     with 5-fold cross-validation
Predicts prices for examples
Saves predictions            -> data/price_predictions.csv
Saves a chart                -> analysis/figures/03_predicted_vs_actual.png

It does NOT change the clean data. It learns from it.

RUN IT FROM THE PROJECT ROOT (after step 1):
    python analysis/03_prediction.py


--------------------------------------------------------------------------------
THE IMPORTS, EXPLAINED
--------------------------------------------------------------------------------
"""

from pathlib import Path          # file paths that work on any OS

import numpy as np                # log/exp maths and "missing value" handling
import pandas as pd               # read the clean table

import matplotlib                 # charting library
matplotlib.use("Agg")             # save images instead of opening a window
import matplotlib.pyplot as plt   # plotting commands

# scikit-learn ("sklearn") is the machine-learning toolbox.
from sklearn.impute import SimpleImputer          # fills missing numbers
from sklearn.linear_model import LinearRegression  # fits a straight-line model
from sklearn.metrics import (
    mean_absolute_error,          # average error, in KES
    mean_squared_error,           # squared error (used to get RMSE)
    median_absolute_error,        # "typical" error, robust to outliers
    r2_score,                     # how much variation the model explains (0-1)
)
from sklearn.model_selection import KFold, cross_val_predict  # honest testing
from sklearn.pipeline import Pipeline              # chain the steps together
from sklearn.preprocessing import StandardScaler   # put features on same scale

"""
--------------------------------------------------------------------------------
WHAT EACH PIECE DOES (in plain words)
--------------------------------------------------------------------------------
SimpleImputer      Some products do not state storage. It replaces blanks with
                   the median storage, so the model still runs.
StandardScaler     Puts screen size and storage on the same scale, so neither
                   one dominates just because its numbers are bigger.
LinearRegression   Finds the best straight line: predicted log(price) =
                   a + b1*screen + b2*storage.
KFold              Splits the 45 consoles into 5 groups; trains on 4 and tests
                   on the 1 left out, then rotates. This proves the model works
                   on products it has never seen.
Pipeline           Runs "impute -> scale -> regress" as one tidy object.
R2                 Fraction of price variation explained. 1.0 = perfect,
                   0.0 = no better than guessing the average.
MAE / MedAE        Average / typical size of the prediction error, in KES.
                   MedAE is more useful here because a few luxury items are
                   extremely expensive and inflate the average.
--------------------------------------------------------------------------------
WHY WE PREDICT log(price) INSTEAD OF price
--------------------------------------------------------------------------------
Prices are skewed: most consoles cost 2,000-6,000 KES but a few cost 26,000.
A straight line would be dragged toward the expensive items. Log(price)
squashes the big values, giving a fairer model. We convert back with np.exp()
to report predictions in KES.
"""

# ---------------------------------------------------------------------------
# PATHS
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
CLEAN_CSV = ROOT / "data" / "aliexpress_clean.csv"
PREDICTIONS_CSV = ROOT / "data" / "price_predictions.csv"
RESULTS_DIR = ROOT / "analysis" / "results"
FIGURES_DIR = ROOT / "analysis" / "figures"

# The two specs we use as inputs (features). Both are numbers we trust.
FEATURES = ["screen_in", "storage_gb"]

RANDOM_STATE = 42   # fixed seed: makes the split repeatable for anyone running it


# ---------------------------------------------------------------------------
# FUNCTION 1 — build the model
# ---------------------------------------------------------------------------
def build_model() -> Pipeline:
    """Create the impute -> scale -> linear-regression pipeline."""
    return Pipeline([
        ("impute", SimpleImputer(strategy="median")),  # fill blanks with median
        ("scale", StandardScaler()),                   # equalise scales
        ("regress", LinearRegression()),               # fit the line
    ])


# ---------------------------------------------------------------------------
# FUNCTION 2 — train, test, and predict
# ---------------------------------------------------------------------------
def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(CLEAN_CSV)

    # Only consoles that actually state a screen size, so the input exists.
    data = df[df["screen_in"].notna()].copy()

    X = data[FEATURES]           # inputs: screen size + storage
    y = np.log(data["price"])    # target: log of the price

    # --- Honest test: train on 80%, test on the 20% left out, five times. ---
    cross_validation = KFold(n_splits=5, shuffle=True,
                             random_state=RANDOM_STATE)
    model = build_model()
    predicted_log = cross_val_predict(model, X, y, cv=cross_validation)
    predicted_price = np.exp(predicted_log)     # back to KES

    # --- Score the model -------------------------------------------------
    r2 = r2_score(y, predicted_log)             # on the log scale
    mae = mean_absolute_error(data["price"], predicted_price)
    medae = median_absolute_error(data["price"], predicted_price)
    rmse = mean_squared_error(data["price"], predicted_price) ** 0.5

    # Baseline = what you get by always guessing the median price.
    # A useful model must beat this.
    baseline_mae = mean_absolute_error(
        data["price"], np.full(len(data), data["price"].median())
    )
    baseline_medae = median_absolute_error(
        data["price"], np.full(len(data), data["price"].median())
    )

    # --- Train once on all rows, so we can read the results and predict ---
    final_model = model.fit(X, y)

    # A separate one-input model, only to explain screen size in plain words.
    screen_only = LinearRegression().fit(
        data[["screen_in"]], np.log(data["price"])
    )
    percent_per_inch = np.exp(screen_only.coef_[0]) - 1

    # --- Predict prices for example products -----------------------------
    examples = pd.DataFrame([
        {"description": "Budget 2.8in, 16GB",
         "screen_in": 2.8, "storage_gb": 16},
        {"description": "Typical 3.5in, 64GB",
         "screen_in": 3.5, "storage_gb": 64},
        {"description": "Mid-range 4.0in, 64GB",
         "screen_in": 4.0, "storage_gb": 64},
        {"description": "Premium 5.0in, 128GB",
         "screen_in": 5.0, "storage_gb": 128},
    ])
    examples["predicted_price"] = np.exp(final_model.predict(examples[FEATURES]))

    # --- Save per-product predictions ------------------------------------
    output = data[["title", "price", "screen_in", "storage_gb"]].copy()
    output["predicted_price"] = predicted_price
    output["error"] = output["predicted_price"] - output["price"]
    output.to_csv(PREDICTIONS_CSV, index=False)

    # --- Save the scores as a small report table -------------------------
    scores = pd.DataFrame({
        "metric": ["r2_log", "mae", "medae", "rmse",
                   "baseline_mae", "baseline_medae", "n_products"],
        "value": [round(r2, 3), round(mae), round(medae), round(rmse),
                  round(baseline_mae), round(baseline_medae), len(data)],
    })
    scores.to_csv(RESULTS_DIR / "prediction_metrics.csv", index=False)

    # --- Chart: predicted vs actual --------------------------------------
    fig, ax = plt.subplots(figsize=(6.5, 6))
    ax.scatter(output["price"], output["predicted_price"],
               alpha=0.75, edgecolor="white", s=68)

    low = min(output["price"].min(), output["predicted_price"].min())
    high = max(output["price"].max(), output["predicted_price"].max())
    ax.plot([low, high], [low, high], "--", color="grey",
            label="perfect prediction")

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Actual price (KES)")
    ax.set_ylabel("Predicted price (KES)")
    ax.set_title(f"Predicted vs actual price (5-fold CV)\nR² = {r2:.2f}")
    ax.legend()
    ax.grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "03_predicted_vs_actual.png", dpi=150)
    plt.close()

    # --- Print the report ------------------------------------------------
    print("=" * 70)
    print("STEP 3 — PREDICTION RESULTS")
    print("=" * 70)
    print(f"Products used ................... {len(data)} consoles with a screen size")
    print(f"Inputs (features) ............... {', '.join(FEATURES)}")
    print(f"Target .......................... log(price)")
    print()
    print("5-fold cross-validation (tested on unseen products):")
    print(f"  R² (log scale) ................ {r2:+.3f}")
    print(f"  MAE (average error) ........... {mae:,.0f} KES")
    print(f"  MedAE (typical error) ......... {medae:,.0f} KES")
    print(f"  RMSE .......................... {rmse:,.0f} KES")
    print(f"  Baseline MAE .................. {baseline_mae:,.0f} KES")
    print(f"  Baseline MedAE ................ {baseline_medae:,.0f} KES")
    print()
    print("How to read this:")
    print(f"  R² = {r2:.2f} means the model explains about {r2:.0%} of price variation.")
    print(f"  A typical prediction is off by about {medae:,.0f} KES")
    print(f"  (versus {baseline_medae:,.0f} KES if we always guessed the median).")
    print(f"  MAE is bigger than MedAE because a few luxury consoles are")
    print(f"  under-predicted — an honest limitation, not a hidden one.")
    print()
    print(f"Screen size, in plain words: each extra inch is associated with")
    print(f"about {percent_per_inch:+.0%} higher price.")
    print()
    print("Example predictions:")
    for _, row in examples.iterrows():
        print(f"  {row['description']:<28} -> {row['predicted_price']:,.0f} KES")
    print()
    print(f"Saved predictions -> {PREDICTIONS_CSV.relative_to(ROOT)}")
    print(f"Saved scores      -> {(RESULTS_DIR / 'prediction_metrics.csv').relative_to(ROOT)}")
    print(f"Saved chart       -> {(FIGURES_DIR / '03_predicted_vs_actual.png').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
