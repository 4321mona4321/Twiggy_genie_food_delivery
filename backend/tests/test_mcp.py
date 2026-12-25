import asyncio, socket, threading, time
import httpx, httpx2, uvicorn
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from app import commerce
from app.db import engine
from app.main import app
from app.seed import seed
from tests.test_commerce import NOON

async def flow(base):
    token = httpx.post(f"{base}/api/eval/token", json={"diet": "veg", "city": "Pune"}).json()["token"]
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}) as http:
        async with Client(streamable_http_client(f"{base}/mcp", http_client=http)) as c:
            tools = (await c.list_tools()).tools
            assert len(tools) == 8 and all(t.output_schema for t in tools)
            found = (await c.call_tool("search_restaurants", {})).structured_content["result"]
            await c.call_tool("add_to_cart", {"dish_id": found[0]["dishes"][0]["id"]})
            assert (await c.call_tool("place_order", {"confirmation_id": "fake"})).is_error
            cid = (await c.call_tool("preview_order", {})).structured_content["confirmation_id"]
            done = await c.call_tool("place_order", {"confirmation_id": cid})
            assert done.structured_content["status"] == "PLACED"

def test_mcp(monkeypatch):
    monkeypatch.setattr(commerce, "clock", lambda: NOON)
    async def prepare():
        await seed()
        await engine.dispose()
    asyncio.run(prepare())
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="error"))
    thread = threading.Thread(target=server.run)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    try:
        base = f"http://127.0.0.1:{port}"
        assert httpx.post(f"{base}/mcp", json={}).status_code == 401
        asyncio.run(flow(base))
    finally:
        server.should_exit = True
        thread.join()
