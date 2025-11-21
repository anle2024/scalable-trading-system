"""Unit tests for domain entities."""

import pytest
from decimal import Decimal
from uuid import uuid4
from datetime import datetime, timezone

from src.domain.entities import (
    Money,
    Symbol,
    Order,
    Trade,
    Portfolio,
    OrderSide,
    OrderType,
    OrderStatus,
    TradeStatus,
)


class TestMoney:
    """Test Money value object."""

    def test_money_creation(self):
        money = Money(Decimal("100.50"), "USD")
        assert money.amount == Decimal("100.50")
        assert money.currency == "USD"
        assert money.cents == 10050

    def test_money_from_cents(self):
        money = Money.from_cents(10050)
        assert money.amount == Decimal("100.50")
        assert money.currency == "USD"

    def test_money_addition(self):
        money1 = Money(Decimal("100.50"), "USD")
        money2 = Money(Decimal("50.25"), "USD")
        result = money1.add(money2)
        assert result.amount == Decimal("150.75")

    def test_money_different_currency_error(self):
        money1 = Money(Decimal("100"), "USD")
        money2 = Money(Decimal("100"), "EUR")

        with pytest.raises(ValueError, match="Cannot add USD to EUR"):
            money1.add(money2)

    def test_money_multiply(self):
        money = Money(Decimal("100"), "USD")
        result = money.multiply(Decimal("2.5"))
        assert result.amount == Decimal("250")

    def test_negative_money_error(self):
        with pytest.raises(ValueError, match="Money amount cannot be negative"):
            Money(Decimal("-100"), "USD")


class TestSymbol:
    """Test Symbol value object."""

    def test_symbol_creation(self):
        symbol = Symbol("AAPL", "Apple Inc.")
        assert symbol.ticker == "AAPL"
        assert symbol.name == "Apple Inc."
        assert symbol.currency == "USD"

    def test_invalid_ticker(self):
        with pytest.raises(ValueError, match="Invalid ticker symbol"):
            Symbol("", "Test")

        with pytest.raises(ValueError, match="Invalid ticker symbol"):
            Symbol("VERYLONGTICKER", "Test")


class TestOrder:
    """Test Order entity business logic."""

    def test_order_creation(self):
        symbol = Symbol("AAPL", "Apple Inc.")
        user_id = uuid4()

        order = Order(
            user_id=user_id,
            symbol=symbol,
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=100,
        )

        assert order.user_id == user_id
        assert order.symbol == symbol
        assert order.side == OrderSide.BUY
        assert order.quantity == 100
        assert order.status == OrderStatus.PENDING
        assert order.filled_quantity == 0

    def test_limit_order_requires_price(self):
        symbol = Symbol("AAPL", "Apple Inc.")
        user_id = uuid4()

        with pytest.raises(ValueError, match="limit orders require a price"):
            Order(
                user_id=user_id,
                symbol=symbol,
                side=OrderSide.BUY,
                order_type=OrderType.LIMIT,
                quantity=100,
            )

    def test_order_fill(self):
        symbol = Symbol("AAPL", "Apple Inc.")
        user_id = uuid4()

        order = Order(
            user_id=user_id,
            symbol=symbol,
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=100,
            status=OrderStatus.SUBMITTED,
        )

        fill_price = Money(Decimal("150"), "USD")
        filled_order = order.apply_fill(50, fill_price)

        assert filled_order.filled_quantity == 50
        assert filled_order.status == OrderStatus.PARTIALLY_FILLED
        assert filled_order.average_fill_price == fill_price

    def test_order_complete_fill(self):
        symbol = Symbol("AAPL", "Apple Inc.")
        user_id = uuid4()

        order = Order(
            user_id=user_id,
            symbol=symbol,
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=100,
            status=OrderStatus.SUBMITTED,
        )

        fill_price = Money(Decimal("150"), "USD")
        filled_order = order.apply_fill(100, fill_price)

        assert filled_order.filled_quantity == 100
        assert filled_order.status == OrderStatus.FILLED
        assert filled_order.average_fill_price == fill_price

    def test_order_cancellation(self):
        symbol = Symbol("AAPL", "Apple Inc.")
        user_id = uuid4()

        order = Order(
            user_id=user_id,
            symbol=symbol,
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=Money(Decimal("150"), "USD"),
            status=OrderStatus.SUBMITTED,
        )

        cancelled_order = order.cancel()
        assert cancelled_order.status == OrderStatus.CANCELLED

    def test_cannot_cancel_filled_order(self):
        symbol = Symbol("AAPL", "Apple Inc.")
        user_id = uuid4()

        order = Order(
            user_id=user_id,
            symbol=symbol,
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=100,
            status=OrderStatus.FILLED,
        )

        with pytest.raises(ValueError, match="Cannot cancel order in filled status"):
            order.cancel()


class TestPortfolio:
    """Test Portfolio entity business logic."""

    def test_portfolio_creation(self):
        user_id = uuid4()
        cash_balance = Money(Decimal("10000"), "USD")

        portfolio = Portfolio(user_id=user_id, cash_balance=cash_balance)

        assert portfolio.user_id == user_id
        assert portfolio.cash_balance == cash_balance
        assert portfolio.positions == {}

    def test_can_place_buy_order(self):
        user_id = uuid4()
        symbol = Symbol("AAPL", "Apple Inc.")

        portfolio = Portfolio(
            user_id=user_id, cash_balance=Money(Decimal("10000"), "USD")
        )

        order = Order(
            user_id=user_id,
            symbol=symbol,
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=50,
            price=Money(Decimal("150"), "USD"),
        )

        current_price = Money(Decimal("150"), "USD")
        assert portfolio.can_place_order(order, current_price)

    def test_cannot_place_buy_order_insufficient_funds(self):
        user_id = uuid4()
        symbol = Symbol("AAPL", "Apple Inc.")

        portfolio = Portfolio(
            user_id=user_id, cash_balance=Money(Decimal("1000"), "USD")
        )

        order = Order(
            user_id=user_id,
            symbol=symbol,
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=Money(Decimal("150"), "USD"),
        )

        current_price = Money(Decimal("150"), "USD")
        assert not portfolio.can_place_order(order, current_price)

    def test_can_place_sell_order(self):
        user_id = uuid4()
        symbol = Symbol("AAPL", "Apple Inc.")

        portfolio = Portfolio(
            user_id=user_id,
            positions={"AAPL": 100},
            cash_balance=Money(Decimal("1000"), "USD"),
        )

        order = Order(
            user_id=user_id,
            symbol=symbol,
            side=OrderSide.SELL,
            order_type=OrderType.LIMIT,
            quantity=50,
            price=Money(Decimal("150"), "USD"),
        )

        current_price = Money(Decimal("150"), "USD")
        assert portfolio.can_place_order(order, current_price)

    def test_cannot_place_sell_order_insufficient_position(self):
        user_id = uuid4()
        symbol = Symbol("AAPL", "Apple Inc.")

        portfolio = Portfolio(
            user_id=user_id,
            positions={"AAPL": 50},
            cash_balance=Money(Decimal("1000"), "USD"),
        )

        order = Order(
            user_id=user_id,
            symbol=symbol,
            side=OrderSide.SELL,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=Money(Decimal("150"), "USD"),
        )

        current_price = Money(Decimal("150"), "USD")
        assert not portfolio.can_place_order(order, current_price)
