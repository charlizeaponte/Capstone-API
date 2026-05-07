from decimal import Decimal
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field


# ── Auth ──────────────────────────────────────────────────────────
class RegisterRequest(BaseModel):
    email:      EmailStr
    password:   str = Field(..., min_length=8)
    first_name: str = Field(..., max_length=100)
    last_name:  str = Field(..., max_length=100)


class LoginRequest(BaseModel):
    email:    EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token:  str
    refresh_token: str
    token_type:    str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type:   str = "bearer"


# ── Products ──────────────────────────────────────────────────────
class ProductResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    name: str
    description: str | None
    category: str
    price: float
    sizes: list[str]
    colors: list[str]
    per_customer_limit: int
    launched_at: datetime | None

class ProductAdminResponse(BaseModel):
    model_config = {"from_attributes": True}

    id:                 int
    name:               str
    description:        str | None
    category:           str
    price:              float
    sizes:              list[str]
    colors:             list[str]
    quantity:           int
    per_customer_limit: int
    launched_at:        datetime | None

class ProductCreate(BaseModel):
    name: str
    description: str | None = None
    category: str
    price: float
    sizes: list[str]
    colors: list[str]
    quantity: int
    per_customer_limit: int = 4


# ── Orders ────────────────────────────────────────────────────────
class OrderItemRequest(BaseModel):
    product_id: int
    size:       str = Field(..., max_length=10)
    color:      str = Field(..., max_length=50)
    quantity:   int = Field(..., gt=0)


class MockPaymentDetails(BaseModel):
    """
    Card details submitted alongside the order.
    This is a mock - no real charge is made.
    Use any 16-digit number. A card ending in 0000 simulates a declined payment.
    """
    card_number: str = Field(..., min_length=16, max_length=16, pattern=r"^\d{16}$")
    expiry:      str = Field(..., pattern=r"^\d{2}/\d{2}$", description="MM/YY")
    cvv:         str = Field(..., min_length=3, max_length=4, pattern=r"^\d{3,4}$")


class OrderCreate(BaseModel):
    """
    Place an order and pay in one request.
    Payment is required - orders cannot be placed without card details.
    """
    items:   list[OrderItemRequest] = Field(..., min_length=1)
    payment: MockPaymentDetails


class OrderItemResponse(BaseModel):
    model_config = {"from_attributes": True}

    product_id: int | None
    size:       str
    color:      str
    quantity:   int
    unit_price: float


class PaymentSummary(BaseModel):
    card_last_four: str
    amount:         float
    status:         str


class OrderResponse(BaseModel):
    id:         int
    status:     str
    total:      float
    items:      list[OrderItemResponse]
    payment:    PaymentSummary | None = None
    created_at: datetime