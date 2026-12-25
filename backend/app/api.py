from fastapi import APIRouter, Depends
from pydantic import BaseModel
from app import commerce as c
from app.auth import current_user
from app.db import get_session

router = APIRouter(prefix="/api")
U, S = Depends(current_user), Depends(get_session)

class Item(BaseModel):
    dish_id: str
    quantity: int

class Place(BaseModel):
    confirmation_id: str
    confirm_large: bool = False

@router.get("/search")
async def search(query: str | None = None, cuisine: str | None = None, veg_only: bool = False,
                 max_price: int | None = None, min_rating: float | None = None,
                 max_eta: int | None = None, user=U, s=S):
    return await c.search(s, user, query, cuisine, veg_only, max_price, min_rating, max_eta)

@router.get("/restaurants/{rid}/menu")
async def menu(rid: str, user=U, s=S): return await c.menu(s, user, rid)

@router.put("/cart")
async def set_item(body: Item, user=U, s=S): return await c.set_item(s, user, body.dish_id, body.quantity)

@router.get("/cart")
async def cart(user=U, s=S): return await c.view_cart(s, user)

@router.post("/orders/preview")
async def preview(user=U, s=S): return await c.preview(s, user)

@router.post("/orders")
async def place(body: Place, user=U, s=S):
    return await c.place(s, user, body.confirmation_id, body.confirm_large)

@router.get("/orders/{oid}")
async def track(oid: str, user=U, s=S): return await c.track(s, user, oid)

@router.post("/orders/{oid}/cancel")
async def cancel(oid: str, user=U, s=S): return await c.cancel(s, user, oid)
