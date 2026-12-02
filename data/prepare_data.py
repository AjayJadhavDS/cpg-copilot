import numpy as np
import pandas as pd
from pathlib import Path

RAW, OUT = Path("data/raw"), Path("data/processed")
OUT.mkdir(exist_ok=True)

cal = pd.read_csv(RAW / "calendar.csv", parse_dates=["date"])
sales = pd.read_csv(RAW / "sales_train_evaluation.csv")
prices = pd.read_csv(RAW / "sell_prices.csv")

id_cols = ["item_id", "dept_id", "cat_id", "store_id", "state_id"]
for c in id_cols:
    sales[c] = sales[c].astype("category")
day_cols = [c for c in sales.columns if c.startswith("d_")][-365:]

# wide -> long
long = sales[id_cols + day_cols].melt(id_vars=id_cols, var_name="d", value_name="units")
long = long.merge(cal[["d", "date", "wm_yr_wk"]], on="d").drop(columns="d")
long = long.merge(prices, on=["store_id", "item_id", "wm_yr_wk"], how="left")
long["revenue"] = (long["units"] * long["sell_price"]).round(2)
long = long.drop(columns=["wm_yr_wk", "dept_id", "cat_id", "state_id"])
long.to_parquet(OUT / "sales_daily.parquet", index=False)

# dimension tables
products = sales[["item_id", "dept_id", "cat_id"]].drop_duplicates()
products.to_parquet(OUT / "products.parquet", index=False)

region = {"CA": "West", "TX": "South", "WI": "Midwest"}
stores = sales[["store_id", "state_id"]].drop_duplicates()
stores["region"] = stores["state_id"].map(region)
stores.to_parquet(OUT / "stores.parquet", index=False)

# synthetic inventory snapshot (M5 has no stock data)
last_date = long["date"].max()
recent = long[long["date"] > last_date - pd.Timedelta(days=28)]
avg = recent.groupby(["store_id", "item_id"], observed=True)["units"].mean().reset_index()
rng = np.random.default_rng(42)
avg["stock_on_hand"] = (avg["units"] * rng.uniform(2, 30, len(avg))).round().astype(int)
avg["snapshot_date"] = last_date
avg.drop(columns="units").to_parquet(OUT / "inventory.parquet", index=False)

print(long.shape, long["date"].min(), last_date)