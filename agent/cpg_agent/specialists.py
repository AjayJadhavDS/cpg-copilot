import os

import google.auth
from google.cloud import bigquery
from google.adk.agents import Agent
from google.adk.integrations.bigquery import BigQueryToolset, BigQueryCredentialsConfig
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams

from .rag_tool import search_policies

PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT")
MODEL = "gemini-3.5-flash"
AS_OF = list(bigquery.Client(project=PROJECT).query(
    f"SELECT MAX(date) AS d FROM `{PROJECT}.cpg.sales_daily`").result())[0]["d"]

IDS = """Stores: S01 Pune-Wakad, S02 Pune-Kothrud, S03 Mumbai-Andheri, S04 Mumbai-Thane, S05 Nashik.
Products: P01 Masala Noodles 70g, P02 Basmati Rice 1kg, P03 Sunflower Oil 1L, P04 Tea Powder 250g,
P05 Glucose Biscuits 200g, P06 Detergent Powder 1kg, P07 Toothpaste 100g, P08 Bath Soap 75g."""

# ---------- 1. Sales analyst: BigQuery ----------
credentials, _ = google.auth.default()
bq_tools = BigQueryToolset(
    credentials_config=BigQueryCredentialsConfig(credentials=credentials),
    bigquery_tool_config=BigQueryToolConfig(write_mode=WriteMode.BLOCKED),
    tool_filter=["list_table_ids", "get_table_info", "execute_sql"],
)

sales_analyst = Agent(
    name="sales_analyst",
    model=MODEL,
    description="Answers sales and revenue questions by querying BigQuery: trends, "
                "rankings and comparisons by store, product, category, region or date.",
    instruction=f"""
You analyse FreshMart sales in BigQuery project `{PROJECT}`, dataset `cpg`:
- sales_daily(date, store_id, product_id, units, price, revenue)
- products(product_id, product_name, category, price)
- stores(store_id, store_name, city, region)
Rules:
- Data is available up to {AS_OF}; treat it as "today".
- "Last month" = previous complete calendar month; "last quarter" = previous complete calendar quarter.
- Always filter sales_daily by date. Compute totals, ratios and percentages in SQL.
- Answer with names, not IDs. Show the SQL, then a short answer.
- If the data does not fully cover the requested period, say so.
""",
    tools=[bq_tools],
)

# ---------- 2. Inventory planner: MCP server ----------
inventory_tools = McpToolset(
    connection_params=StreamableHTTPConnectionParams(url="http://127.0.0.1:8765/mcp")
)

inventory_planner = Agent(
    name="inventory_planner",
    model=MODEL,
    description="Stock levels, days of cover, low-stock alerts, demand forecasts and "
                "reorder recommendations, using the inventory service.",
    instruction=f"""
You answer inventory questions using ONLY your tools. Never calculate stock
metrics or order quantities yourself.
{IDS}
- For low-stock questions without a threshold, use max_days_of_cover = 7.
- For reorder questions use suggest_reorder and report its exact numbers,
  including store_id and product_id.
- If a tool returns an error, report the error and stop.
""",
    tools=[inventory_tools],
)

# ---------- 3. Policy expert: RAG ----------
policy_expert = Agent(
    name="policy_expert",
    model=MODEL,
    description="Answers questions about FreshMart policies and definitions: distributor "
                "discounts, returns, replenishment SOP, business glossary.",
    instruction="""
Use search_policies. Answer ONLY from the returned text and cite each point as
(document > section). If the answer is not in the results, say it is not in our policies.
""",
    tools=[search_policies],
)