"""List the tools an MCP server offers.  Usage: python check_mcp.py http://127.0.0.1:8765/mcp"""
import asyncio, sys
from fastmcp import Client

async def main(url):
    async with Client(url) as c:
        for t in await c.list_tools():
            print("-", t.name)
        print("get_stock('milk') ->", (await c.call_tool("get_stock", {"product": "milk"})).data)

asyncio.run(main(sys.argv[1]))
