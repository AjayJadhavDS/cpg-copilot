import os
from datetime import timedelta
from fastmcp import FastMCP
from google.cloud import bigquery
import math

PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "groovy-facet-516516-v8")
DS = f"{PROJECT}.cpg"
VELOCITY_DAYS = 28
CRITICAL_DAYS, LOW_DAYS = 3, 7

bq = bigquery.Client(project=PROJECT)
mcp = FastMCP("cpg-inventory")


def _run(sql: str, params: list | None = None) -> list[dict]:
    cfg = bigquery.QueryJobConfig(query_parameters=params or [])
    return [dict(r) for r in bq.query(sql, job_config=cfg).result()]


def _p(name, typ, value):
    return bigquery.ScalarQueryParameter(name, typ, value)


# CHANGED: "today" is read from the data, not hard-coded
AS_OF = _run(f"SELECT MAX(date) AS d FROM `{DS}.sales_daily`")[0]["d"]


def _status(days):
    if days is None:
        return "NO_SALES"
    return "CRITICAL" if days < CRITICAL_DAYS else "LOW" if days < LOW_DAYS else "OK"


def _stock_rows(product_id: str | None = None, store_id: str | None = None) -> list[dict]:
    filters = ""
    params = [_p("start", "DATE", AS_OF - timedelta(days=VELOCITY_DAYS)),   # CHANGED: DATE type
              _p("end", "DATE", AS_OF)]
    if product_id:
        filters += " AND i.product_id = @product_id"
        params.append(_p("product_id", "STRING", product_id))
    if store_id:
        filters += " AND i.store_id = @store_id"
        params.append(_p("store_id", "STRING", store_id))

    sql = f"""
    WITH v AS (
      SELECT store_id, product_id, SUM(units) / {VELOCITY_DAYS} AS velocity
      FROM `{DS}.sales_daily`
      WHERE date > @start AND date <= @end
      GROUP BY 1, 2
    )
    SELECT SELECT st.store_name, st.city, p.product_name, i.store_id, i.product_id,
           i.stock_on_hand,
           ROUND(v.velocity, 1) AS velocity,
           ROUND(SAFE_DIVIDE(i.stock_on_hand, v.velocity), 1) AS days_of_cover
    FROM `{DS}.inventory` i
    JOIN v USING (store_id, product_id)
    JOIN `{DS}.stores` st USING (store_id)
    JOIN `{DS}.products` p USING (product_id)
    WHERE TRUE {filters}
    ORDER BY days_of_cover
    """
    rows = _run(sql, params)
    for r in rows:
        r["status"] = _status(r["days_of_cover"])
    return rows


@mcp.tool
def get_stock_status(store_id: str, product_id: str) -> dict:
    """Stock on hand, 28-day sales velocity, days of cover and status
    (CRITICAL < 3 days, LOW < 7 days, OK) for one product in one store.
    IDs look like store S01..S05 and product P01..P08."""
    rows = _stock_rows(product_id, store_id)
    return rows[0] if rows else {"error": f"No data for {product_id} in {store_id}"}


@mcp.tool
def find_low_stock(max_days_of_cover: float = 3.0, product_id: str | None = None) -> list[dict]:
    """Store-product pairs with fewer days of cover than the threshold.
    Leave product_id empty to check ALL products in ALL stores.
    Use 3 for CRITICAL only, 7 to include LOW."""
    return [r for r in _stock_rows(product_id)
            if r["days_of_cover"] is not None and r["days_of_cover"] < max_days_of_cover]


@mcp.tool
def forecast_demand(store_id: str, product_id: str, days: int = 7) -> dict:
    """Forecast daily unit demand for the next N days (max 28) using
    day-of-week averages from the last 8 weeks."""
    days = min(max(days, 1), 28)
    rows = _run(f"""
        SELECT EXTRACT(DAYOFWEEK FROM date) AS dow, AVG(units) AS avg_units
        FROM `{DS}.sales_daily`
        WHERE date > @start AND date <= @end
          AND store_id = @store_id AND product_id = @product_id
        GROUP BY dow""",
        [_p("start", "DATE", AS_OF - timedelta(days=56)), _p("end", "DATE", AS_OF),
         _p("store_id", "STRING", store_id), _p("product_id", "STRING", product_id)])
    by_dow = {r["dow"]: r["avg_units"] for r in rows}
    daily = []
    for i in range(1, days + 1):
        d = AS_OF + timedelta(days=i)
        bq_dow = (d.isoweekday() % 7) + 1          # BigQuery: Sunday=1 ... Saturday=7
        daily.append({"date": str(d), "units": round(by_dow.get(bq_dow, 0), 1)})
    return {"store_id": store_id, "product_id": product_id,
            "method": "8-week day-of-week average",
            "total_units": round(sum(x["units"] for x in daily), 1), "daily": daily}


# ---- Replenishment rules (mirror data/policies/replenishment_sop.md) ----
TARGET_COVER_DAYS = 14
CASE_SIZES = {"P01": 96, "P02": 10, "P03": 12, "P04": 24,
              "P05": 48, "P06": 12, "P07": 36, "P08": 72}
STANDARD_LEAD = "3 days"
EMERGENCY_LEAD = {"Nashik": "48 hours"}          # everyone else: 24 hours


@mcp.tool
def suggest_reorder(store_id: str, product_id: str) -> dict:
    """Recommend a reorder for one product in one store, following the
    replenishment SOP: order type (NONE / STANDARD / EMERGENCY), cases and
    units to order (to reach 14 days of cover, rounded up to full cases),
    lead time and approval needed."""
    rows = _stock_rows(product_id, store_id)
    if not rows:
        return {"error": f"No data for {product_id} in {store_id}"}
    r = rows[0]
    result = {k: r[k] for k in ("store_name", "product_name", "stock_on_hand",
                                "velocity", "days_of_cover", "status")}

    if r["status"] in ("OK", "NO_SALES"):
        return {**result, "order_type": "NONE",
                "reason": "Days of cover is 7 or more - no reorder needed."}

    case_size = CASE_SIZES[product_id]
    units_needed = TARGET_COVER_DAYS * r["velocity"] - r["stock_on_hand"]
    cases = max(math.ceil(units_needed / case_size), 1)
    emergency = r["status"] == "CRITICAL"

    return {**result,
            "order_type": "EMERGENCY" if emergency else "STANDARD",
            "target_cover_days": TARGET_COVER_DAYS,
            "units_needed": round(units_needed, 1),
            "case_size": case_size,
            "cases_to_order": cases,
            "units_to_order": cases * case_size,
            "lead_time": EMERGENCY_LEAD.get(r["city"], "24 hours") if emergency else STANDARD_LEAD,
            "approval": "Store Manager" if emergency else "Not required",
            "rule_source": "replenishment_sop.md"}


@mcp.resource("cpg://definitions")
def definitions() -> str:
    """Business definitions used by the inventory tools."""
    return (f"Velocity = average daily units over the last {VELOCITY_DAYS} days. "
            f"Days of cover = stock_on_hand / velocity. "
            f"Status: CRITICAL < {CRITICAL_DAYS} days, LOW < {LOW_DAYS} days, else OK. "
            f"Data as of {AS_OF}.")


if __name__ == "__main__":
    mcp.run(transport="http", host="127.0.0.1", port=8765)