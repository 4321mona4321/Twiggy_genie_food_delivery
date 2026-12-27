import time, uuid
from typing import Literal
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer
from pwdlib import PasswordHash
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from app.config import SECRET_KEY
from app.db import get_session
from app.models import Restaurant, User

router = APIRouter()
hasher = PasswordHash.recommended()
bearer = HTTPBearer()
Allergen = Literal["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"]

SUPPORTED_CITIES = {
    "pune": (18.5204, 73.8567),
    "mumbai": (19.0760, 72.8777),
    "bengaluru": (12.9716, 77.5946),
    "bangalore": (12.9716, 77.5946),
    "chennai": (13.0827, 80.2707),
    "hyderabad": (17.3850, 78.4867),
    "delhi": (28.6139, 77.2090),
}

class Profile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[Allergen] = []
    city: str
    budget: int | None = Field(None, gt=0)
    address: str = ""

class Signup(Profile):
    email: str = Field(pattern=r"^\S+@\S+\.\S+$")
    password: str = Field(min_length=8)

class Login(BaseModel):
    email: str
    password: str

def token_for(user: User) -> dict:
    claims = {"sub": str(user.id), "exp": int(time.time()) + 86400}
    return {"token": jwt.encode(claims, SECRET_KEY, algorithm="HS256")}

async def create_user(s, profile: Profile, email: str, password_hash=None) -> User:
    city_clean = profile.city.strip()
    lat, lng = (
        await s.execute(
            select(func.avg(Restaurant.lat), func.avg(Restaurant.lng)).where(
                func.lower(Restaurant.city) == city_clean.lower()
            )
        )
    ).one()
    if lat is None or lng is None:
        fallback = SUPPORTED_CITIES.get(city_clean.lower())
        if not fallback:
            raise HTTPException(422, "Unsupported city")
        lat, lng = fallback
    data = profile.model_dump(include=set(Profile.model_fields))
    data["city"] = city_clean
    user = User(**data, email=email, password_hash=password_hash, lat=lat, lng=lng)
    s.add(user)
    try:
        await s.commit()
    except IntegrityError:
        await s.rollback()
        raise HTTPException(409, "Email already registered")
    return user

@router.post("/api/eval/token")
async def eval_token(profile: Profile, s=Depends(get_session)):
    return token_for(await create_user(s, profile, f"eval-{uuid.uuid4().hex}@test.local"))

@router.post("/api/auth/signup")
async def signup(body: Signup, s=Depends(get_session)):
    return token_for(await create_user(s, body, body.email.lower(), hasher.hash(body.password)))

@router.post("/api/auth/login")
async def login(body: Login, s=Depends(get_session)):
    user = await s.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not user.password_hash or not hasher.verify(body.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    return token_for(user)

async def current_user(cred=Depends(bearer), s=Depends(get_session)) -> User:
    try:
        uid = int(jwt.decode(cred.credentials, SECRET_KEY, algorithms=["HS256"])["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(401, "Invalid token")
    user = await s.get(User, uid)
    if not user:
        raise HTTPException(401, "Unknown user")
    return user