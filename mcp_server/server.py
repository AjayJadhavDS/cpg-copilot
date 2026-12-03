import os
from datetime import date, timedelta
from fastmcp import FastMCP
from google.cloud import bigquery

PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "groovy-facet-516516-v8")
AS_OF = date(2016, 5, 22)          # "today" in our dataset
VELOCITY_DAYS = 28
CRITICAL_DAYS, LOW_DAYS = 3, 7

bq = bigquery.Client(project=PROJECT)
mcp = FastMCP("cpg-inventory")


def _run(sql: str, params: list) -> list[dict]:
    job = bq.query(sql, job_config=bigquery.QueryJobConfig(query_parameters=params))
    return [dict(r) for r in job.result()]


def _status(days):
    if days is None:
        return "NO_SALES"
    return "CRITICAL" if days < CRITICAL_DAYS else "LOW" if days < LOW_DAYS else "OK"


def _stock_rows(item_id: str, store_id: str | None = None) -> list[dict]:
    store_filter = "AND s.store_id = @store_id" if store_id else ""
    sql = f"""
    WITH v AS (
      SELECT store_id, item_id, SUM(units) / {VELOCITY_DAYS} AS velocity
      FROM `{PROJECT}.cpg.sales_daily` s
      WHERE s.date > @start AND s.date <= @end
        AND s.item_id = @item_id {store_filter}
      GROUP BY 1, 2
    )
    SELECT i.store_id, i.item_id, i.stock_on_hand,
           ROUND(v.velocity, 2) AS velocity,
           ROUND(SAFE_DIVIDE(i.stock_on_hand, v.velocity), 1) AS days_of_cover
    FROM `{PROJECT}.cpg.inventory` i
    JOIN v USING (store_id, item_id)
    ORDER BY days_of_cover
    """
    params = [
        bigquery.ScalarQueryParameter("start", "TIMESTAMP", str(AS_OF - timedelta(days=VELOCITY_DAYS))),
        bigquery.ScalarQueryParameter("end", "TIMESTAMP", str(AS_OF)),
        bigquery.ScalarQueryParameter("item_id", "STRING", item_id),
    ]
    if store_id:
        params.append(bigquery.ScalarQueryParameter("store_id", "STRING", store_id))
    rows = _run(sql, params)
    for r in rows:
        r["status"] = _status(r["days_of_cover"])
    return rows


@mcp.tool
def get_stock_status(store_id: str, item_id: str) -> dict:
    """Stock on hand, 28-day sales velocity, days of cover and status
    (CRITICAL < 3 days, LOW < 7 days, OK) for one item in one store."""
    rows = _stock_rows(item_id, store_id)
    return rows[0] if rows else {"error": f"No data for {item_id} in {store_id}"}


@mcp.tool
def find_low_stock(item_id: str, max_days_of_cover: float = 3.0) -> list[dict]:
    """All stores where an item has fewer days of cover than the threshold."""
    return [r for r in _stock_rows(item_id) if r["days_of_cover"] is not None
            and r["days_of_cover"] < max_days_of_cover]


@mcp.tool
def forecast_demand(store_id: str, item_id: str, days: int = 7) -> dict:
    """Forecast daily unit demand for the next N days (max 28) using
    day-of-week averages from the last 8 weeks."""
    days = min(max(days, 1), 28)
    sql = f"""
    SELECT EXTRACT(DAYOFWEEK FROM date) AS dow, AVG(units) AS avg_units
    FROM `{PROJECT}.cpg.sales_daily`
    WHERE date > @start AND date <= @end
      AND store_id = @store_id AND item_id = @item_id
    GROUP BY dow
    """
    rows = _run(sql, [
        bigquery.ScalarQueryParameter("start", "TIMESTAMP", str(AS_OF - timedelta(days=56))),
        bigquery.ScalarQueryParameter("end", "TIMESTAMP", str(AS_OF)),
        bigquery.ScalarQueryParameter("store_id", "STRING", store_id),
        bigquery.ScalarQueryParameter("item_id", "STRING", item_id),
    ])
    by_dow = {r["dow"]: r["avg_units"] for r in rows}
    daily = []
    for i in range(1, days + 1):
        d = AS_OF + timedelta(days=i)
        bq_dow = (d.isoweekday() % 7) + 1          # BigQuery: Sunday=1 ... Saturday=7
        daily.append({"date": str(d), "units": round(by_dow.get(bq_dow, 0), 1)})
    return {"store_id": store_id, "item_id": item_id, "method": "8-week day-of-week average",
            "total_units": round(sum(x["units"] for x in daily), 1), "daily": daily}


@mcp.resource("cpg://definitions")
def definitions() -> str:
    """Business definitions used by the inventory tools."""
    return (f"Velocity = average daily units over the last {VELOCITY_DAYS} days. "
            f"Days of cover = stock_on_hand / velocity. "
            f"Status: CRITICAL < {CRITICAL_DAYS} days, LOW < {LOW_DAYS} days, else OK. "
            f"Data as of {AS_OF}.")


if __name__ == "__main__":
    mcp.run(transport="http", host="127.0.0.1", port=8765)