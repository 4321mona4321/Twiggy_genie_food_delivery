import asyncio, logging
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from app import genie
from app.auth import bearer, current_user
from app.db import get_session

router = APIRouter()
sessions = defaultdict(genie.Session)  # in memory: run a single server process
locks = defaultdict(asyncio.Lock)

class Message(BaseModel):
    message: str = Field(min_length=1, max_length=1000)

@router.post("/api/chat")
async def chat(body: Message, cred: HTTPAuthorizationCredentials = Depends(bearer), s=Depends(get_session)):
    user = await current_user(cred, s)
    async with locks[user.id]:
        new = sorted(genie.stated_allergens(body.message) - set(user.allergens))
        if new:  # saved before the model runs, so the server enforces it
            user.allergens = user.allergens + new
            await s.commit()
        state = sessions[user.id]
        length = len(state.history)
        try:
            result = await genie.chat(state, body.message, cred.credentials)
        except Exception:
            logging.exception("chat failed")
            del state.history[length:]
            state.pending = None
            raise HTTPException(503, "Genie is unavailable; check the server log and your model quota")
        if new:
            result["reply"] = f"I added {', '.join(new)} to your allergies.\n{result['reply']}"
        return result
