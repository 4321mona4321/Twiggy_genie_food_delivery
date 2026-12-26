"""All commerce rules. REST now and MCP later must both call these."""
import math, re, time, uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy import delete, select
from app.guardrails import needs_reconfirmation, violations
from app.models import Cart, Dish, Order, Preview, Restaurant

IST = timezone(timedelta(hours=5, minutes=30))
SPEED_KMPH, PREVIEW_TTL, STEP_SECONDS = 20, 300, 20
STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
clock = time.time

SWEET = re.compile(r"\b(sweets?|desserts?|mithai|cakes?|ice[ -]?creams?)\b", re.I)

class Refused(Exception):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status

def is_open(r) -> bool:
    now = datetime.fromtimestamp(clock(), IST).strftime("%H:%M")
    start, end = r.open_hours.split("-")
    inside = start <= now < end if start < end else now >= start or now < end
    return r.is_open and inside

def eta(user, r, prep: int) -> int:
    a, b, c, d = map(math.radians, (user.lat, user.lng, r.lat, r.lng))
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return prep + math.ceil(12742 * math.asin(math.sqrt(h)) / SPEED_KMPH * 60)

def dish_view(d):
    return {k: getattr(d, k) for k in ("id", "name", "price", "veg_type", "spice_level", "allergens", "rating")}

async def search(s, user, query=None, cuisine=None, veg_only=False, max_price=None,
                 min_rating=None, max_eta=None):
    stmt = select(Restaurant, Dish).join(Dish, Dish.restaurant_id == Restaurant.id).where(Restaurant.city == user.city)
    if cuisine: stmt = stmt.where(Restaurant.cuisine.ilike(cuisine))
    if min_rating: stmt = stmt.where(Restaurant.rating >= min_rating)
    if query:
        match = Dish.name.icontains(query, autoescape=True) | Restaurant.name.icontains(query, autoescape=True)
        if SWEET.search(query):  # a craving, not a dish name
            match = match | (Restaurant.cuisine == "Desserts")
        stmt = stmt.where(match)
    if max_price: stmt = stmt.where(Dish.price <= max_price)
    if veg_only: stmt = stmt.where(Dish.veg_type == "veg")
    found = {}
    for r, d in (await s.execute(stmt.order_by(Dish.rating.desc(), Dish.id))).all():
        minutes = eta(user, r, d.prep_minutes)
        if not is_open(r) or violations(d, user.diet, user.allergens) or (max_eta and minutes > max_eta):
            continue
        entry = found.setdefault(r.id, {"id": r.id, "name": r.name, "cuisine": r.cuisine,
                                        "rating": r.rating, "dishes": []})
        if len(entry["dishes"]) < 3:
            entry["dishes"].append({**dish_view(d), "eta_minutes": minutes})
    return sorted(found.values(), key=lambda e: -e["rating"])[:10]

async def open_restaurant(s, user, rid):
    r = await s.get(Restaurant, rid)
    if not r or r.city != user.city:
        raise Refused("Restaurant not found in your city", 404)
    if not is_open(r):
        raise Refused("Restaurant is closed")
    return r

async def menu(s, user, rid):
    await open_restaurant(s, user, rid)
    dishes = await s.scalars(select(Dish).where(Dish.restaurant_id == rid))
    return [dish_view(d) for d in dishes if not violations(d, user.diet, user.allergens)]

async def build(s, user, rid, items):
    """Re-check every rule and price the cart from the database."""
    r = await open_restaurant(s, user, rid)
    lines, prep = [], 0
    for dish_id, qty in items.items():
        d = await s.get(Dish, dish_id)
        if not d or d.restaurant_id != rid:
            raise Refused("Dish not found", 404)
        if bad := violations(d, user.diet, user.allergens):
            raise Refused("Blocked: " + ", ".join(bad), 422)
        lines.append({"dish_id": d.id, "name": d.name, "qty": qty, "price": d.price})
        prep = max(prep, d.prep_minutes)
    total = sum(x["qty"] * x["price"] for x in lines)
    return {"restaurant_id": rid, "restaurant": r.name, "items": lines, "total": total,
            "eta_minutes": eta(user, r, prep), "address": user.address or f"{user.city} centre",
            "requires_extra_confirmation": needs_reconfirmation(total),
            "over_budget": bool(user.budget and total > user.budget)}

async def set_item(s, user, dish_id, qty):
    """qty replaces the current quantity; 0 removes the dish."""
    if not 0 <= qty <= 50:
        raise Refused("Quantity must be 0 to 50", 422)
    cart = await s.get(Cart, user.id)
    if qty == 0:
        items = {k: v for k, v in (cart.items if cart else {}).items() if k != dish_id}
        if cart and items: cart.items = items
        elif cart: await s.delete(cart)
    else:
        d = await s.get(Dish, dish_id)
        if not d:
            raise Refused("Dish not found", 404)
        if cart and cart.restaurant_id != d.restaurant_id:
            raise Refused("Cart holds another restaurant; remove those items first")
        items = {**(cart.items if cart else {}), dish_id: qty}
        await build(s, user, d.restaurant_id, items)
        if cart: cart.items = items
        else: s.add(Cart(user_id=user.id, restaurant_id=d.restaurant_id, items=items))
    await s.commit()
    return await view_cart(s, user)

async def view_cart(s, user):
    cart = await s.get(Cart, user.id)
    return await build(s, user, cart.restaurant_id, cart.items) if cart else {"items": [], "total": 0}

async def preview(s, user):
    snapshot = await view_cart(s, user)
    if not snapshot["items"]:
        raise Refused("Cart is empty")
    p = Preview(id=uuid.uuid4().hex, user_id=user.id, snapshot=snapshot, expires_at=clock() + PREVIEW_TTL)
    s.add(p)
    await s.commit()
    return {"confirmation_id": p.id, "expires_in_seconds": PREVIEW_TTL, **snapshot}

async def place(s, user, confirmation_id, confirm_large=False):
    p = await s.get(Preview, confirmation_id)
    if not p or p.user_id != user.id or p.expires_at <= clock():
        raise Refused("Confirmation id is invalid or expired; preview again")
    if await view_cart(s, user) != p.snapshot:
        raise Refused("Cart or price changed; preview again")
    if p.snapshot["requires_extra_confirmation"] and not confirm_large:
        raise Refused("Total is above ₹2,000; ask the user again, then set confirm_large")
    used = await s.execute(delete(Preview).where(Preview.id == p.id))
    if used.rowcount != 1:
        raise Refused("Confirmation id already used")
    order = Order(id=uuid.uuid4().hex, user_id=user.id, snapshot=p.snapshot, created_at=clock(), cancelled=False)
    s.add(order)
    await s.execute(delete(Cart).where(Cart.user_id == user.id))
    await s.commit()
    return order_view(order)

def order_view(o):
    stage = STAGES[min(int((clock() - o.created_at) // STEP_SECONDS), 4)]
    return {"order_id": o.id, "status": "CANCELLED" if o.cancelled else stage, **o.snapshot}

async def find_order(s, user, order_id):
    o = await s.get(Order, order_id)
    if not o or o.user_id != user.id:
        raise Refused("Order not found", 404)
    return o

async def track(s, user, order_id):
    return order_view(await find_order(s, user, order_id))

async def cancel(s, user, order_id):
    o = await find_order(s, user, order_id)
    if order_view(o)["status"] not in ("PLACED", "ACCEPTED"):
        raise Refused("Too late to cancel")
    o.cancelled = True
    await s.commit()
    return order_view(o)
