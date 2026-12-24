import asyncio
from fastapi.testclient import TestClient
from app.db import engine
from app.main import app
from app.seed import seed

async def prepare():
    await seed()
    await engine.dispose()

def test_eval_token():
    asyncio.run(prepare())
    body = {"diet": "veg", "allergens": ["peanut"], "city": "Pune", "budget": 500}
    with TestClient(app) as c:
        token = c.post("/api/eval/token", json=body).json()["token"]
        me = c.get("/api/me", headers={"Authorization": f"Bearer {token}"})
        assert me.json()["allergens"] == ["peanut"]
        assert c.post("/api/eval/token", json={**body, "city": "Goa"}).status_code == 422
        assert c.get("/api/me", headers={"Authorization": "Bearer bad"}).status_code == 401
