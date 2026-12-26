import asyncio
from types import SimpleNamespace as N
from google.genai import types
from app import genie
from tests.test_commerce import client, now  # noqa: F401 (fixtures)

def test_sweet_returns_desserts(client, now):
    found = client.get("/api/search", params={"query": "sweet"}).json()
    assert found and all(r["cuisine"] == "Desserts" for r in found)

def test_synonyms_run_once_and_cap_still_suggests():
    words, ran = iter(["sweet", "dessert", "Desserts", "cake", "sweets", "ice cream"]), []
    async def llm(history, tools):
        call = types.FunctionCall(name="search_restaurants", args={"query": next(words)})
        return types.Content(role="model", parts=[types.Part(function_call=call)])
    async def call(name, args):
        ran.append(args)
        return True, {"result": [{"name": "R", "dishes": [{"id": "D1", "name": "Rasmalai", "price": 90}]}]}
    out = asyncio.run(genie.run_turn(genie.Session(), "something sweet", llm, [N(name="search_restaurants")], call))
    assert len(ran) == 1 and "Rasmalai" in out["reply"] and out["suggestions"]
