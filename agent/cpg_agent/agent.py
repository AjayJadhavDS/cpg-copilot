import os
from pathlib import Path

import google.auth
from dotenv import load_dotenv
from google.cloud import bigquery
from google.adk.agents import Agent
from google.adk.integrations.bigquery import BigQueryToolset, BigQueryCredentialsConfig
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams
from .rag_tool import search_policies

load_dotenv(Path(__file__).parent / ".env")
PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT")

# "today" for the agent = latest date in the data (same rule as the MCP server)
AS_OF = list(bigquery.Client(project=PROJECT).query(
    f"SELECT MAX(date) AS d FROM `{PROJECT}.cpg.sales_daily`").result())[0]["d"]

# Tool 1: BigQuery (read-only, limited tools)
credentials, _ = google.auth.default()
bq_tools = BigQueryToolset(
    credentials_config=BigQueryCredentialsConfig(credentials=credentials),
    bigquery_tool_config=BigQueryToolConfig(write_mode=WriteMode.BLOCKED),
    tool_filter=["list_table_ids", "get_table_info", "execute_sql"],
)

# Tool 2: our inventory MCP server
inventory_tools = McpToolset(
    connection_params=StreamableHTTPConnectionParams(url="http://127.0.0.1:8765/mcp")
)

INSTRUCTION = f"""
You are a sales and inventory analyst for FreshMart Foods, a CPG company
selling 8 products through 5 stores in Maharashtra.

BigQuery project `{PROJECT}`, dataset `cpg`:
- sales_daily(date, store_id, product_id, units, price, revenue) - one row per store, product, day
- products(product_id, product_name, category, price) - categories: Food, Beverages, Home & Personal Care
- stores(store_id, store_name, city, region) - regions: Pune, Mumbai
- inventory(store_id, product_id, stock_on_hand, snapshot_date)

Rules:
- Data is available up to {AS_OF}. Treat {AS_OF} as "today".
- For stock, days of cover, low-stock or forecast questions, ALWAYS use the
  inventory tools. Never calculate these in SQL yourself.
- For low-stock questions without a threshold, use max_days_of_cover = 7
  so both CRITICAL and LOW items are shown.
- Tools need IDs (S01, P01). Look up IDs from the stores/products tables when
  the user gives names.
- Always filter sales_daily by date.
- Compute all totals, ratios and percentages in SQL, never in your head.
- Answer with store and product NAMES, not IDs.
- Show the SQL you ran (if any), then a short business answer.
- If a question can't be answered from the data or tools, say so. Never guess.
- For policy, discount, returns, SOP or definition questions, use search_policies.
  Answer ONLY from the returned text and cite the source as (document > section).
  If the results don't contain the answer, say it is not in our policies.
- If a business term is ambiguous (e.g. "last quarter", "revenue"), check the
  glossary with search_policies before writing SQL.
- For reorder questions (what to do, how much to order), call suggest_reorder.
  Do NOT recalculate order quantities yourself. Use search_policies only to
  cite or explain the rule.
"""

root_agent = Agent(
    name="cpg_sales_agent",
    model="gemini-3.5-flash",
    instruction=INSTRUCTION,
    tools=[bq_tools, inventory_tools,search_policies],
)