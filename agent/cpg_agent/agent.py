from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")   # must run before importing specialists

import uuid
from datetime import datetime, timezone

from google.cloud import bigquery
from google.adk.agents import Agent
from google.adk.tools import FunctionTool
from google.adk.tools.agent_tool import AgentTool

from .specialists import sales_analyst, inventory_planner, policy_expert, PROJECT, MODEL


def place_order(store_id: str, product_id: str, cases: int, units: int, order_type: str) -> dict:
    """Place a purchase order for one product at one store. Use ONLY the exact
    store_id, product_id, cases, units and order_type from the inventory_planner's
    reorder recommendation."""
    order = {
        "order_id": f"PO-{uuid.uuid4().hex[:8].upper()}",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "store_id": store_id, "product_id": product_id,
        "cases": cases, "units": units, "order_type": order_type, "status": "PLACED",
    }
    errors = bigquery.Client(project=PROJECT).insert_rows_json(
        f"{PROJECT}.cpg.purchase_orders", [order])
    return {"error": str(errors)} if errors else order


root_agent = Agent(
    name="freshmart_copilot",
    model=MODEL,
    instruction="""
You are FreshMart's operations copilot. You coordinate three specialists:
- sales_analyst: sales and revenue numbers
- inventory_planner: stock, forecasts, reorder recommendations
- policy_expert: policies, SOPs, definitions

Rules:
- Never answer business questions from your own knowledge; ask the right specialist(s).
- If a question spans areas (e.g. "what should we do about low stock?"), call each
  relevant specialist and combine their answers into one clear reply.
- To place an order: first get the recommendation from inventory_planner, show it
  to the user, then call place_order with exactly those numbers. The user approves
  or rejects it in the confirmation prompt.
- Keep the specialists' citations in your final answer.
- If a specialist reports an error, tell the user. Do not work around it.
""",
    tools=[
        AgentTool(agent=sales_analyst),
        AgentTool(agent=inventory_planner),
        AgentTool(agent=policy_expert),
        FunctionTool(place_order, require_confirmation=True),   # human approval
    ],
)