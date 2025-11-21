"""PostgreSQL repository implementations."""

import json
from decimal import Decimal
from typing import List, Optional, Dict
from uuid import UUID

import asyncpg
from asyncpg import Pool

from src.domain.entities import (
    Order,
    Trade,
    Price,
    Symbol,
    Portfolio,
    Money,
    OrderSide,
    OrderType,
    OrderStatus,
    TradeStatus,
)
from src.interfaces.repositories import (
    OrderRepository,
    TradeRepository,
    PriceRepository,
    SymbolRepository,
    PortfolioRepository,
)


class PostgreSQLOrderRepository(OrderRepository):
    """PostgreSQL implementation of OrderRepository."""

    def __init__(self, pool: Pool):
        self._pool = pool

    async def save(self, order: Order) -> None:
        """Persist an order."""
        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO orders (
                    order_id, user_id, symbol_ticker, side, order_type, quantity,
                    price_amount, price_currency, external_order_id, status,
                    created_at, updated_at, filled_quantity, avg_fill_price_amount,
                    avg_fill_price_currency
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
                ON CONFLICT (order_id) DO UPDATE SET
                    status = EXCLUDED.status,
                    updated_at = EXCLUDED.updated_at,
                    filled_quantity = EXCLUDED.filled_quantity,
                    avg_fill_price_amount = EXCLUDED.avg_fill_price_amount,
                    avg_fill_price_currency = EXCLUDED.avg_fill_price_currency,
                    external_order_id = EXCLUDED.external_order_id
                """,
                order.order_id,
                order.user_id,
                order.symbol.ticker,
                order.side.value,
                order.order_type.value,
                order.quantity,
                order.price.amount if order.price else None,
                order.price.currency if order.price else None,
                order.external_order_id,
                order.status.value,
                order.created_at,
                order.updated_at,
                order.filled_quantity,
                order.average_fill_price.amount if order.average_fill_price else None,
                order.average_fill_price.currency if order.average_fill_price else None,
            )

    async def find_by_id(self, order_id: UUID) -> Optional[Order]:
        """Find order by ID."""
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT o.*, s.name, s.currency as symbol_currency
                FROM orders o
                JOIN symbols s ON o.symbol_ticker = s.ticker
                WHERE o.order_id = $1
                """,
                order_id,
            )
            return self._row_to_order(row) if row else None

    async def find_by_user_id(self, user_id: UUID) -> List[Order]:
        """Find orders by user ID."""
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT o.*, s.name, s.currency as symbol_currency
                FROM orders o
                JOIN symbols s ON o.symbol_ticker = s.ticker
                WHERE o.user_id = $1
                ORDER BY o.created_at DESC
                """,
                user_id,
            )
            return [self._row_to_order(row) for row in rows]

    async def find_active_orders(self, symbol: str) -> List[Order]:
        """Find active orders for a symbol."""
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT o.*, s.name, s.currency as symbol_currency
                FROM orders o
                JOIN symbols s ON o.symbol_ticker = s.ticker
                WHERE o.symbol_ticker = $1 
                AND o.status IN ('submitted', 'partially_filled')
                ORDER BY o.created_at
                """,
                symbol,
            )
            return [self._row_to_order(row) for row in rows]

    def _row_to_order(self, row) -> Order:
        """Convert database row to Order entity."""
        symbol = Symbol(
            ticker=row["symbol_ticker"],
            name=row["name"],
            currency=row["symbol_currency"],
        )

        price = None
        if row["price_amount"] is not None:
            price = Money(Decimal(row["price_amount"]), row["price_currency"])

        average_fill_price = None
        if row["avg_fill_price_amount"] is not None:
            average_fill_price = Money(
                Decimal(row["avg_fill_price_amount"]), row["avg_fill_price_currency"]
            )

        return Order(
            order_id=row["order_id"],
            user_id=row["user_id"],
            symbol=symbol,
            side=OrderSide(row["side"]),
            order_type=OrderType(row["order_type"]),
            quantity=row["quantity"],
            price=price,
            external_order_id=row["external_order_id"],
            status=OrderStatus(row["status"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            filled_quantity=row["filled_quantity"],
            average_fill_price=average_fill_price,
        )


class PostgreSQLPortfolioRepository(PortfolioRepository):
    """PostgreSQL implementation of PortfolioRepository."""

    def __init__(self, pool: Pool):
        self._pool = pool

    async def save(self, portfolio: Portfolio) -> None:
        """Persist a portfolio."""
        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO portfolios (user_id, positions, cash_amount, cash_currency)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (user_id) DO UPDATE SET
                    positions = EXCLUDED.positions,
                    cash_amount = EXCLUDED.cash_amount,
                    cash_currency = EXCLUDED.cash_currency
                """,
                portfolio.user_id,
                json.dumps(portfolio.positions),
                portfolio.cash_balance.amount,
                portfolio.cash_balance.currency,
            )

    async def find_by_user_id(self, user_id: UUID) -> Optional[Portfolio]:
        """Find portfolio by user ID."""
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM portfolios WHERE user_id = $1", user_id
            )
            return self._row_to_portfolio(row) if row else None

    def _row_to_portfolio(self, row) -> Portfolio:
        """Convert database row to Portfolio entity."""
        return Portfolio(
            user_id=row["user_id"],
            positions=json.loads(row["positions"]),
            cash_balance=Money(Decimal(row["cash_amount"]), row["cash_currency"]),
        )


class PostgreSQLSymbolRepository(SymbolRepository):
    """PostgreSQL implementation of SymbolRepository."""

    def __init__(self, pool: Pool):
        self._pool = pool

    async def save(self, symbol: Symbol) -> None:
        """Persist a symbol."""
        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO symbols (ticker, name, currency)
                VALUES ($1, $2, $3)
                ON CONFLICT (ticker) DO UPDATE SET
                    name = EXCLUDED.name,
                    currency = EXCLUDED.currency
                """,
                symbol.ticker,
                symbol.name,
                symbol.currency,
            )

    async def find_by_ticker(self, ticker: str) -> Optional[Symbol]:
        """Find symbol by ticker."""
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow("SELECT * FROM symbols WHERE ticker = $1", ticker)
            return self._row_to_symbol(row) if row else None

    async def find_all(self) -> List[Symbol]:
        """Find all symbols."""
        async with self._pool.acquire() as conn:
            rows = await conn.fetch("SELECT * FROM symbols ORDER BY ticker")
            return [self._row_to_symbol(row) for row in rows]

    def _row_to_symbol(self, row) -> Symbol:
        """Convert database row to Symbol entity."""
        return Symbol(ticker=row["ticker"], name=row["name"], currency=row["currency"])
