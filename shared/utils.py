"""
Shared utilities and configuration
"""

import logging
import os
from typing import Optional

import structlog
import redis.asyncio as redis


# Configuration
class Config:
    # Database
    DATABASE_URL = os.getenv(
        "DATABASE_URL", "postgresql://trader:trader123@localhost:5432/trading_system"
    )

    # Redis
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

    # Service URLs
    EXCHANGE_URL = os.getenv("EXCHANGE_URL", "http://localhost:8001")
    SYMBOL_SERVICE_URL = os.getenv("SYMBOL_SERVICE_URL", "http://localhost:8002")
    ORDER_SERVICE_URL = os.getenv("ORDER_SERVICE_URL", "http://localhost:8003")

    # Redis Stream Names
    TRADE_EVENTS_STREAM = "trades"
    ORDER_EVENTS_STREAM = "orders"
    PRICE_EVENTS_STREAM = "prices"

    # Redis Keys
    SYMBOL_PRICES_KEY = "symbol_prices"

    # Default symbols for simulation
    DEFAULT_SYMBOLS = [
        {"ticker": "AAPL", "name": "Apple Inc.", "initial_price": 18250},
        {"ticker": "META", "name": "Meta Platforms Inc.", "initial_price": 32850},
        {"ticker": "TSLA", "name": "Tesla Inc.", "initial_price": 24120},
        {"ticker": "GOOGL", "name": "Alphabet Inc.", "initial_price": 14350},
        {"ticker": "MSFT", "name": "Microsoft Corp.", "initial_price": 37890},
    ]


# Logging setup
def setup_logging(service_name: str):
    """Setup structured logging for the service"""
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(
        format="%(message)s",
        stream=None,
        level=logging.INFO,
    )

    return structlog.get_logger(service_name)


# Redis connection
async def get_redis_connection() -> redis.Redis:
    """Get Redis connection"""
    return redis.from_url(Config.REDIS_URL, encoding="utf-8", decode_responses=True)


# Event publishing
class EventPublisher:
    def __init__(self, redis_conn: redis.Redis):
        self.redis = redis_conn

    async def publish_trade_event(self, event_data: dict):
        """Publish trade event to Redis stream"""
        await self.redis.xadd(Config.TRADE_EVENTS_STREAM, event_data)

    async def publish_order_event(self, event_data: dict):
        """Publish order status event to Redis stream"""
        await self.redis.xadd(Config.ORDER_EVENTS_STREAM, event_data)

    async def publish_price_event(self, event_data: dict):
        """Publish price event to Redis stream and pub/sub"""
        # Stream for processing
        await self.redis.xadd(Config.PRICE_EVENTS_STREAM, event_data)
        # Pub/sub for real-time updates
        channel = f"price:{event_data['ticker']}"
        await self.redis.publish(channel, event_data["price_in_cents"])

    async def set_symbol_price(self, ticker: str, price_in_cents: int):
        """Update symbol price in Redis cache"""
        await self.redis.hset(Config.SYMBOL_PRICES_KEY, ticker, price_in_cents)

    async def get_symbol_price(self, ticker: str) -> Optional[int]:
        """Get current symbol price from Redis cache"""
        price = await self.redis.hget(Config.SYMBOL_PRICES_KEY, ticker)
        return int(price) if price else None


# Utility functions
def cents_to_dollars(cents: int) -> str:
    """Convert cents to dollar string representation"""
    return f"${cents / 100:.2f}"


def dollars_to_cents(dollars: float) -> int:
    """Convert dollars to cents"""
    return int(dollars * 100)


def generate_external_id() -> str:
    """Generate external order ID for exchange"""
    import uuid

    return f"EXT_{uuid.uuid4().hex[:8].upper()}"
