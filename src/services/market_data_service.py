"""Market data service - Manages real-time and historical market data."""

from typing import Dict, List, Optional, AsyncIterator
from datetime import datetime, timezone

from src.domain.entities import Price, Symbol, Money, PriceUpdatedEvent
from src.interfaces.repositories import PriceRepository, SymbolRepository
from src.interfaces.services import PriceStreamService, EventPublisher, CacheService
from src.services.exceptions import SymbolNotFoundError


class MarketDataService:
    """Service for market data operations."""

    def __init__(
        self,
        price_repository: PriceRepository,
        symbol_repository: SymbolRepository,
        price_stream_service: PriceStreamService,
        event_publisher: EventPublisher,
        cache_service: CacheService,
    ):
        self._price_repo = price_repository
        self._symbol_repo = symbol_repository
        self._price_stream = price_stream_service
        self._event_publisher = event_publisher
        self._cache = cache_service

    async def get_current_price(self, ticker: str) -> Optional[Price]:
        """Get current price for a symbol, with caching."""
        # Try cache first
        cache_key = f"price:{ticker}"
        cached_price = await self._cache.get(cache_key)

        if cached_price:
            # Parse cached price (simplified)
            return await self._parse_cached_price(cached_price, ticker)

        # Get from repository
        price = await self._price_repo.find_latest(ticker)

        if price and not price.is_stale():
            # Cache fresh price for 30 seconds
            await self._cache.set(
                cache_key, self._serialize_price(price), ttl_seconds=30
            )
            return price

        # Get from live stream if price is stale
        return await self._price_stream.get_current_price(ticker)

    async def get_all_current_prices(self) -> Dict[str, Price]:
        """Get current prices for all symbols."""
        return await self._price_repo.find_all_latest()

    async def update_price(self, ticker: str, price: Money) -> Price:
        """Update price for a symbol."""
        symbol = await self._symbol_repo.find_by_ticker(ticker)
        if not symbol:
            raise SymbolNotFoundError(f"Symbol {ticker} not found")

        price_obj = Price(
            symbol=symbol, price=price, timestamp=datetime.now(timezone.utc)
        )

        # Save to repository
        await self._price_repo.save(price_obj)

        # Update cache
        cache_key = f"price:{ticker}"
        await self._cache.set(
            cache_key, self._serialize_price(price_obj), ttl_seconds=30
        )

        # Publish price update event
        await self._event_publisher.publish(PriceUpdatedEvent(price_obj))

        return price_obj

    async def subscribe_to_price_stream(
        self, tickers: List[str]
    ) -> AsyncIterator[Price]:
        """Subscribe to real-time price updates."""
        async for price in self._price_stream.subscribe_to_prices(tickers):
            # Cache incoming prices
            cache_key = f"price:{price.symbol.ticker}"
            await self._cache.set(
                cache_key, self._serialize_price(price), ttl_seconds=30
            )

            # Publish price update event
            await self._event_publisher.publish(PriceUpdatedEvent(price))

            yield price

    async def add_symbol(self, symbol: Symbol) -> Symbol:
        """Add a new trading symbol."""
        await self._symbol_repo.save(symbol)
        return symbol

    async def get_symbol(self, ticker: str) -> Optional[Symbol]:
        """Get symbol by ticker."""
        return await self._symbol_repo.find_by_ticker(ticker)

    async def get_all_symbols(self) -> List[Symbol]:
        """Get all available symbols."""
        return await self._symbol_repo.find_all()

    async def is_market_open(self) -> bool:
        """Check if the market is currently open."""
        # Simplified market hours check
        now = datetime.now(timezone.utc)
        # Market open 9:30 AM - 4:00 PM EST (14:30 - 21:00 UTC)
        market_start = now.replace(hour=14, minute=30, second=0, microsecond=0)
        market_end = now.replace(hour=21, minute=0, second=0, microsecond=0)

        return market_start <= now <= market_end and now.weekday() < 5

    def _serialize_price(self, price: Price) -> str:
        """Serialize price object for caching."""
        return (
            f"{price.price.amount}|{price.price.currency}|{price.timestamp.isoformat()}"
        )

    async def _parse_cached_price(
        self, cached_data: str, ticker: str
    ) -> Optional[Price]:
        """Parse cached price data."""
        try:
            parts = cached_data.split("|")
            amount = float(parts[0])
            currency = parts[1]
            timestamp = datetime.fromisoformat(parts[2])

            symbol = await self._symbol_repo.find_by_ticker(ticker)
            if not symbol:
                return None

            return Price(
                symbol=symbol, price=Money(amount, currency), timestamp=timestamp
            )
        except (ValueError, IndexError):
            return None
