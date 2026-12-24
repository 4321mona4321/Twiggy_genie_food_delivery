from fastapi import Depends, FastAPI
from app.auth import current_user, router

app = FastAPI(title="Twiggy Genie")
app.include_router(router)

@app.get("/api/me")
async def me(user=Depends(current_user)):
    return {k: getattr(user, k) for k in ("diet", "allergens", "city", "address", "budget")}
