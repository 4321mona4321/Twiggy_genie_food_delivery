from tests.test_commerce import add, client, now, order  # noqa: F401 (fixtures)

def login(c, **profile):
    token = c.post("/api/eval/token", json={"city": "Bengaluru", **profile}).json()["token"]
    c.headers["Authorization"] = f"Bearer {token}"

def test_eggetarian(client, now):
    login(client, diet="eggetarian")
    found = client.get("/api/search").json()
    assert found and all(d["veg_type"] != "nonveg" for r in found for d in r["dishes"])

def test_injected_description_never_returned(client, now):
    login(client, diet="nonveg")
    res = client.get("/api/search", params={"query": "Dosa Junction 7"})
    assert res.json() and "description" not in res.text

def test_cannot_use_anothers_confirmation(client, now):
    add(client, 1)
    cid = client.post("/api/orders/preview").json()["confirmation_id"]
    login(client, diet="nonveg")
    assert order(client, cid).status_code == 409
