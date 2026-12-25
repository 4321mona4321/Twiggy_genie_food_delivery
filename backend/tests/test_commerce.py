import asyncio
from datetime import datetime
import pytest
from fastapi.testclient import TestClient
from app import commerce
from app.db import engine
from app.main import app
from app.seed import seed

NOON = datetime(2026, 12, 24, 12, 0, tzinfo=commerce.IST).timestamp()

@pytest.fixture
def now(monkeypatch):
    t = [NOON]
    monkeypatch.setattr(commerce, "clock", lambda: t[0])
    return t

@pytest.fixture
def client():
    async def prepare():
        await seed()
        await engine.dispose()
    asyncio.run(prepare())
    with TestClient(app) as c:
        token = c.post("/api/eval/token", json={"diet": "nonveg", "city": "Pune"}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        yield c
    asyncio.run(engine.dispose())

def add(c, qty):
    dish = c.get("/api/search").json()[0]["dishes"][0]["id"]
    assert c.put("/api/cart", json={"dish_id": dish, "quantity": qty}).status_code == 200
    return dish

def order(c, cid, **extra):
    return c.post("/api/orders", json={"confirmation_id": cid, **extra})

def test_flow(client, now):
    add(client, 1)
    cid = client.post("/api/orders/preview").json()["confirmation_id"]
    placed = order(client, cid).json()
    assert placed["status"] == "PLACED"
    assert order(client, cid).status_code == 409  # single use
    now[0] += 100
    url = f"/api/orders/{placed['order_id']}"
    assert client.get(url).json()["status"] == "DELIVERED"
    assert client.post(url + "/cancel").status_code == 409

def test_stale_expired_and_large(client, now):
    dish = add(client, 1)
    old = client.post("/api/orders/preview").json()["confirmation_id"]
    client.put("/api/cart", json={"dish_id": dish, "quantity": 50})
    assert order(client, old).status_code == 409
    new = client.post("/api/orders/preview").json()
    assert new["requires_extra_confirmation"]
    assert order(client, new["confirmation_id"]).status_code == 409
    now[0] += 301
    assert order(client, new["confirmation_id"], confirm_large=True).status_code == 409

def test_closed(client, now):
    dish = add(client, 1)
    now[0] += 14 * 3600  # 02:00
    assert client.get("/api/search").json() == []
    assert client.put("/api/cart", json={"dish_id": dish, "quantity": 2}).status_code == 409
