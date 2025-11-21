"""Dependency injection configuration for FastAPI."""

import os
from functools import lru_cache
from typing import AsyncGenerator

import asyncpg
import redis.asyncio as redis
from fastapi import Depends

from src.services.order_service import OrderService
from src.services.portfolio_service import PortfolioService
from src.services.market_data_service import MarketDataService
from src.infrastructure.postgres_repositories import (
    PostgreSQLOrderRepository,
    PostgreSQLPortfolioRepository,
    PostgreSQLSymbolRepository,
)
from src.infrastructure.redis_services import RedisCacheService, RedisEventPublisher
from src.infrastructure.http_services import (
    HTTPOrderMatchingEngine,
    HTTPPriceStreamService,
)
from src.api.controllers import (
    OrderController,
    MarketDataController,
    PortfolioController,
    HealthController,
)


# Configuration
@lru_cache()
def get_database_url() -> str:
    """Get database connection URL from environment."""
    return os.getenv(
        "DATABASE_URL",
        "postgresql://trading_user:trading_pass@localhost:5432/trading_db",
    )


@lru_cache()
def get_redis_url() -> str:
    """Get Redis connection URL from environment."""
    return os.getenv("REDIS_URL", "redis://localhost:6379/0")


@lru_cache()
def get_exchange_url() -> str:
    """Get external exchange URL from environment."""
    return os.getenv("EXCHANGE_URL", "http://localhost:8001")


@lru_cache()
def get_symbol_service_url() -> str:
    """Get symbol service URL from environment."""
    return os.getenv("SYMBOL_SERVICE_URL", "http://localhost:8002")


# Database dependencies
async def get_db_pool() -> AsyncGenerator[asyncpg.Pool, None]:
    """Create and manage database connection pool."""
    pool = await asyncpg.create_pool(
        get_database_url(), min_size=5, max_size=20, command_timeout=60
    )
    try:
        yield pool
    finally:
        await pool.close()


# Redis dependencies
async def get_redis_client() -> AsyncGenerator[redis.Redis, None]:
    """Create and manage Redis client."""
    client = redis.from_url(get_redis_url())
    try:
        yield client
    finally:
        await client.close()


# Repository dependencies
def get_order_repository(
    pool: asyncpg.Pool = Depends(get_db_pool),
) -> PostgreSQLOrderRepository:
    """Get order repository instance."""
    return PostgreSQLOrderRepository(pool)


def get_portfolio_repository(
    pool: asyncpg.Pool = Depends(get_db_pool),
) -> PostgreSQLPortfolioRepository:
    """Get portfolio repository instance."""
    return PostgreSQLPortfolioRepository(pool)


def get_symbol_repository(
    pool: asyncpg.Pool = Depends(get_db_pool),
) -> PostgreSQLSymbolRepository:
    """Get symbol repository instance."""
    return PostgreSQLSymbolRepository(pool)


# Service dependencies
def get_cache_service(
    redis_client: redis.Redis = Depends(get_redis_client),
) -> RedisCacheService:
    """Get cache service instance."""
    return RedisCacheService(redis_client)


def get_event_publisher(
    redis_client: redis.Redis = Depends(get_redis_client),
) -> RedisEventPublisher:
    """Get event publisher instance."""
    return RedisEventPublisher(redis_client)


def get_order_matching_engine() -> HTTPOrderMatchingEngine:
    """Get order matching engine instance."""
    return HTTPOrderMatchingEngine(get_exchange_url())


def get_price_stream_service() -> HTTPPriceStreamService:
    """Get price stream service instance."""
    return HTTPPriceStreamService(get_symbol_service_url())


# Application service dependencies
def get_order_service(
    order_repo: PostgreSQLOrderRepository = Depends(get_order_repository),
    portfolio_repo: PostgreSQLPortfolioRepository = Depends(get_portfolio_repository),
    matching_engine: HTTPOrderMatchingEngine = Depends(get_order_matching_engine),
    event_publisher: RedisEventPublisher = Depends(get_event_publisher),
) -> OrderService:
    """Get order service instance with all dependencies."""

    # Mock services for this example - in production, implement these
    class MockNotificationService:
        async def send_order_notification(self, user_id, order, message):
            pass

        async def send_trade_notification(self, user_id, trade, message):
            pass

    class MockRiskService:
        async def validate_order(self, order, user_id):
            return True

        async def check_position_limits(self, user_id, symbol, quantity):
            return True

    return OrderService(
        order_repository=order_repo,
        portfolio_repository=portfolio_repo,
        matching_engine=matching_engine,
        event_publisher=event_publisher,
        notification_service=MockNotificationService(),
        risk_service=MockRiskService(),
    )


def get_portfolio_service(
    portfolio_repo: PostgreSQLPortfolioRepository = Depends(get_portfolio_repository),
    event_publisher: RedisEventPublisher = Depends(get_event_publisher),
) -> PortfolioService:
    """Get portfolio service instance."""

    # Mock trade repository for this example
    class MockTradeRepository:
        async def save(self, trade):
            pass

        async def find_by_id(self, trade_id):
            return None

        async def find_by_order_id(self, order_id):
            return []

    return PortfolioService(
        portfolio_repository=portfolio_repo,
        trade_repository=MockTradeRepository(),
        event_publisher=event_publisher,
    )


def get_market_data_service(
    symbol_repo: PostgreSQLSymbolRepository = Depends(get_symbol_repository),
    price_stream: HTTPPriceStreamService = Depends(get_price_stream_service),
    event_publisher: RedisEventPublisher = Depends(get_event_publisher),
    cache_service: RedisCacheService = Depends(get_cache_service),
) -> MarketDataService:
    """Get market data service instance."""

    # Mock price repository for this example
    class MockPriceRepository:
        async def save(self, price):
            pass

        async def find_latest(self, symbol):
            return None

        async def find_all_latest(self):
            return {}

    return MarketDataService(
        price_repository=MockPriceRepository(),
        symbol_repository=symbol_repo,
        price_stream_service=price_stream,
        event_publisher=event_publisher,
        cache_service=cache_service,
    )


# Controller dependencies
def get_order_controller(
    order_service: OrderService = Depends(get_order_service),
) -> OrderController:
    """Get order controller instance."""
    return OrderController(order_service)


def get_market_data_controller(
    market_data_service: MarketDataService = Depends(get_market_data_service),
) -> MarketDataController:
    """Get market data controller instance."""
    return MarketDataController(market_data_service)


def get_portfolio_controller(
    portfolio_service: PortfolioService = Depends(get_portfolio_service),
    market_data_service: MarketDataService = Depends(get_market_data_service),
) -> PortfolioController:
    """Get portfolio controller instance."""
    return PortfolioController(portfolio_service, market_data_service)


def get_health_controller(
    order_service: OrderService = Depends(get_order_service),
    market_data_service: MarketDataService = Depends(get_market_data_service),
    portfolio_service: PortfolioService = Depends(get_portfolio_service),
) -> HealthController:
    """Get health controller instance."""
    return HealthController(order_service, market_data_service, portfolio_service)
