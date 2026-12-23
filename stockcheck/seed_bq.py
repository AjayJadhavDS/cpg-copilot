"""Create and fill the BigQuery tables (re-runnable: tables are replaced).  Run: python seed_bq.py"""
from google.cloud import bigquery
from bq import _client, DS

SUPPLIERS = [  # supplier_id, name, lead_time_days
    ("SUP1", "Fresh Dairy Co", 1),
    ("SUP2", "Metro Wholesale", 2),
    ("SUP3", "Gupta Traders", 3),
]
PRODUCTS = [  # product_id, name, stock, reorder_level, supplier_id, unit_price (INR)
    ("P01", "Milk 500ml",         4, 10, "SUP1", 26.0),
    ("P02", "Bread",             12, 10, "SUP1", 35.0),
    ("P03", "Eggs (tray of 30)",  2,  5, "SUP2", 180.0),
    ("P04", "Basmati Rice 1kg",  25, 10, "SUP2", 95.0),
    ("P05", "Sunflower Oil 1L",   6,  8, "SUP2", 130.0),
    ("P06", "Tea Powder 250g",   14, 10, "SUP3", 110.0),
    ("P07", "Sugar 1kg",          3,  8, "SUP3", 42.0),
    ("P08", "Masala Noodles",    40, 20, "SUP3", 12.0),
]

S = bigquery.SchemaField
TABLES = {
    "suppliers": ([S("supplier_id", "STRING"), S("name", "STRING"), S("lead_time_days", "INT64")], SUPPLIERS),
    "products": ([S("product_id", "STRING"), S("name", "STRING"), S("stock", "INT64"),
                  S("reorder_level", "INT64"), S("supplier_id", "STRING"), S("unit_price", "FLOAT64")], PRODUCTS),
}

for name, (schema, rows) in TABLES.items():
    cols = [f.name for f in schema]
    job = _client.load_table_from_json(
        [dict(zip(cols, r)) for r in rows], f"{DS}.{name}",
        job_config=bigquery.LoadJobConfig(schema=schema, write_disposition="WRITE_TRUNCATE"))
    job.result()
    print(f"{DS}.{name}: {len(rows)} rows loaded")
