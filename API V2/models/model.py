from datetime import datetime, timezone
from sqlalchemy import (
    Boolean, Column, DateTime, Enum, ForeignKey,
    Integer, JSON, Numeric, String, Text,
)
from sqlalchemy.orm import relationship
from database.session import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    email         = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    # RBAC — role controls what the user can do
    role          = Column(Enum("user", "admin", name="user_role"), nullable=False, default="user")
    is_active              = Column(Boolean, nullable=False, default=True)
    created_at             = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    logged_in_at           = Column(DateTime(timezone=True), nullable=True)
    failed_login_attempts  = Column(Integer, nullable=False, default=0)
    locked_until           = Column(DateTime(timezone=True), nullable=True)

    orders         = relationship("Order", back_populates="user")
    refresh_tokens = relationship("RefreshToken", back_populates="user", cascade="all, delete-orphan")


class RefreshToken(Base):
    """Stores hashed refresh tokens so they can be revoked server-side."""
    __tablename__ = "refresh_tokens"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(255), nullable=False, unique=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked    = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    user = relationship("User", back_populates="refresh_tokens")


class Product(Base):
    __tablename__ = "products"

    id                 = Column(Integer, primary_key=True, autoincrement=True)
    name               = Column(String(255), nullable=False)
    description        = Column(Text, nullable=True)
    category           = Column(String(100), nullable=False, index=True)
    price              = Column(Numeric(10, 2), nullable=False)
    sizes              = Column(JSON, nullable=False)
    colors             = Column(JSON, nullable=False)
    quantity           = Column(Integer, nullable=False, default=0)
    per_customer_limit = Column(Integer, nullable=False, default=4)
    launched_at        = Column(DateTime(timezone=True), nullable=True)
    deleted_at         = Column(DateTime(timezone=True), nullable=True)

    order_items = relationship("OrderItem", back_populates="product")

class Order(Base):
    __tablename__ = "orders"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    status     = Column(
        Enum("pending", "confirmed", "processing", "shipped", "delivered", "cancelled",
             name="order_status"),
        nullable=False, default="pending",
    )
    total      = Column(Numeric(10, 2), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user         = relationship("User", back_populates="orders")
    items        = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    mock_payment = relationship("MockPayment", back_populates="order", uselist=False)


class OrderItem(Base):
    __tablename__ = "order_items"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    order_id   = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True)
    size       = Column(String(10), nullable=False)
    color      = Column(String(50), nullable=False)
    quantity   = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)

    order   = relationship("Order", back_populates="items")
    product = relationship("Product", back_populates="order_items")


class MockPayment(Base):
    """
    Simulates a payment for an order.
    In production this would be replaced by a real payment provider (e.g. Stripe).
    status: pending → completed | failed
    """
    __tablename__ = "mock_payments"

    id             = Column(Integer, primary_key=True, autoincrement=True)
    order_id       = Column(Integer, ForeignKey("orders.id"), nullable=False, unique=True, index=True)
    card_last_four = Column(String(4), nullable=False)
    amount         = Column(Numeric(10, 2), nullable=False)
    status         = Column(
        Enum("pending", "completed", "failed", name="payment_status"),
        nullable=False, default="pending",
    )
    created_at     = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at     = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    order = relationship("Order", back_populates="mock_payment")