from decimal import Decimal
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Literal


# ── Auth ──────────────────────────────────────────────────────────
class RegisterRequest(BaseModel):
    email:      EmailStr
    password:   str = Field(..., min_length=8, max_length=128)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name:  str = Field(..., min_length=1, max_length=100)

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        errors = []
        if not any(c.isupper() for c in v):
            errors.append("one uppercase letter")
        if not any(c.islower() for c in v):
            errors.append("one lowercase letter")
        if not any(c.isdigit() for c in v):
            errors.append("one digit")
        if not any(c in r"!@#$%^&*()_+-=[]{}|;':\",./<>?" for c in v):
            errors.append("one special character (!@#$%^&* etc.)")
        if errors:
            raise ValueError(f"Password must contain at least: {', '.join(errors)}")
        return v

    @field_validator("first_name", "last_name")
    @classmethod
    def name_format(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Cannot be blank")
        if not all(c.isalpha() or c in " '-" for c in v):
            raise ValueError("Must contain only letters, spaces, hyphens, or apostrophes")
        return v


class LoginRequest(BaseModel):
    email:    EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token:  str
    refresh_token: str
    token_type:    str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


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
    name:               str   = Field(..., min_length=1, max_length=255)
    description:        str | None = Field(None, max_length=1000)
    category:           str   = Field(..., min_length=1, max_length=100)
    price:              Decimal = Field(..., gt=0, decimal_places=2)
    sizes:              list[str] = Field(..., min_length=1)
    colors:             list[str] = Field(..., min_length=1)
    quantity:           int   = Field(..., ge=0)
    per_customer_limit: int   = Field(4, ge=1, le=100)

    @field_validator("sizes", "colors")
    @classmethod
    def non_empty_strings(cls, v: list[str]) -> list[str]:
        for item in v:
            if not item.strip():
                raise ValueError("List entries cannot be blank")
        return [item.strip() for item in v]


# ── Orders ────────────────────────────────────────────────────────
OrderStatus = Literal[
    "pending", "confirmed", "processing", "shipped", "delivered", "cancelled"
]


class OrderItemRequest(BaseModel):
    product_id: int = Field(..., gt=0)
    size:       str = Field(..., min_length=1, max_length=10)
    color:      str = Field(..., min_length=1, max_length=50)
    quantity:   int = Field(..., gt=0, le=50)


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
    items:   list[OrderItemRequest] = Field(..., min_length=1, max_length=10)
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
