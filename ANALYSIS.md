# Correlation & Prediction Analysis — AliExpress Video-Game Listings

This report answers the three assignment tasks using the scraped dataset in
`data/aliexpress_games.csv`:

1. **Correlate two or more variables** → Section 3
2. **Say which variables you are correlating, and why** → Section 2
3. **Apply a prediction on the work** → Section 4

Everything is produced by three short scripts in the `analysis/` folder, run
in order (see `analysis/README.md` for a beginner-friendly guide).

---

## 1. The data and a problem we had to fix

The scraper saved 155 rows with columns `page_scraped, title, price, rating, url`.
Two problems appeared as soon as we tried to analyse it:

| Problem | What we found | Fix |
| --- | --- | --- |
| `rating` is text, not a number | **All 155 rows are `N/A`** — AliExpress does not render ratings inside search cards | Rating cannot be used; we do not pretend it can |
| `price` is display text | e.g. `KSh3,372KSh3,372KSh 638.00saved` | Parse it into a number |
| Few numeric columns | Only `page_scraped` was numeric | Mine extra numbers from the URL |

**Key idea: the product URL already contains clean numbers.**
AliExpress appends two useful query parameters to every product link:

- `pdp_npi` → `6@dis!KES!4010.00!3372.00!...` = **original price 4,010** and
  **current price 3,372 KES**
- `pdp_ext_f` → URL-encoded JSON containing `"order":"70"` = **70 units sold**

So we recover two genuinely useful variables that the scraper missed:

- **`price`** — current selling price (KES)
- **`orig_price`** — pre-discount price (KES)
- **`orders`** — number of units sold (the closest thing we have to demand)
- **`discount_pct`** — derived as `(orig_price - price) / orig_price × 100`

We also read headline specs from the title: **screen size (inches)**,
**storage (GB)**, **number of built-in games**, plus flags for `4K`,
`wireless` and `known_brand`.

**Cleaning:** 9 rows were the same product listed twice (duplicate titles), and
26 rows were unrelated search results (a laptop, car radios, a microphone, a
screwdriver set, memory chips). Removing them leaves a clean population of
**120 video-game products**.

Dataset summary (after cleaning):

| Variable | n | min | median | max |
| --- | --- | --- | --- | --- |
| price (KES) | 120 | 448 | 3,908 | 26,722 |
| original price (KES) | 120 | 1,221 | 8,212 | 70,648 |
| discount % | 120 | 0 | 53.4 | 78.9 |
| orders (units sold) | 118 | 1 | 34.5 | 97,332 |
| screen size (inches) | 45 | 2.4 | 4.0 | 7.1 |
| storage (GB) | 33 | 2 | 64 | 500 |
| built-in games | 34 | 200 | 10,000 | 70,000 |

---

## 2. Which variables I correlated — and why

### Dependent variable: `price`

Price is the economic outcome we want to understand and predict. It is present
for every product and can be compared across listings.

### Independent variables — and the reasoning for each

| Variable | Why I expect it to matter | Hypothesis |
| --- | --- | --- |
| **`orders`** (units sold) | If shoppers are price-sensitive, cheaper listings should sell more. This tests the classic demand assumption. | Negative correlation with price |
| **`screen_in`** (screen inches) | Screen size is the most visible hardware upgrade; bigger panels cost more to make. | Positive correlation with price |
| **`built_in_games`** | In this niche the "X games built in" number is a headline selling point, so a bigger library may justify a higher price. | Positive correlation with price |
| **`storage_gb`** | More storage (64/128/256 GB) is a common premium tier. | Positive correlation with price |
| **`n_words`** (title length) | Longer titles often describe more features; a weak proxy for "more product". | Positive, but probably weak |
| **`orig_price`** | Control/sanity check: current price should track the pre-discount price. | Strong positive |

I deliberately chose variables that are **numeric, available for a reasonable
number of products, and economically meaningful**. That is why `rating` was
dropped (all missing) and why I did not use `page_scraped` (it is an artefact
of scraping, not a property of the product).

**Two correlation measures are reported:**

