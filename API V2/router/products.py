from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.session import get_db
from models.model import Product
from schema.schema import ProductAdminResponse, ProductCreate, ProductResponse
from util.anomaly import record_page_access, record_product_view
from util.auth import AdminUser, CurrentUser
from util.errors import NotFoundError

router = APIRouter(prefix="/products", tags=["Products"])

DBDep = Annotated[AsyncSession, Depends(get_db)]


@router.get("/", response_model=list[ProductResponse], summary="Browse the product catalog")
async def list_products(
    db:           DBDep,
    current_user: CurrentUser,
    category:     str | None = Query(None, description="Filter by category (e.g. hoodies, t-shirts)"),
    page:         int        = Query(1, ge=1, description="Page number, starts at 1"),
    limit:        int        = Query(5, ge=1, le=100, description="Results per page, max 100"),
):
    """
    Returns active products with optional category filter and pagination.
    Page access is recorded for sequential-scraping detection.
    Admins see inventory quantity; regular users do not.
    """
    record_page_access(current_user["sub"], page)

    q = select(Product).where(Product.deleted_at.is_(None))
    if category:
        q = q.where(Product.category == category)
    q = q.offset((page - 1) * limit).limit(limit)

    result   = await db.execute(q)
    products = result.scalars().all()

    if current_user["role"] == "admin":
        return [ProductAdminResponse.model_validate(p) for p in products]
    return [ProductResponse.model_validate(p) for p in products]


@router.get("/{product_id}", response_model=ProductResponse, summary="View a single product")
async def get_product(product_id: int, db: DBDep, current_user: CurrentUser):
    """
    Returns full details for one product.
    Product view is recorded for scraping detection. Soft-deleted products return 404.
    """
    record_product_view(current_user["sub"], product_id)
    product = await db.get(Product, product_id)
    if not product or product.deleted_at:
        raise NotFoundError(f"Product {product_id} not found")
    if current_user["role"] == "admin":
        return ProductAdminResponse.model_validate(product)
    return ProductResponse.model_validate(product)


# ── Admin-only endpoints ────────────────────────────────────────────

@router.post("/", status_code=201, summary="[Admin] Create a product")
async def create_product(payload: ProductCreate, db: DBDep, _: AdminUser):
    """Creates a new product and sets launched_at to now."""
    product = Product(
        name=payload.name,
        description=payload.description,
        category=payload.category,
        price=payload.price,
        sizes=payload.sizes,
        colors=payload.colors,
        quantity=payload.quantity,
        per_customer_limit=payload.per_customer_limit,
        launched_at=datetime.now(timezone.utc),
    )
    db.add(product)
    await db.commit()
    await db.refresh(product)
    return ProductAdminResponse.model_validate(product)


@router.delete("/{product_id}", summary="[Admin] Delete a product")
async def delete_product(product_id: int, db: DBDep, _: AdminUser):
    """Soft-deletes a product — sets deleted_at so it disappears from all listings."""
    product = await db.get(Product, product_id)
    if not product:
        raise NotFoundError(f"Product {product_id} not found")
    product.deleted_at = datetime.now(timezone.utc)
    return {"message": f"Product {product_id} deactivated"}
