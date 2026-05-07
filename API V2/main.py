from contextlib import asynccontextmanager
from fastapi import FastAPI
from starlette.types import ASGIApp, Receive, Scope, Send
from database.session import AsyncSessionLocal
from util.errors import register_exception_handlers
from router import auth, products, orders


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with AsyncSessionLocal() as db:
        await auth.seed_admins(db)
    yield


app = FastAPI(
    title="Cultura Co. API",
    description=(
        "Streetwear for the culture. "
        "Browse products, create an account, and place orders with payment in one step."
    ),
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)


class SecurityHeadersMiddleware:
    """Raw ASGI middleware — avoids the BaseHTTPMiddleware exception-swallowing bug."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: dict) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers += [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options",        b"DENY"),
                    (b"x-xss-protection",       b"1; mode=block"),
                    (b"referrer-policy",        b"strict-origin-when-cross-origin"),
                    (b"cache-control",          b"no-store"),
                ]
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_headers)


app.add_middleware(SecurityHeadersMiddleware)
register_exception_handlers(app)

app.include_router(auth.router,     prefix="/v2")
app.include_router(products.router, prefix="/v2")
app.include_router(orders.router,   prefix="/v2")


@app.get("/v2/health", tags=["Health"])
async def health():
    return {"status": "ok", "brand": "Cultura Co.", "version": "2.0.0"}
