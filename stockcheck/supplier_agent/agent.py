"""Supplier agent, exposed over A2A.  Run: uvicorn supplier_agent.agent:a2a_app --port 8002"""
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))   # so `import bq` works from any folder
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

from google.adk.agents import Agent
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from bq import run, DS


def get_supplier_quote(product_id: str, quantity: int) -> dict:
    """Price quote for ordering `quantity` units of a product: supplier, unit price,
    total cost and delivery lead time in days."""
    rows = run(f"""SELECT p.product_id, p.name, p.unit_price, s.name AS supplier, s.lead_time_days
                   FROM `{DS}.products` p JOIN `{DS}.suppliers` s USING (supplier_id)
                   WHERE p.product_id = @pid""", pid=product_id.upper())
    r = rows[0] if rows else None
    if not r:
        return {"error": f"Unknown product_id {product_id}"}
    return {"product_id": r["product_id"], "product": r["name"], "supplier": r["supplier"],
            "quantity": quantity, "unit_price": r["unit_price"],
            "total_cost": round(r["unit_price"] * quantity, 2),
            "delivery_in_days": r["lead_time_days"]}


supplier_agent = Agent(
    name="supplier_agent",
    model="gemini-3.5-flash",
    description="Gives purchase price quotes and delivery times from suppliers for a product and quantity.",
    instruction="Use get_supplier_quote for every price question. Report its numbers exactly. "
                "If it returns an error, say so.",
    tools=[get_supplier_quote],
)

root_agent = supplier_agent   # lets `adk web` open this agent on its own too
# The agent card tells callers "send requests to <this URL>". Locally that is 127.0.0.1:8002;
# in the cloud it must be the public https address, so it comes from environment variables.
a2a_app = to_a2a(
    supplier_agent,
    protocol=os.getenv("PUBLIC_PROTOCOL", "http"),
    host=os.getenv("PUBLIC_HOST", "127.0.0.1"),
    port=int(os.getenv("PUBLIC_PORT", "8002")),
)
