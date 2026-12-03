import os
import google.auth
from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.integrations.bigquery import BigQueryToolset, BigQueryCredentialsConfig
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode

load_dotenv()
PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT")

credentials, _ = google.auth.default()
bq_tools = BigQueryToolset(
    credentials_config=BigQueryCredentialsConfig(credentials=credentials),
    bigquery_tool_config=BigQueryToolConfig(write_mode=WriteMode.BLOCKED),  # read-only
    tool_filter=["list_table_ids", "get_table_info", "execute_sql"],        # least privilege
)

INSTRUCTION = f"""
You are a sales analyst for a CPG company. Answer questions using BigQuery
project `{PROJECT}`, dataset `cpg`.

Tables:
- sales_daily(date, item_id, store_id, units, sell_price, revenue) - partitioned by date
- products(item_id, dept_id, cat_id) - cat_id is FOODS, HOUSEHOLD or HOBBIES
- stores(store_id, state_id, region) - region is West, South or Midwest
- inventory(store_id, item_id, stock_on_hand, snapshot_date)

Rules:
- The data ends on 2016-05-22. Treat that date as "today".
- Always filter sales_daily by date to keep queries cheap.
- Join stores for region questions and products for category questions.
- Show the SQL you ran, then a short business answer.
- If a question can't be answered from these tables, say so. Never guess numbers.
"""

root_agent = Agent(
    name="cpg_sales_agent",
    model="gemini-3.5-flash",
    instruction=INSTRUCTION,
    tools=[bq_tools],
)