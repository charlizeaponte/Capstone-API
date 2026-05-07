from contextlib import asynccontextmanager
from fastapi import FastAPI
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
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

register_exception_handlers(app)

app.include_router(auth.router,     prefix="/v1")
app.include_router(products.router, prefix="/v1")
app.include_router(orders.router,   prefix="/v1")


@app.get("/v1/health", tags=["Health"])
async def health():
    return {"status": "ok", "brand": "Cultura Co.", "version": "1.0.0"}