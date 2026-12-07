"""
STEP 1 — CLEAN THE RAW SCRAPE
=============================

WHAT THIS SCRIPT DOES
---------------------
Reads the raw scraper output   -> data/aliexpress_games.csv
Turns messy text into numbers  -> price, orders, screen size, ...
Removes duplicates and junk
Writes one clean table         -> data/aliexpress_clean.csv

Every later script (correlation, prediction) reads ONLY the clean file.
That way the cleaning happens in exactly one place.

RUN IT FROM THE PROJECT ROOT:
    python analysis/01_clean_data.py


--------------------------------------------------------------------------------
THE IMPORTS, EXPLAINED
--------------------------------------------------------------------------------
Each `import` below brings in a tool. Nothing is "magic" — this is what each
tool is for:
"""

import re                        # "regular expressions": find patterns in text,
                                 # e.g. pull the number out of '4.3 inch'
import urllib.parse as urlparse  # split a URL into its pieces so we can read the
                                 # hidden query values (price, orders)
from pathlib import Path         # build file paths that work on Linux/Mac/Windows

import numpy as np               # gives us np.nan (the standard "missing value")
import pandas as pd              # tables: read CSV, add/filter columns, save CSV

"""
--------------------------------------------------------------------------------
WHY WE NEED urllib.parse AND re FOR THE PRICES
--------------------------------------------------------------------------------
The scraper saved price as display text, e.g.:

    "KSh3,372KSh3,372KSh 638.00saved"

That is hard to read correctly. But AliExpress also puts clean numbers in the
product URL. Example URL query:

    ?pdp_npi=6@dis!KES!4010.00!3372.00!...&pdp_ext_f=%7B%22order%22%3A%2270%22%7D

`urllib.parse` lets us read those two values, and `re` lets us pick out the
"order" number. So we get:
    original price = 4010.00
    current  price = 3372.00
    orders (sold)  = 70
"""

# ---------------------------------------------------------------------------
# SETTINGS — file locations. __file__ is this script; parents[1] is the
# project root (one level above the analysis/ folder).
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
RAW_CSV = ROOT / "data" / "aliexpress_games.csv"
CLEAN_CSV = ROOT / "data" / "aliexpress_clean.csv"

# Words that tell us a title is a real game console / handheld.
# If a title has none of these words, it is probably an accessory or junk.
IS_GAME_PRODUCT = r"game|console|retro|handheld|arcade|emulator|gaming"

# Words that tell us the item is clearly NOT a console we want to analyse.
NOT_A_CONSOLE = (
    r"laptop|notebook|microphone|webcam|chipset|foam core|screwdriver|"
    r"external ssd|\bhdd\b|car radio|earphone|headphone|storage bag"
)

# Brands we recognise. We only record yes/no ("is this a named brand?").
KNOWN_BRANDS = [
    "anbernic", "retroid", "trimui", "powkiddy", "gaminja",
    "miyoo", "ayaneo", "gpd", "nintendo", "sony", "sega",
]


# ---------------------------------------------------------------------------
# FUNCTION 1 — read the hidden numbers from one product URL
# ---------------------------------------------------------------------------
def parse_url(url: str) -> dict:
    """Return {'price', 'orig_price', 'orders'} taken from a product URL."""
    # Break the URL into parts; query is the "?a=1&b=2" part, already split.
    query = urlparse.parse_qs(urlparse.urlparse(url).query)

    result = {"price": np.nan, "orig_price": np.nan, "orders": np.nan}

    # pdp_npi is a "!"-separated string:
    #   6@dis ! KES ! 4010.00 ! 3372.00 ! ...
    #     [0]     [1]    [2]        [3]
    npi = query.get("pdp_npi", [""])[0].split("!")
    if len(npi) > 3:                       # only if the URL really has 4 parts
        try:
            result["orig_price"] = float(npi[2])   # price before discount
            result["price"] = float(npi[3])        # price now
        except ValueError:                          # a non-number -> stay NaN
            pass

    # pdp_ext_f is URL-encoded JSON: %7B%22order%22%3A%2270%22%7D
    # urlparse.unquote turns it back into: {"order":"70"}
    ext = urlparse.unquote(query.get("pdp_ext_f", ["{}"])[0])
    match = re.search(r'"order":"(\d+)"', ext)      # find digits after "order"
    if match:
        result["orders"] = int(match.group(1))       # units sold

    return result


