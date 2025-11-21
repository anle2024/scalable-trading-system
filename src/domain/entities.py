"""Domain entities - Pure business logic with no external dependencies."""

from abc import ABC
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Optional, Dict, List
from uuid import UUID, uuid4
from datetime import datetime, timezone


class OrderSide(Enum):
    """Order side enumeration."""

    BUY = "buy"
    SELL = "sell"


class OrderType(Enum):
    """Order type enumeration."""

    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"
    STOP_LIMIT = "stop_limit"


class OrderStatus(Enum):
    """Order status enumeration."""

    PENDING = "pending"
    SUBMITTED = "submitted"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class TradeStatus(Enum):
    """Trade status enumeration."""

    PENDING = "pending"
    SETTLED = "settled"
    FAILED = "failed"


@dataclass(frozen=True)
class Money:
    """Value object representing monetary amounts with proper precision."""

    amount: Decimal
    currency: str = "USD"

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError("Money amount cannot be negative")
        if not self.currency:
            raise ValueError("Currency must be specified")

    def add(self, other: "Money") -> "Money":
        """Add two Money instances."""
        if self.currency != other.currency:
            raise ValueError(f"Cannot add {self.currency} to {other.currency}")
        return Money(self.amount + other.amount, self.currency)

    def multiply(self, factor: Decimal) -> "Money":
        """Multiply money by a factor."""
        return Money(self.amount * factor, self.currency)

    @classmethod
    def from_cents(cls, cents: int, currency: str = "USD") -> "Money":
        """Create Money from cents to avoid floating point errors."""
        return cls(Decimal(cents) / 100, currency)

    @property
    def cents(self) -> int:
        """Get amount in cents."""
        return int(self.amount * 100)


@dataclass(frozen=True)
class Symbol:
    """Value object representing a trading symbol."""

    ticker: str
    name: str
    currency: str = "USD"

    def __post_init__(self) -> None:
        if not self.ticker or len(self.ticker) > 10:
            raise ValueError("Invalid ticker symbol")
        if not self.name:
            raise ValueError("Symbol name is required")


@dataclass
class Price:
    """Entity representing a price point for a symbol."""

    symbol: Symbol
    price: Money
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    volume: Optional[int] = None

    def is_stale(self, max_age_seconds: int = 60) -> bool:
        """Check if price is stale based on timestamp."""
        now = datetime.now(timezone.utc)
        return (now - self.timestamp).total_seconds() > max_age_seconds


@dataclass
class Order:
    """Core order entity with business rules."""

    user_id: UUID
    symbol: Symbol
    side: OrderSide
    order_type: OrderType
    quantity: int
    price: Optional[Money] = None
    order_id: UUID = field(default_factory=uuid4)
    external_order_id: Optional[str] = None
    status: OrderStatus = OrderStatus.PENDING
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    filled_quantity: int = 0
    average_fill_price: Optional[Money] = None

    def __post_init__(self) -> None:
        self._validate()

    def _validate(self) -> None:
        """Validate order invariants."""
        if self.quantity <= 0:
            raise ValueError("Order quantity must be positive")

        if (
            self.order_type in [OrderType.LIMIT, OrderType.STOP_LIMIT]
            and not self.price
        ):
            raise ValueError(f"{self.order_type.value} orders require a price")

        if self.filled_quantity < 0 or self.filled_quantity > self.quantity:
            raise ValueError("Invalid filled quantity")

    def can_be_cancelled(self) -> bool:
        """Check if order can be cancelled."""
        return self.status in [
            OrderStatus.PENDING,
            OrderStatus.SUBMITTED,
            OrderStatus.PARTIALLY_FILLED,
        ]

    def can_be_filled(self, fill_quantity: int) -> bool:
        """Check if order can accommodate a fill."""
        return (
            self.status in [OrderStatus.SUBMITTED, OrderStatus.PARTIALLY_FILLED]
            and fill_quantity > 0
            and self.filled_quantity + fill_quantity <= self.quantity
        )

    def apply_fill(self, fill_quantity: int, fill_price: Money) -> "Order":
        """Apply a fill to the order and return updated order."""
        if not self.can_be_filled(fill_quantity):
            raise ValueError("Cannot apply fill to order")

        new_filled_quantity = self.filled_quantity + fill_quantity

        # Calculate new average fill price
        if self.average_fill_price is None:
            new_average_price = fill_price
        else:
            total_filled_value = self.average_fill_price.multiply(
                Decimal(self.filled_quantity)
            ).add(fill_price.multiply(Decimal(fill_quantity)))
            new_average_price = Money(
                total_filled_value.amount / new_filled_quantity, fill_price.currency
            )

        # Determine new status
        new_status = (
            OrderStatus.FILLED
            if new_filled_quantity == self.quantity
            else OrderStatus.PARTIALLY_FILLED
        )

        return Order(
            user_id=self.user_id,
            symbol=self.symbol,
            side=self.side,
            order_type=self.order_type,
            quantity=self.quantity,
            price=self.price,
            order_id=self.order_id,
            external_order_id=self.external_order_id,
            status=new_status,
            created_at=self.created_at,
            updated_at=datetime.now(timezone.utc),
            filled_quantity=new_filled_quantity,
            average_fill_price=new_average_price,
        )

    def cancel(self) -> "Order":
        """Cancel the order and return updated order."""
        if not self.can_be_cancelled():
            raise ValueError(f"Cannot cancel order in {self.status.value} status")

        return Order(
            user_id=self.user_id,
            symbol=self.symbol,
            side=self.side,
            order_type=self.order_type,
            quantity=self.quantity,
            price=self.price,
            order_id=self.order_id,
            external_order_id=self.external_order_id,
            status=OrderStatus.CANCELLED,
            created_at=self.created_at,
            updated_at=datetime.now(timezone.utc),
            filled_quantity=self.filled_quantity,
            average_fill_price=self.average_fill_price,
        )


