"""STAGE 3: stock tools via MCP (port 8765); supplier quotes via A2A (supplier agent, port 8002).
Dev UI:  uv run adk web      Real server:  uv run uvicorn inventory_agent.agent:a2a_app --port 8001"""
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))   # so `import bq` works from any folder
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

from google.adk.agents import Agent
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent, AGENT_CARD_WELL_KNOWN_PATH
from google.adk.tools.agent_tool import AgentTool
import httpx
from auth import IdTokenAuth, mcp_headers_for

# Where the other pieces live. Locally these defaults work; in the cloud we set env vars.
MCP_URL = os.getenv("MCP_URL", "http://127.0.0.1:8765/mcp")
SUPPLIER_URL = os.getenv("SUPPLIER_URL", "http://127.0.0.1:8002")

# MCP: connect to the separate tool server. The agent asks it "what tools do you have?"
stock_tools = McpToolset(
    connection_params=StreamableHTTPConnectionParams(url=MCP_URL),
    header_provider=mcp_headers_for(MCP_URL))      # adds an ID token when ID_TOKEN_AUTH=true

# A2A: a REMOTE agent. We only know its address; its model, instruction and tools live elsewhere.
supplier = RemoteA2aAgent(
    name="supplier_agent",
    description="Gives purchase price quotes and delivery times from suppliers for a product and quantity.",
    agent_card=f"{SUPPLIER_URL}{AGENT_CARD_WELL_KNOWN_PATH}",
    httpx_client=httpx.AsyncClient(auth=IdTokenAuth(), timeout=httpx.Timeout(120.0)),
)


root_agent = Agent(
    name="inventory_agent",
    model="gemini-3.5-flash",
    description="Corner-store stock checker.",
    instruction="""
You help a corner-store owner. Stock numbers come ONLY from your stock tools;
prices and delivery times come ONLY from supplier_agent. Never guess.

Who to ask:
- supplier_agent knows ONLY prices, suppliers and delivery times. Never ask it about stock levels.
- Your stock tools know ONLY stock levels. Call each stock tool at most once per question;
  reuse the result instead of checking again.

How to answer:
- "What is low?" -> call list_low_stock once and answer from it.
- Reorder advice: call list_low_stock once. For each low product, order enough to reach
  TWICE its reorder_level (quantity = 2*reorder_level - stock). Ask supplier_agent for a quote
  for each, in ONE message per product like "product_id: P01, quantity: 16". Then give a short table:
  product, quantity, supplier, total cost, delivery days, plus a grand total.

When something fails:
- If a stock tool fails, report the error and stop.
- If supplier_agent fails or is unreachable, do NOT stop. Still show the stock result
  (the low products and the quantities you would order), then clearly say that prices and
  delivery times are unavailable because the supplier service could not be reached.
""",
    tools=[stock_tools, AgentTool(agent=supplier)],
)


# Expose this agent as a real web service over A2A (what Cloud Run will run).
# PUBLIC_* = the address this service advertises on its agent card (see supplier_agent/agent.py).
a2a_app = to_a2a(
    root_agent,
    protocol=os.getenv("PUBLIC_PROTOCOL", "http"),
    host=os.getenv("PUBLIC_HOST", "127.0.0.1"),
    port=int(os.getenv("PUBLIC_PORT", "8001")),
)
