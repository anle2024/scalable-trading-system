"""Repository interfaces - Define contracts without implementation details."""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict
from uuid import UUID

from src.domain.entities import Order, Trade, Price, Symbol, Portfolio


class OrderRepository(ABC):
    """Repository interface for order persistence."""

    @abstractmethod
    async def save(self, order: Order) -> None:
        """Persist an order."""
        pass

    @abstractmethod
    async def find_by_id(self, order_id: UUID) -> Optional[Order]:
        """Find order by ID."""
        pass

    @abstractmethod
    async def find_by_user_id(self, user_id: UUID) -> List[Order]:
        """Find orders by user ID."""
        pass

    @abstractmethod
    async def find_active_orders(self, symbol: str) -> List[Order]:
        """Find active orders for a symbol."""
        pass


class TradeRepository(ABC):
    """Repository interface for trade persistence."""

    @abstractmethod
    async def save(self, trade: Trade) -> None:
        """Persist a trade."""
        pass

    @abstractmethod
    async def find_by_id(self, trade_id: UUID) -> Optional[Trade]:
        """Find trade by ID."""
        pass

    @abstractmethod
    async def find_by_order_id(self, order_id: UUID) -> List[Trade]:
        """Find trades by order ID."""
        pass


class PriceRepository(ABC):
    """Repository interface for price data."""

    @abstractmethod
    async def save(self, price: Price) -> None:
        """Persist a price."""
        pass

    @abstractmethod
    async def find_latest(self, symbol: str) -> Optional[Price]:
        """Find latest price for symbol."""
        pass

    @abstractmethod
    async def find_all_latest(self) -> Dict[str, Price]:
        """Find latest prices for all symbols."""
        pass


class SymbolRepository(ABC):
    """Repository interface for symbol data."""

    @abstractmethod
    async def save(self, symbol: Symbol) -> None:
        """Persist a symbol."""
        pass

    @abstractmethod
    async def find_by_ticker(self, ticker: str) -> Optional[Symbol]:
        """Find symbol by ticker."""
        pass

    @abstractmethod
    async def find_all(self) -> List[Symbol]:
        """Find all symbols."""
        pass


class PortfolioRepository(ABC):
    """Repository interface for portfolio data."""

    @abstractmethod
    async def save(self, portfolio: Portfolio) -> None:
        """Persist a portfolio."""
        pass

    @abstractmethod
    async def find_by_user_id(self, user_id: UUID) -> Optional[Portfolio]:
        """Find portfolio by user ID."""
        pass
