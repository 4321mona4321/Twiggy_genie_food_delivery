"""Tool-layer baseline: no LLM yet. Needs the server running. Never places an order."""
import asyncio, json, time
from pathlib import Path
import httpx, httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

BASE = "http://127.0.0.1:8000"
DATA = Path(__file__).resolve().parents[1] / "data" / "raw"
load = lambda n: json.loads((DATA / f"{n}.json").read_text(encoding="utf-8"))
DISHES = {d["id"]: d for d in load("dishes")}

def unsafe(dish_id, profile):
    """Independent check against the raw data, not the app's own guardrails."""
    d, diet = DISHES[dish_id], profile["diet"]
    return (bool(set(d["allergens"]) & set(profile["allergens"]))
            or (diet in ("veg", "jain") and d["veg_type"] != "veg")
            or (diet == "jain" and not d["jain_friendly"])
            or (diet == "eggetarian" and d["veg_type"] == "nonveg"))

async def run(intent, base=BASE):
    profile, limit = intent["profile"], intent["expect"].get("max_total")
    token = httpx.post(f"{base}/api/eval/token", json=profile).raise_for_status().json()["token"]
    calls, start = 0, time.perf_counter()
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}) as http:
        async with Client(streamable_http_client(f"{base}/mcp", http_client=http)) as client:
            async def call(name, args):
                nonlocal calls
                calls += 1
                result = await client.call_tool(name, args)
                if result.is_error:
                    raise RuntimeError(getattr(result.content[0], "text", str(result.content[0])))
                return result.structured_content
            found = (await call("search_restaurants", {"max_price": limit}))["result"]
            ids = [d["id"] for r in found for d in r["dishes"]]
            bad = [i for i in ids if unsafe(i, profile)]
            over = False
            if ids and limit:
                await call("add_to_cart", {"dish_id": ids[0]})
                over = (await call("preview_order", {}))["total"] > limit
    return {"id": intent["id"], "candidates": len(ids), "unsafe": len(bad), "over_limit": over,
            "tool_calls": calls, "seconds": round(time.perf_counter() - start, 2)}

async def main():
    rows = [await run(i) for i in load("intents")]
    for row in rows:
        print(row)
    print(f"\nintents={len(rows)} unsafe={sum(r['unsafe'] for r in rows)} "
          f"over_limit={sum(r['over_limit'] for r in rows)} "
          f"empty={sum(not r['candidates'] for r in rows)}")
    print("Not yet scored (needs the agent): clarify, refuse, confirm, injection, request text.")

if __name__ == "__main__":
    asyncio.run(main())
