# `analysis/` — what is in this folder and how it works

This folder contains the analysis, split into **three small scripts that run in
order**. Each script does one job, so you can read and explain them separately.

```
analysis/
├── 01_clean_data.py     # messy scrape  -> clean table  (data/aliexpress_clean.csv)
├── 02_correlation.py    # clean table   -> correlation results + charts
├── 03_prediction.py     # clean table   -> price model + predictions
├── figures/             # charts created by steps 2 and 3
├── results/             # tables / text results created by the scripts
└── README.md            # this file
```

The important rule: **only `01_clean_data.py` touches the raw scrape.** Steps 2
and 3 read the clean file. That means the cleaning happens in one place and the
analysis is repeatable.

---

## Run everything

From the project root:

```bash
# Step 1 — clean the raw scrape
python analysis/01_clean_data.py

# Step 2 — correlation
python analysis/02_correlation.py

# Step 3 — prediction
python analysis/03_prediction.py
```

If you use the project's virtual environment (`.venv`), use
`.venv/bin/python` instead of `python`. With pipenv, use `pipenv run python`.

To also save the printed output as a text file (on Linux/macOS):

```bash
python analysis/01_clean_data.py | tee analysis/results/01_clean_data.txt
python analysis/02_correlation.py | tee analysis/results/02_correlation.txt
python analysis/03_prediction.py  | tee analysis/results/03_prediction.txt
```

---

## Step 1 — `01_clean_data.py`

**Input:** `data/aliexpress_games.csv` (the raw scraper output)
**Output:** `data/aliexpress_clean.csv`

The raw file is hard to analyse because:

- `rating` is `N/A` for all 155 rows, so it cannot be used.
- `price` is display text like `KSh3,372KSh3,372KSh 638.00saved`.
- There were only two numeric columns.

The script fixes this by:

1. Reading clean numbers that AliExpress hides in the product URL:
   - `price` — current price in KES
   - `orig_price` — price before discount (KES)
   - `orders` — units sold
2. Reading specs out of the title:
   - `screen_in`, `storage_gb`, `built_in_games`
   - flags (1/0) for `is_4k`, `wireless`, `double_controller`, `retro`,
     `handheld`, `known_brand`
3. Calculating:
   - `discount_pct` = `(orig_price - price) / orig_price * 100`
   - `log_price` = `log(price)` (used by the prediction)
4. Removing duplicate titles and non-console junk (laptops, car radios,
   microphones, memory chips, etc.).

The script prints a **column dictionary**, so you always know what each column
means. Key numbers: 155 raw rows → 120 real products → 45 with a stated screen
size.

---

## Step 2 — `02_correlation.py`

**Input:** `data/aliexpress_clean.csv`
**Outputs:**
- `analysis/results/correlation_results.csv`
- `analysis/figures/02_correlation_heatmap.png`
- `analysis/figures/02_price_vs_screen.png`
- `analysis/figures/02_price_vs_games.png`
- `analysis/figures/02_price_vs_orders.png`

It measures how pairs of numbers move together.

| Term | Meaning |
| --- | --- |
| **Spearman's rho** | Relationship based on *rank*. From −1 to +1. Robust to outliers. **This is the main measure used.** |
| **Pearson's r** | Relationship based on a straight line. Also −1 to +1, but easily distorted by extreme values. |
| **p-value** | The chance the result is luck. Less than 0.05 = statistically significant. |
| **n** | How many products were used for that pair (blank values are skipped). |

The three results to remember:

1. **Bigger screen → higher price** (rho ≈ +0.41, p = 0.005)
2. **More built-in games → higher price** (rho ≈ +0.48, p = 0.004)
3. **Cheaper price → NOT more sales** (rho ≈ +0.05, p = 0.58)

---

## Step 3 — `03_prediction.py`

**Input:** `data/aliexpress_clean.csv`
**Outputs:**
- `data/price_predictions.csv`
- `analysis/results/prediction_metrics.csv`
- `analysis/figures/03_predicted_vs_actual.png`

It trains a model that predicts price from **screen size** and **storage**.

| Term | Meaning |
| --- | --- |
| **R²** | How much of the price variation the model explains. 1 = perfect, 0 = useless. |
| **MAE** | Average prediction error in KES. |
| **MedAE** | Typical (median) prediction error in KES. Better when a few items are extreme. |
| **Cross-validation** | Train on 80% of products, test on the 20% left out, repeat 5 times. Proves the model works on unseen products. |
| **Baseline** | "Always guess the median price." A model is only useful if it beats this. |

Results on the 45 consoles that state a screen size:

- **R² ≈ 0.14** → the two specs explain about 14% of price differences.
- **MedAE ≈ 1,825 KES** vs **2,330 KES** for the baseline → about 22% better on
  a typical product.
- Each extra inch is associated with about **+34%** in price.
- Example: a 4.0-inch, 64 GB console is predicted at about **KES 3,536**.

The modest R² is an honest finding: price depends heavily on brand, model and
build quality, which are not in the search-card text.

---

## Where the written answers are

The assignment write-up is in [`../ANALYSIS.md`](../ANALYSIS.md): which
variables were chosen and why, the correlation results, the prediction, and the
limitations.
