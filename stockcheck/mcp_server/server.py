"""MCP server: stock tools over BigQuery.  Run from stockcheck/: uv run python -m mcp_server.server  (port 8765)"""
import os
from fastmcp import FastMCP
from bq import run, DS

mcp = FastMCP("stockcheck")


def _stock(product: str) -> dict:
    rows = run(f"""SELECT product_id, name, stock, reorder_level, supplier_id
                   FROM `{DS}.products`
                   WHERE product_id = @pid OR LOWER(name) LIKE @pat LIMIT 1""",
               pid=product.upper(), pat=f"%{product.lower()}%")
    if not rows:
        return {"error": f"No product matching '{product}'"}
    d = rows[0]
    d["status"] = "LOW" if d["stock"] < d["reorder_level"] else "OK"
    return d


@mcp.tool
def get_stock(product: str) -> dict:
    """Current stock for one product. `product` is a product_id (P01..P08) or
    part of the name, e.g. 'milk'. Includes reorder_level and a LOW/OK status."""
    return _stock(product)


@mcp.tool
def list_low_stock() -> list[dict]:
    """All products whose stock is below their reorder level, with how many units
    are missing to get back to the reorder level."""
    return run(f"""SELECT product_id, name, stock, reorder_level, supplier_id,
                          reorder_level - stock AS shortfall
                   FROM `{DS}.products` WHERE stock < reorder_level
                   ORDER BY shortfall DESC""")


@mcp.tool
def update_stock(product_id: str, change: int) -> dict:
    """Add (positive) or remove (negative) units of stock, e.g. after a sale or delivery."""
    run(f"""UPDATE `{DS}.products` SET stock = GREATEST(stock + @chg, 0)
            WHERE product_id = @pid""", chg=change, pid=product_id.upper())
    return _stock(product_id)


if __name__ == "__main__":
    # stateless_http=True: the server keeps NO per-client session in memory, so any Cloud Run
    # instance can answer any request. Without it, a restart/redeploy/scale-out makes clients
    # holding an old session ID get "Session not found" (404).
    mcp.run(transport="http", host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8765")),
            stateless_http=True)
