"""
Shared models and schemas used across all services
"""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class OrderSide(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"


class OrderStatus(str, Enum):
    PENDING = "pending"
    SUBMITTED = "submitted"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    FAILED = "failed"
    PENDING_CANCEL = "pending_cancel"


# API Request/Response Models
class CreateOrderRequest(BaseModel):
    user_id: str = Field(description="User ID")
    side: OrderSide
    type: OrderType
    ticker: str = Field(description="Symbol ticker (e.g., AAPL)")
    price_in_cents: Optional[int] = Field(
        None, description="Limit price in cents, required for limit orders"
    )
    quantity: int = Field(gt=0, description="Number of shares")


class CreateOrderResponse(BaseModel):
    order_id: str
    status: OrderStatus


class OrderResponse(BaseModel):
    order_id: str
    user_id: str
    ticker: str
    side: OrderSide
    type: OrderType
    price_in_cents: Optional[int]
    quantity: int
    filled_quantity: int
    status: OrderStatus
    external_id: Optional[str]
    created_at: datetime
    updated_at: datetime


class SymbolResponse(BaseModel):
    ticker: str
    last_price: int  # in cents
    currency: str = "USD"
    last_updated: datetime


class PriceUpdate(BaseModel):
    ticker: str
    price_in_cents: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# Exchange API Models
class ExchangeOrderRequest(BaseModel):
    order_id: str
    ticker: str
    side: OrderSide
    type: OrderType
    price_in_cents: Optional[int]
    quantity: int


class ExchangeOrderResponse(BaseModel):
    external_order_id: str
    status: str  # "accepted", "rejected"
    filled_quantity: int = 0
    fill_price_in_cents: Optional[int] = None
    message: Optional[str] = None


class ExchangeCancelRequest(BaseModel):
    external_order_id: str


class ExchangeCancelResponse(BaseModel):
    external_order_id: str
    status: str  # "cancelled", "not_found", "already_filled"


# Event Models for Redis Streams
class TradeEvent(BaseModel):
    """Trade execution event from exchange"""

    order_id: str
    external_order_id: str
    ticker: str
    side: OrderSide
    price_in_cents: int
    quantity: int
    filled_quantity: int  # total filled quantity for this order
    remaining_quantity: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class OrderStatusEvent(BaseModel):
    """Order status change event"""

    order_id: str
    external_order_id: Optional[str]
    old_status: OrderStatus
    new_status: OrderStatus
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class PriceEvent(BaseModel):
    """Price change event from exchange"""

    ticker: str
    price_in_cents: int
    volume: int = 0
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# Health Check Models
class HealthResponse(BaseModel):
    status: str
    timestamp: datetime
    services: dict = Field(default_factory=dict)


# Error Models
class ErrorResponse(BaseModel):
    error: str
    message: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
