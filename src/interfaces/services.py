"""Service interfaces - Define contracts for external services."""

from abc import ABC, abstractmethod
from typing import List, Optional, AsyncIterator
from uuid import UUID

from src.domain.entities import Order, Trade, Price, DomainEvent


class OrderMatchingEngine(ABC):
    """Interface for order matching engine."""

    @abstractmethod
    async def submit_order(self, order: Order) -> str:
        """Submit order to matching engine and return external order ID."""
        pass

    @abstractmethod
    async def cancel_order(self, external_order_id: str) -> bool:
        """Cancel order in matching engine."""
        pass

    @abstractmethod
    async def get_order_status(self, external_order_id: str) -> Optional[dict]:
        """Get order status from matching engine."""
        pass


class PriceStreamService(ABC):
    """Interface for real-time price streaming."""

    @abstractmethod
    async def subscribe_to_prices(self, symbols: List[str]) -> AsyncIterator[Price]:
        """Subscribe to real-time price updates."""
        pass

    @abstractmethod
    async def get_current_price(self, symbol: str) -> Optional[Price]:
        """Get current price for symbol."""
        pass


class EventPublisher(ABC):
    """Interface for publishing domain events."""

    @abstractmethod
    async def publish(self, event: DomainEvent) -> None:
        """Publish domain event."""
        pass

    @abstractmethod
    async def subscribe(self, event_type: type) -> AsyncIterator[DomainEvent]:
        """Subscribe to domain events of specific type."""
        pass


class NotificationService(ABC):
    """Interface for sending notifications."""

    @abstractmethod
    async def send_order_notification(
        self, user_id: UUID, order: Order, message: str
    ) -> None:
        """Send order-related notification to user."""
        pass

    @abstractmethod
    async def send_trade_notification(
        self, user_id: UUID, trade: Trade, message: str
    ) -> None:
        """Send trade-related notification to user."""
        pass


class RiskManagementService(ABC):
    """Interface for risk management."""

    @abstractmethod
    async def validate_order(self, order: Order, user_id: UUID) -> bool:
        """Validate order against risk parameters."""
        pass

    @abstractmethod
    async def check_position_limits(
        self, user_id: UUID, symbol: str, quantity: int
    ) -> bool:
        """Check if position is within limits."""
        pass


class CacheService(ABC):
    """Interface for caching operations."""

    @abstractmethod
    async def get(self, key: str) -> Optional[str]:
        """Get value from cache."""
        pass

    @abstractmethod
    async def set(
        self, key: str, value: str, ttl_seconds: Optional[int] = None
    ) -> None:
        """Set value in cache with optional TTL."""
        pass

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Delete key from cache."""
        pass
