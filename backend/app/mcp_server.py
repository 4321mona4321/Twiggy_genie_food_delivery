"""Eight MCP tools. Each one only authenticates and calls app.commerce."""
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Literal, cast
from fastapi import HTTPException
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel
from app import commerce as c
from app.auth import current_user
from app.db import Session
from app.models import Cart

mcp = MCPServer("twiggy-genie")

class Dish(BaseModel):
    id: str
    name: str
    price: int
    veg_type: str
    spice_level: int
    allergens: list[str]
    rating: float
    eta_minutes: int | None = None

class Restaurant(BaseModel):
    id: str
    name: str
    cuisine: str
    rating: float
    dishes: list[Dish]

class Line(BaseModel):
    dish_id: str
    name: str
    qty: int
    price: int

class CartOut(BaseModel):
    items: list[Line]
    total: int
    restaurant: str | None = None
    eta_minutes: int | None = None
    address: str | None = None
    requires_extra_confirmation: bool = False
    over_budget: bool = False

class PreviewOut(CartOut):
    confirmation_id: str
    expires_in_seconds: int

class OrderOut(CartOut):
    order_id: str
    status: str

@asynccontextmanager
async def signed_in(ctx: Context):
    token = (ctx.headers or {}).get("authorization", "").removeprefix("Bearer ")
    async with Session() as s:
        try:
            yield s, await current_user(SimpleNamespace(credentials=token), s)
        except (c.Refused, HTTPException) as e:
            raise ToolError(str(getattr(e, "detail", e)))

@mcp.tool()
async def search_restaurants(ctx: Context, query: str | None = None, cuisine: str | None = None,
                             veg_only: bool = False, max_price: int | None = None,
                             min_rating: float | None = None, max_eta: int | None = None) -> list[Restaurant]:
    """Open restaurants in the user's city with dishes safe for their diet and allergies. query matches dish or restaurant names; sweet, dessert, cake or ice cream also return dessert places."""
    async with signed_in(ctx) as (s, u):
        rows = await c.search(s, u, query, cuisine, veg_only, max_price, min_rating, max_eta)
        return cast(list[Restaurant], rows)

@mcp.tool()
async def get_menu(ctx: Context, restaurant_id: str) -> list[Dish]:
    """Safe dishes at one open restaurant."""
    async with signed_in(ctx) as (s, u):
        rows = await c.menu(s, u, restaurant_id)
        return cast(list[Dish], rows)

@mcp.tool()
async def add_to_cart(ctx: Context, dish_id: str, quantity: int = 1,
                      mode: Literal["add", "set"] = "add") -> CartOut:
    """mode=add increases the quantity; mode=set replaces it, and set with 0 removes the dish."""
    async with signed_in(ctx) as (s, u):
        if mode == "add":
            if quantity < 1:
                raise c.Refused("Quantity to add must be at least 1", 422)
            cart = await s.get(Cart, u.id)
            quantity += cart.items.get(dish_id, 0) if cart else 0
        data = await c.set_item(s, u, dish_id, quantity)
        return cast(CartOut, data)

@mcp.tool()
async def view_cart(ctx: Context) -> CartOut:
    """Current cart with server-calculated total."""
    async with signed_in(ctx) as (s, u):
        data = await c.view_cart(s, u)
        return cast(CartOut, data)

@mcp.tool()
async def preview_order(ctx: Context) -> PreviewOut:
    """Preview the cart. Show it to the user and wait for their yes."""
    async with signed_in(ctx) as (s, u):
        data = await c.preview(s, u)
        return cast(PreviewOut, data)

@mcp.tool()
async def place_order(ctx: Context, confirmation_id: str, confirm_large: bool = False) -> OrderOut:
    """Only after the user says yes. Set confirm_large only after a second yes for totals above ₹2,000."""
    async with signed_in(ctx) as (s, u):
        data = await c.place(s, u, confirmation_id, confirm_large)
        return cast(OrderOut, data)

@mcp.tool()
async def track_order(ctx: Context, order_id: str) -> OrderOut:
    """Current order status."""
    async with signed_in(ctx) as (s, u):
        data = await c.track(s, u, order_id)
        return cast(OrderOut, data)

@mcp.tool()
async def cancel_order(ctx: Context, order_id: str) -> OrderOut:
    """Cancel an order that is not yet being prepared."""
    async with signed_in(ctx) as (s, u):
        data = await c.cancel(s, u, order_id)
        return cast(OrderOut, data)