@dataclass
class Trade:
    """Entity representing a completed trade transaction."""

    trade_id: UUID = field(default_factory=uuid4)
    buy_order_id: UUID = field(default=None)
    sell_order_id: UUID = field(default=None)
    symbol: Symbol = field(default=None)
    quantity: int = field(default=0)
    price: Money = field(default=None)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    status: TradeStatus = TradeStatus.PENDING

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError("Trade quantity must be positive")
        if not self.price or self.price.amount <= 0:
            raise ValueError("Trade price must be positive")

    def settle(self) -> "Trade":
        """Mark trade as settled."""
        return Trade(
            trade_id=self.trade_id,
            buy_order_id=self.buy_order_id,
            sell_order_id=self.sell_order_id,
            symbol=self.symbol,
            quantity=self.quantity,
            price=self.price,
            timestamp=self.timestamp,
            status=TradeStatus.SETTLED,
        )

    @property
    def total_value(self) -> Money:
        """Calculate total trade value."""
        return self.price.multiply(Decimal(self.quantity))


@dataclass
class Portfolio:
    """Entity representing a user's portfolio."""

    user_id: UUID
    positions: Dict[str, int] = field(default_factory=dict)  # ticker -> quantity
    cash_balance: Money = field(default_factory=lambda: Money(Decimal("0")))

    def can_place_order(self, order: Order, current_price: Money) -> bool:
        """Check if user can place the given order."""
        if order.side == OrderSide.BUY:
            required_cash = self._calculate_required_cash(order, current_price)
            return self.cash_balance.amount >= required_cash.amount
        else:  # SELL
            current_position = self.positions.get(order.symbol.ticker, 0)
            return current_position >= order.quantity

    def _calculate_required_cash(self, order: Order, current_price: Money) -> Money:
        """Calculate cash required for buy order."""
        if order.order_type == OrderType.MARKET:
            # Use current price with some buffer for market orders
            estimated_price = current_price.multiply(Decimal("1.02"))  # 2% buffer
        else:
            estimated_price = order.price

        return estimated_price.multiply(Decimal(order.quantity))


class DomainEvent(ABC):
    """Base class for domain events."""

    def __init__(self, timestamp: Optional[datetime] = None):
        self.timestamp = timestamp or datetime.now(timezone.utc)
        self.event_id = uuid4()


@dataclass
class OrderPlacedEvent(DomainEvent):
    """Event fired when an order is placed."""

    order: Order


@dataclass
class OrderFilledEvent(DomainEvent):
    """Event fired when an order is filled."""

    order: Order
    fill_quantity: int
    fill_price: Money


@dataclass
class TradeExecutedEvent(DomainEvent):
    """Event fired when a trade is executed."""

    trade: Trade


@dataclass
class PriceUpdatedEvent(DomainEvent):
    """Event fired when a price is updated."""

    price: Price