# ---------------------------------------------------------------------------
# FUNCTION 2 — read specs out of the product title
# ---------------------------------------------------------------------------
def parse_title(title: str) -> dict:
    """Return numeric specs/flags found in one product title."""
    lower = title.lower()

    # Screen size: grab digits before inch, ", or ''. The (?<![\d.]) means
    # "do not start in the middle of a number", so 4.96'' gives 4.96 not 96.
    screen = re.search(r'(?<![\d.])(\d{1,2}(?:\.\d{1,2})?)\s*(?:inch|"|\'\')',
                       title, re.I)

    # Storage: a number followed by G or GB, e.g. 64GB, 128G, 32gb.
    storage = re.search(r'(?<![\d.])(\d{1,4})\s*G(?:B)?\b', title, re.I)

    # Built-in games: e.g. "Built-in 3000 Games", "10000+ Games", "620 games".
    games = re.search(
        r'(?:built[- ]?in\s*)?(\d{3,6})\s*(?:\+|plus)?\s*(?:classic\s*)?games',
        title, re.I,
    )

    return {
        # --- numbers we can do maths with ---
        "screen_in": float(screen.group(1)) if screen else np.nan,
        "storage_gb": int(storage.group(1)) if storage else np.nan,
        "built_in_games": float(games.group(1)) if games else np.nan,
        "title_len": len(title),                  # characters in the title
        "n_words": len(title.split()),            # words in the title

        # --- flags: 1 = yes, 0 = no (easy to correlate) ---
        "is_4k": int(bool(re.search(r"\b4k\b", title, re.I))),
        "wireless": int("wireless" in lower),
        "double_controller": int("double" in lower),
        "retro": int("retro" in lower),
        "handheld": int(bool(re.search(r"handheld|portable", lower))),
        "known_brand": int(any(brand in lower for brand in KNOWN_BRANDS)),
    }


# ---------------------------------------------------------------------------
# FUNCTION 3 — the whole cleaning pipeline
# ---------------------------------------------------------------------------
def main() -> None:
    # 1. Read the raw file into a pandas table (DataFrame).
    raw = pd.read_csv(RAW_CSV)
    n_raw = len(raw)

    # 2. Apply our two parsing functions to every row.
    #    .apply(...) runs the function once per row.
    #    .apply(pd.Series) turns the resulting dicts into separate columns.
    url_values = raw["url"].apply(parse_url).apply(pd.Series)
    title_values = raw["title"].apply(parse_title).apply(pd.Series)

    # 3. Join the new columns onto the old table.
    #    We drop the old text price/rating: price is replaced by a real number,
    #    rating is unusable because it is "N/A" in all 155 rows.
    df = pd.concat(
        [raw.drop(columns=["price", "rating"]), url_values, title_values],
        axis=1,
    )

    # 4. Create derived (calculated) columns.
    df["discount_pct"] = (
        (df["orig_price"] - df["price"]) / df["orig_price"] * 100
    )
    # log(price): a mathematical trick that makes skewed money data easier to
    # model. It is only used in the prediction step.
    df["log_price"] = np.log(df["price"])

    # 5. Remove duplicate products (same title appeared on two pages).
    df = df.drop_duplicates(subset="title").reset_index(drop=True)

    # 6. Keep only real game products, and drop obvious junk.
    looks_like_game = df["title"].str.contains(IS_GAME_PRODUCT,
                                               case=False, na=False)
    looks_like_junk = df["title"].str.contains(NOT_A_CONSOLE,
                                               case=False, na=False)
    clean = df[looks_like_game & ~looks_like_junk].reset_index(drop=True)

    # 7. Save the clean table for the next scripts.
    clean.to_csv(CLEAN_CSV, index=False)

    # 8. Print a short, human-readable summary.
    print("=" * 70)
    print("STEP 1 — CLEANING COMPLETE")
    print("=" * 70)
    print(f"Raw scraped rows ................ {n_raw}")
    print(f"After removing duplicate titles . {len(df)}")
    print(f"After removing non-console items  {len(clean)}")
    print()
    print("How much usable data each variable has:")
    for column in ["price", "orders", "screen_in", "storage_gb",
                   "built_in_games"]:
        print(f"  {column:<16} {clean[column].notna().sum():>3} rows")
    print()
    print(f"Saved clean dataset -> {CLEAN_CSV.relative_to(ROOT)}")
    print()
    print("COLUMN DICTIONARY (what each column in the clean file means):")
    print("  page_scraped      which search page the item came from (1-5)")
    print("  title             product name")
    print("  url               link to the product")
    print("  price             current price in KES (number, not text)")
    print("  orig_price        price before discount in KES")
    print("  orders            units sold (from the product URL)")
    print("  discount_pct      percent knocked off the original price")
    print("  screen_in         screen size in inches (blank if not stated)")
    print("  storage_gb        storage in GB (blank if not stated)")
    print("  built_in_games    number of games advertised (blank if none)")
    print("  is_4k             1 if title says 4K, else 0")
    print("  wireless          1 if title says wireless, else 0")
    print("  double_controller 1 if title says double controller, else 0")
    print("  retro             1 if title says retro, else 0")
    print("  handheld          1 if title says handheld/portable, else 0")
    print("  known_brand       1 if a recognised brand is named, else 0")
    print("  title_len         number of characters in the title")
    print("  n_words           number of words in the title")
    print("  log_price         log(price), used by the prediction model")


if __name__ == "__main__":
    # This line means: only run main() when the file is executed directly.
    main()
