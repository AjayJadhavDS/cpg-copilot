import numpy as np
import pandas as pd
from datetime import date, timedelta
from pathlib import Path

OUT = Path("data/processed")
OUT.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(7)          # fixed seed = same data every run

END = date.today() - timedelta(days=1)  # last full day = yesterday
DAYS = 90
dates = [END - timedelta(days=i) for i in range(DAYS - 1, -1, -1)]

products = pd.DataFrame([
    ("P01", "Masala Noodles 70g",     "Food",                  14, 40),
    ("P02", "Basmati Rice 1kg",       "Food",                 110, 15),
    ("P03", "Sunflower Oil 1L",       "Food",                 160, 20),
    ("P04", "Tea Powder 250g",        "Beverages",            120, 12),
    ("P05", "Glucose Biscuits 200g",  "Food",                  25, 35),
    ("P06", "Detergent Powder 1kg",   "Home & Personal Care",  95, 10),
    ("P07", "Toothpaste 100g",        "Home & Personal Care",  55, 14),
    ("P08", "Bath Soap 75g",          "Home & Personal Care",  38, 25),
], columns=["product_id", "product_name", "category", "price", "base_units"])

stores = pd.DataFrame([
    ("S01", "Pune-Wakad",     "Pune",   "Pune",   1.0),
    ("S02", "Pune-Kothrud",   "Pune",   "Pune",   0.8),
    ("S03", "Mumbai-Andheri", "Mumbai", "Mumbai", 1.3),
    ("S04", "Mumbai-Thane",   "Thane",  "Mumbai", 1.1),
    ("S05", "Nashik",         "Nashik", "Pune",   0.6),
], columns=["store_id", "store_name", "city", "region", "size_factor"])

DIWALI = (date(2026, 11, 1), date(2026, 11, 8))

# ---- daily sales ----
rows = []
for d in dates:
    day_factor = 1.3 if d.weekday() >= 5 else 1.0          # weekend uplift
    if DIWALI[0] <= d <= DIWALI[1]:
        day_factor *= 1.5                                   # festive spike
    for s in stores.itertuples():
        for p in products.itertuples():
            units = int(rng.poisson(p.base_units * s.size_factor * day_factor))
            rows.append((d, s.store_id, p.product_id, units, p.price, units * p.price))

sales = pd.DataFrame(rows, columns=["date", "store_id", "product_id", "units", "price", "revenue"])

# ---- inventory snapshot (with 3 planted problems) ----
recent = sales[sales["date"] > END - timedelta(days=28)]
inv = recent.groupby(["store_id", "product_id"])["units"].mean().reset_index(name="velocity")
inv["days_cover"] = rng.uniform(8, 25, len(inv))
planted = {("S03", "P01"): 2.0,   # Andheri noodles   -> CRITICAL
           ("S01", "P04"): 1.5,   # Wakad tea          -> CRITICAL
           ("S05", "P06"): 5.0}   # Nashik detergent   -> LOW
for (s, p), dc in planted.items():
    inv.loc[(inv.store_id == s) & (inv.product_id == p), "days_cover"] = dc
inv["stock_on_hand"] = (inv["velocity"] * inv["days_cover"]).round().astype(int)
inv["snapshot_date"] = END
inventory = inv[["store_id", "product_id", "stock_on_hand", "snapshot_date"]]

# ---- save (parquet for BigQuery, csv to open in Excel) ----
tables = {
    "sales_daily": sales,
    "products": products.drop(columns="base_units"),
    "stores": stores.drop(columns="size_factor"),
    "inventory": inventory,
}
for name, df in tables.items():
    df.to_parquet(OUT / f"{name}.parquet", index=False)
    df.to_csv(OUT / f"{name}.csv", index=False)
    print(f"{name:12s} {len(df):>5} rows")
print("Data from", dates[0], "to", END)