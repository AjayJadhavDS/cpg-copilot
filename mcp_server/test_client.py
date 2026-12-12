import asyncio
from fastmcp import Client

async def main():
    async with Client("http://127.0.0.1:8765/mcp") as c:
        print([t.name for t in await c.list_tools()])
        print(await c.call_tool("find_low_stock", {"max_days_of_cover": 7}))
        print(await c.read_resource("cpg://definitions"))

asyncio.run(main())