- **Spearman's rho** — rank correlation. This is the primary measure because
  price and orders are heavily skewed (one console has 97,332 orders while the
  median is 35) and because some specs are coarse/ordinal (64 vs 128 GB).
- **Pearson's r** — ordinary linear correlation, shown for comparison.

A result is called statistically significant when **p < 0.05**.

---

## 3. Correlation results

| Variables | n | Spearman rho | Pearson r | p-value | Significant? | Question |
| --- | ---: | ---: | ---: | ---: | :---: | --- |
| price ~ orders | 118 | **+0.05** | −0.01 | 0.584 | no | Do cheaper listings sell more? |
| price ~ screen size | 45 | **+0.41** | +0.47 | 0.0052 | **yes** | Does a bigger screen cost more? |
| price ~ built-in games | 34 | **+0.48** | +0.40 | 0.0038 | **yes** | Does a bigger games library cost more? |
| price ~ storage | 33 | +0.25 | +0.63 | 0.170 | no | Does more storage cost more? |
| price ~ title length | 120 | +0.05 | −0.02 | 0.598 | no | Do longer titles cost more? |
| discount % ~ original price | 120 | **+0.30** | +0.26 | 0.0007 | **yes** | Are expensive items discounted harder? |
| screen size ~ storage | 14 | −0.55 | −0.25 | 0.043 | yes | Are big screens paired with more storage? |
| price ~ original price | 120 | **+0.85** | +0.87 | 3×10⁻³⁵ | **yes** | Sanity check |

Charts: `analysis/figures/02_correlation_heatmap.png`,
`02_price_vs_screen.png`, `02_price_vs_games.png`, `02_price_vs_orders.png`.

### How to read the three headline results

**1. Bigger screens cost more — confirmed.**
`rho = +0.41` (p = 0.005) on 45 consoles. Screen size explains a moderate but
real part of the price. The fitted model says **each extra inch is associated
with about a 34% higher price** (e.g. a 3.5" console ≈ KES 3,000 vs a 5" ≈ KES
5,750).

**2. More built-in games cost more — confirmed.**
`rho = +0.48` (p = 0.004) on 34 products. Advertising 20,000 games instead of
500 goes with a meaningfully higher price. This is the strongest relationship
in the dataset.

**3. Cheap does not mean best-selling — no relationship.**
`rho = +0.05` (p = 0.58) between price and orders. With 118 products, there is
**no statistical evidence** that lower prices drive more sales on these search
results. The biggest sellers are specific popular models (e.g. the R36S with
97,332 orders), not the cheapest items. This is an important negative result:
price alone does not explain demand.

### Two traps worth mentioning in the write-up

- **Spearman vs Pearson can disagree.** For price ~ storage, Pearson = +0.63
  but Spearman = +0.25. A few very expensive, high-storage consoles pull the
  straight line up, while the ranking of typical products barely changes. This
  is exactly why the robust measure (Spearman) is the primary one.
- **Correlation is not causation.** Big screens correlating with price does not
  prove the screen *causes* the price — premium consoles tend to have both.

---

## 4. Prediction: can advertised specs predict price?

**Model.** Ordinary least-squares regression of **log(price)** on **screen size**
and **storage**. Price is modelled on a log scale because it is right-skewed
(a few luxury items would otherwise dominate the fit).

**Population.** The 45 consoles that state a screen size. This keeps the
products comparable and avoids heavy guessing with missing values.

**Validation.** 5-fold cross-validation: the model is trained on 80% of the
products and tested on the held-out 20%, five times. Reported errors are
therefore on products the model has *not* seen.

### Results

| Metric | Model | Naive baseline (always predict the median price) |
| --- | ---: | ---: |
| R² (log scale) | **0.138** | 0.000 |
| MAE | 2,741 KES | 2,729 KES |
| **Median absolute error** | **1,825 KES** | 2,330 KES |
| RMSE | 4,053 KES | — |

**Interpretation.** The model explains ~14% of the variation in (log) price.
On a *typical* console its error is about **1,825 KES**, which is **22% better
than always guessing the median**. The mean error (MAE) is no better than the
baseline because a handful of luxury 7-inch consoles are heavily
under-predicted — a limitation we should state, not hide.

### Example predictions

