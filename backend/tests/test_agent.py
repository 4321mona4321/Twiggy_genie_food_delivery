import asyncio
from types import SimpleNamespace as N
from google.genai import types
from app import genie

TOOLS = [N(name=n) for n in ("preview_order", "place_order")]
PREVIEW = {"confirmation_id": "c1", "requires_extra_confirmation": True, "total": 2500, "restaurant": "R",
           "items": [{"qty": 10, "name": "D", "price": 250}], "eta_minutes": 30, "address": "A"}

def wants(tool):
    async def llm(history, tools):
        assert "place_order" not in [t.name for t in tools]
        return types.Content(role="model", parts=[types.Part(function_call=types.FunctionCall(name=tool, args={}))])
    return llm

def test_only_the_user_can_place():
    async def go():
        placed, s = [], genie.Session()
        async def call(name, args):
            if name == "place_order":
                placed.append(args)
                return True, {"order_id": "o1"}
            return True, PREVIEW
        async def say(text, tool="preview_order"):
            return await genie.run_turn(s, text, wants(tool), TOOLS, call)
        await say("order it")
        await say("yes")
        assert not placed  # large order needs a second yes
        await say("yes")
        assert placed == [{"confirmation_id": "c1", "confirm_large": True}]
        await say("go on", "place_order")  # model tries to place by itself
        assert len(placed) == 1
    asyncio.run(go())

def test_stated_allergies():
    assert genie.stated_allergens("no peanuts please") == {"peanut"}
    assert genie.stated_allergens("I am allergic to soy") == {"soy"}
    assert genie.stated_allergens("dairy-free dinner") == {"dairy"}
    assert genie.stated_allergens("egg fried rice") == set()
