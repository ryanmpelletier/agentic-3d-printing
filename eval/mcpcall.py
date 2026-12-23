"""usage: python mcpcall.py URL [TOOL JSON_ARGS] [--save-images DIR]"""
import asyncio, json, sys, base64, os
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
async def main():
    url = sys.argv[1]
    async with streamable_http_client(url) as (r, w, *_):
        async with ClientSession(r, w) as s:
            await s.initialize()
            if len(sys.argv) < 3:
                for t in (await s.list_tools()).tools: print(t.name)
                return
            res = await s.call_tool(sys.argv[2], json.loads(sys.argv[3]) if len(sys.argv) > 3 else {})
            for i, c in enumerate(res.content):
                if c.type == "text": print(c.text[:3000])
                elif c.type == "image":
                    print(f"[image {len(c.data)} b64 chars]")
                    if "--b64" in sys.argv: print("B64:" + c.data)
try:
    asyncio.run(asyncio.wait_for(main(), float(os.environ.get("MCP_CALL_TIMEOUT", "1200"))))
except (TimeoutError, asyncio.TimeoutError):
    sys.exit("ERROR: no reply within MCP_CALL_TIMEOUT s (server restarted or hung?)")
