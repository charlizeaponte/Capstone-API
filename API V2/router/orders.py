from decimal import Decimal
from typing import Annotated
from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database.session import get_db
from models.model import MockPayment, Order, OrderItem, Product
from schema.schema import (
    OrderCreate, OrderItemResponse, OrderResponse, OrderStatus, PaymentSummary
)
from util.auth import AdminUser, CurrentUser
from util.errors import ConflictError, NotFoundError
from util.anomaly import check_order_frequency

router = APIRouter(prefix="/orders", tags=["Orders"])

DBDep    = Annotated[AsyncSession, Depends(get_db)]
SHIPPING = Decimal("8.00")
TAX_RATE = Decimal("0.08")


def _build_order_response(order: Order, payment: MockPayment | None) -> OrderResponse:
    """Assembles an OrderResponse including the embedded payment summary."""
    return OrderResponse(
        id=order.id,
        status=order.status,
        total=float(order.total),
        items=[
            OrderItemResponse(
                product_id=i.product_id,
                size=i.size,
                color=i.color,
                quantity=i.quantity,
                unit_price=float(i.unit_price),
            )
            for i in order.items
        ],
        payment=PaymentSummary(
            card_last_four=payment.card_last_four,
            amount=float(payment.amount),
            status=payment.status,
        ) if payment else None,
        created_at=order.created_at,
    )


@router.get("/", response_model=list[OrderResponse], summary="View your orders")
async def list_orders(db: DBDep, current_user: CurrentUser):
    """
    Returns all orders for the authenticated user, newest first.
    Returns an empty list [] when the user has no orders - never 404.
    Each order includes an embedded payment summary.
    """
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.mock_payment))
        .where(Order.user_id == int(current_user["sub"]))
        .order_by(Order.created_at.desc())
    )
    orders = result.scalars().all()
    return [_build_order_response(o, o.mock_payment) for o in orders]


@router.post("/", response_model=OrderResponse, status_code=status.HTTP_201_CREATED,
             summary="Place an order and pay in one step")
async def place_order(payload: OrderCreate, db: DBDep, current_user: CurrentUser):
    """
    Place an order and process payment in a single request.
    Requires a valid Bearer token.

    **Payment is part of this request** - include card details in the payment field.
    No real money is charged. Use any 16-digit card number.
    A card ending in 0000 will be declined and the order will not be created.

    On success:
    - Inventory is deducted
    - Order is created with status: confirmed
    - Payment record is created with status: completed
    """
    user_id = int(current_user["sub"])
    check_order_frequency(str(user_id))

    # 1. Check payment first — fail before touching inventory or stock
    card_last_four = payload.payment.card_number[-4:]
    if card_last_four == "0000":
        raise ConflictError(
            f"Payment declined for card ending in {card_last_four}. "
            "Please use a different card."
        )

    # 2. Validate every item and accumulate pricing — raise before writing anything
    validated_items = []
    subtotal = Decimal("0.00")

    for item in payload.items:
        product = await db.get(Product, item.product_id)
        if not product or product.deleted_at:
            raise NotFoundError(f"Product {item.product_id} not found")
        if product.launched_at is None:
            raise ConflictError(f"Product {item.product_id} has not launched yet")
        if item.size not in (product.sizes or []):
            raise ConflictError(
                f"Size '{item.size}' not available for product {item.product_id}"
            )
        if item.color not in (product.colors or []):
            raise ConflictError(
                f"Color '{item.color}' not available for product {item.product_id}"
            )

        if product.quantity < item.quantity:
            raise ConflictError(
                f"Insufficient stock for product {item.product_id}. "
                f"Available: {product.quantity}"
            )

        # Per-customer limit counts all non-cancelled orders for this user + product
        bought_result = await db.execute(
            select(func.coalesce(func.sum(OrderItem.quantity), 0))
            .join(Order, OrderItem.order_id == Order.id)
            .where(
                Order.user_id == user_id,
                OrderItem.product_id == item.product_id,
                Order.status.notin_(["cancelled"]),
            )
        )
        already_bought = bought_result.scalar()
        if already_bought + item.quantity > product.per_customer_limit:
            raise ConflictError(
                f"Purchase limit reached for product {item.product_id}. "
                f"Limit: {product.per_customer_limit} per customer. "
                f"Already purchased: {already_bought}."
            )


        unit_price = Decimal(str(product.price))
        subtotal += unit_price * item.quantity
        validated_items.append({
            "product_id": item.product_id,
            "size":       item.size,
            "color":      item.color,
            "quantity":   item.quantity,
            "unit_price": unit_price,
        })

    total = (subtotal + SHIPPING + (subtotal * TAX_RATE)).quantize(Decimal("0.01"))

    # 3. Create order — status is "confirmed" since payment cleared above
    order = Order(user_id=user_id, status="confirmed", total=total)
    db.add(order)
    await db.flush()

    for item_data in validated_items:
        db.add(OrderItem(order_id=order.id, **item_data))

    # 4. Record mock payment
    payment = MockPayment(
        order_id=order.id,
        card_last_four=card_last_four,
        amount=float(total),
        status="completed",
    )
    db.add(payment)
    await db.flush()

    # 5. Deduct inventory after payment record is written — any stock conflict here rolls back everything
    for item_data in validated_items:
        product = await db.get(Product, item_data["product_id"])

        if product.quantity < item_data["quantity"]:
            raise ConflictError("Stock changed during checkout")

        product.quantity -= item_data["quantity"]

    # 6. Commit — all writes above are atomic; any failure rolls back the whole order
    await db.commit()

    # Reload with eager-loaded items so the response serializer doesn't lazy-load
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.id == order.id)
    )
    order = result.scalar_one()
    await db.commit()
    return _build_order_response(order, payment)


# ── Admin-only ─────────────────────────────────────────────────────
@router.get("/all", response_model=list[OrderResponse], summary="[Admin] View all orders")
async def list_all_orders(db: DBDep, _: AdminUser):
    """Admin only. Returns every order across all users."""
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.mock_payment))
        .order_by(Order.created_at.desc())
    )
    orders = result.scalars().all()
    return [_build_order_response(o, o.mock_payment) for o in orders]


@router.patch("/{order_id}/status", summary="[Admin] Update order status")
async def update_order_status(order_id: int, new_status: OrderStatus, db: DBDep, _: AdminUser):
    """Admin only. Advances the status of any order."""
    order = await db.get(Order, order_id)
    if not order:
        raise NotFoundError(f"Order {order_id} not found")
    order.status = new_status
    return {"message": f"Order {order_id} updated to '{new_status}'"}