from fastapi import Depends, FastAPI
from app.auth import current_user, router

app = FastAPI(title="Twiggy Genie")
app.include_router(router)

@app.get("/api/me")
async def me(user=Depends(current_user)):
    return {k: getattr(user, k) for k in ("diet", "allergens", "city", "address", "budget")}

from fastapi.responses import JSONResponse
from app.api import router as commerce_router
from app.commerce import Refused

app.include_router(commerce_router)

@app.exception_handler(Refused)
async def refused(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)