| Product profile | Predicted price |
| --- | ---: |
| Budget 2.8", 16 GB | **KES 2,148** |
| Typical 3.5", 64 GB | **KES 3,048** |
| Mid-range 4.0", 64 GB | **KES 3,536** |
| Premium 5.0", 128 GB | **KES 5,750** |

To predict a new listing, plug its screen size and storage into the fitted
model (the model object is built in `analysis/03_prediction.py`):

```python
import numpy as np

# screen_in, storage_gb of the product you want to price
new_product = [[4.0, 64]]

# `model` is the pipeline fitted inside 03_prediction.py
predicted_price = np.exp(model.predict(new_product))   # ~KES 3,536
```

### Why the score is only ~0.14 (and what would improve it)

The card text simply does not contain the main price drivers: **brand/model
reputation, chipset, build quality, screen technology and promotion timing**.
Adding brand flags to the model raises R² to about 0.22, but the sample is too
small for that to generalise confidently. To build a genuinely strong price
model you would scrape the **product detail page** for chipset, RAM, brand and
customer rating, and collect **more pages / more days** of data.

**Honest conclusion:** with the fields currently scraped, specs are useful for
*ranking* consoles (bigger screen / more games ⇒ more expensive) but not yet
for *accurate pricing*. That is a valid analytical finding, and it directly
motivates the next scraping iteration.

---

## 5. Limitations

- **Small, partial sample.** 5 pages of one search query, in one country
  (Kenya), on one day. Results may not generalise.
- **Missing specs.** Screen size is stated by only 45 of 120 consoles, storage
  by 33, game count by 34. More missingness = more uncertainty.
- **Orders ≠ revenue.** Units sold are not profit, and AliExpress order counts
  could be rounded or cumulative.
- **Display prices change.** Discounts and prices are promotional snapshots.
- **Unmeasured confounders.** Brand and model are the biggest missing price
  drivers.
- **Ethics.** Scraping must respect the site's `robots.txt` and Terms of
  Service; the scraper already uses low volume and pauses between pages.

---

## 6. How to reproduce, and how to adapt it for your submission

```bash
# one-time setup (pipenv is already used by the scraper)
pipenv install            # now includes scipy, scikit-learn, matplotlib, seaborn

# run the three steps in order
pipenv run python analysis/01_clean_data.py
pipenv run python analysis/02_correlation.py
pipenv run python analysis/03_prediction.py
```

Or with a local virtual environment:

```bash
uv venv .venv
uv pip install --python .venv/bin/python pandas numpy scipy scikit-learn matplotlib seaborn

.venv/bin/python analysis/01_clean_data.py
.venv/bin/python analysis/02_correlation.py
.venv/bin/python analysis/03_prediction.py
```

Generated files:

```
data/aliexpress_clean.csv              cleaned data with all numeric variables
data/price_predictions.csv             actual vs predicted price per console
analysis/results/correlation_results.csv  the correlation table
analysis/results/prediction_metrics.csv   the model scores
analysis/results/01_clean_data.txt     saved console output of each step
analysis/results/02_correlation.txt
analysis/results/03_prediction.txt
analysis/figures/*.png                 charts for the write-up
```

### If your lecturer wants the simplest possible version

Use **two variables only**: `screen_in` and `price`.

- Correlation: **r = 0.47, p = 0.005** (n = 45) → moderate positive relationship.
- Regression: price rises about **34% per extra inch**.
- Prediction: a **4-inch** console is predicted at about **KES 3,500**.

Everything in Sections 2–4 is just that idea extended to more variables, with
proper validation. You can present the simple version and mention the
multivariate version as an "extension".

### Suggested structure for your submission

1. **Introduction** — the dataset and why price is worth studying.
2. **Variables & hypotheses** — copy Section 2's table.
3. **Method** — Spearman/Pearson, significance threshold, log-price regression.
4. **Results** — the correlation table + 2–3 charts.
5. **Prediction** — the model table, the four example predictions, and the
   predicted-vs-actual chart.
6. **Discussion** — the three headline findings, plus the honest note that price
   is only partly predictable from card text.
7. **Limitations** — Section 5.
