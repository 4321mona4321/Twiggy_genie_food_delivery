from contextlib import asynccontextmanager
from types import SimpleNamespace
from fastapi import HTTPException
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers
from starlette.routing import Route
from app.db import Session
from app.mcp_server import mcp
from fastapi import Depends, FastAPI
from app.auth import current_user, router

@asynccontextmanager
async def lifespan(app):
    inner = mcp.streamable_http_app(stateless_http=True, json_response=True)
    app.state.mcp = inner
    async with inner.router.lifespan_context(inner):
        yield

class McpGate:
    """Reject requests without a valid user token before they reach MCP."""
    async def __call__(self, scope, receive, send):
        token = Headers(scope=scope).get("authorization", "").removeprefix("Bearer ")
        try:
            async with Session() as s:
                await current_user(SimpleNamespace(credentials=token), s)
        except HTTPException:
            return await JSONResponse({"detail": "Bearer token required"}, 401)(scope, receive, send)
        await scope["app"].state.mcp(scope, receive, send)

app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.router.routes.append(Route("/mcp", McpGate()))
app.include_router(router)

@app.get("/api/me")
async def me(user=Depends(current_user)):
    return {k: getattr(user, k) for k in ("diet", "allergens", "city", "address", "budget")}

from fastapi.responses import JSONResponse
from app.api import router as commerce_router
from app.chat_api import router as chat_router
from app.commerce import Refused

app.include_router(commerce_router)
app.include_router(chat_router)

@app.exception_handler(Refused)
async def refused(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)
