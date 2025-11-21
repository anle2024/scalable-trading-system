"""Integration tests for application services."""

import pytest
from decimal import Decimal
from uuid import uuid4
from unittest.mock import AsyncMock, Mock

from src.domain.entities import (
    Order,
    Symbol,
    Money,
    Portfolio,
    OrderSide,
    OrderType,
    OrderStatus,
)
from src.services.order_service import OrderService
from src.services.portfolio_service import PortfolioService
from src.services.exceptions import (
    OrderValidationError,
    InsufficientFundsError,
    OrderNotFoundError,
)


@pytest.fixture
def mock_order_repository():
    """Create mock order repository."""
    return AsyncMock()


@pytest.fixture
def mock_portfolio_repository():
    """Create mock portfolio repository."""
    return AsyncMock()


@pytest.fixture
def mock_matching_engine():
    """Create mock matching engine."""
    return AsyncMock()


@pytest.fixture
def mock_event_publisher():
    """Create mock event publisher."""
    return AsyncMock()


@pytest.fixture
def mock_notification_service():
    """Create mock notification service."""
    return AsyncMock()


@pytest.fixture
def mock_risk_service():
    """Create mock risk service."""
    risk_service = AsyncMock()
    risk_service.validate_order.return_value = True
    return risk_service


@pytest.fixture
def order_service(
    mock_order_repository,
    mock_portfolio_repository,
    mock_matching_engine,
    mock_event_publisher,
    mock_notification_service,
    mock_risk_service,
):
    """Create order service with mocked dependencies."""
    return OrderService(
        order_repository=mock_order_repository,
        portfolio_repository=mock_portfolio_repository,
        matching_engine=mock_matching_engine,
        event_publisher=mock_event_publisher,
        notification_service=mock_notification_service,
        risk_service=mock_risk_service,
    )


class TestOrderService:
    """Test OrderService business logic."""

    @pytest.mark.asyncio
    async def test_place_order_success(
        self,
        order_service,
        mock_order_repository,
        mock_portfolio_repository,
        mock_matching_engine,
        mock_event_publisher,
        mock_notification_service,
    ):
        """Test successful order placement."""
        # Arrange
        user_id = uuid4()
        symbol = Symbol("AAPL", "Apple Inc.")

        order = Order(
            user_id=user_id,
            symbol=symbol,
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=100,
        )

        portfolio = Portfolio(
            user_id=user_id, cash_balance=Money(Decimal("50000"), "USD")
        )

        mock_portfolio_repository.find_by_user_id.return_value = portfolio
        mock_matching_engine.submit_order.return_value = "EXT_12345"

        # Act
        placed_order = await order_service.place_order(order)

        # Assert
        assert placed_order.status == OrderStatus.SUBMITTED
        assert placed_order.external_order_id == "EXT_12345"

        mock_order_repository.save.assert_called_once()
        mock_event_publisher.publish.assert_called_once()
        mock_notification_service.send_order_notification.assert_called_once()

    @pytest.mark.asyncio
    async def test_place_order_insufficient_funds(
        self, order_service, mock_portfolio_repository
    ):
        """Test order placement with insufficient funds."""
        # Arrange
        user_id = uuid4()
        symbol = Symbol("AAPL", "Apple Inc.")

        order = Order(
            user_id=user_id,
            symbol=symbol,
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=1000,
            price=Money(Decimal("150"), "USD"),
        )

        portfolio = Portfolio(
            user_id=user_id, cash_balance=Money(Decimal("1000"), "USD")  # Insufficient
        )

        mock_portfolio_repository.find_by_user_id.return_value = portfolio

        # Act & Assert
        with pytest.raises(InsufficientFundsError):
            await order_service.place_order(order)

    @pytest.mark.asyncio
    async def test_cancel_order_success(
        self,
        order_service,
        mock_order_repository,
        mock_matching_engine,
        mock_notification_service,
    ):
        """Test successful order cancellation."""
        # Arrange
        order_id = uuid4()
        user_id = uuid4()
        symbol = Symbol("AAPL", "Apple Inc.")

        order = Order(
            order_id=order_id,
            user_id=user_id,
            symbol=symbol,
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=Money(Decimal("150"), "USD"),
            status=OrderStatus.SUBMITTED,
            external_order_id="EXT_12345",
        )

        mock_order_repository.find_by_id.return_value = order
        mock_matching_engine.cancel_order.return_value = True

        # Act
        cancelled_order = await order_service.cancel_order(order_id)

        # Assert
        assert cancelled_order.status == OrderStatus.CANCELLED

        mock_matching_engine.cancel_order.assert_called_once_with("EXT_12345")
        mock_order_repository.save.assert_called_once()
        mock_notification_service.send_order_notification.assert_called_once()

    @pytest.mark.asyncio
    async def test_cancel_nonexistent_order(self, order_service, mock_order_repository):
        """Test cancellation of non-existent order."""
        # Arrange
        order_id = uuid4()
        mock_order_repository.find_by_id.return_value = None

        # Act & Assert
        with pytest.raises(OrderNotFoundError):
            await order_service.cancel_order(order_id)

    @pytest.mark.asyncio
    async def test_process_order_fill(
        self,
        order_service,
        mock_order_repository,
        mock_event_publisher,
        mock_notification_service,
    ):
        """Test processing of order fill."""
        # Arrange
        order_id = uuid4()
        user_id = uuid4()
        symbol = Symbol("AAPL", "Apple Inc.")

        order = Order(
            order_id=order_id,
            user_id=user_id,
            symbol=symbol,
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=Money(Decimal("150"), "USD"),
            status=OrderStatus.SUBMITTED,
        )

        mock_order_repository.find_by_id.return_value = order

        fill_price = Money(Decimal("149"), "USD")

        # Act
        filled_order = await order_service.process_order_fill(order_id, 50, fill_price)

        # Assert
        assert filled_order.filled_quantity == 50
        assert filled_order.status == OrderStatus.PARTIALLY_FILLED
        assert filled_order.average_fill_price == fill_price

        mock_order_repository.save.assert_called_once()
        mock_event_publisher.publish.assert_called_once()
        mock_notification_service.send_order_notification.assert_called_once()


class TestPortfolioService:
    """Test PortfolioService business logic."""

    @pytest.mark.asyncio
    async def test_get_portfolio_creates_default_for_new_user(self):
        """Test that portfolio service creates default portfolio for new user."""
        # Arrange
        mock_portfolio_repo = AsyncMock()
        mock_trade_repo = AsyncMock()
        mock_event_publisher = AsyncMock()

        mock_portfolio_repo.find_by_user_id.return_value = None

        portfolio_service = PortfolioService(
            portfolio_repository=mock_portfolio_repo,
            trade_repository=mock_trade_repo,
            event_publisher=mock_event_publisher,
        )

        user_id = uuid4()

        # Act
        portfolio = await portfolio_service.get_portfolio(user_id)

        # Assert
        assert portfolio.user_id == user_id
        assert portfolio.cash_balance.amount == Decimal("100000")  # Default balance
        assert portfolio.positions == {}

        mock_portfolio_repo.save.assert_called_once()

    @pytest.mark.asyncio
    async def test_deposit_cash(self):
        """Test cash deposit functionality."""
        # Arrange
        mock_portfolio_repo = AsyncMock()
        mock_trade_repo = AsyncMock()
        mock_event_publisher = AsyncMock()

        user_id = uuid4()
        initial_portfolio = Portfolio(
            user_id=user_id, cash_balance=Money(Decimal("1000"), "USD")
        )

        mock_portfolio_repo.find_by_user_id.return_value = initial_portfolio

        portfolio_service = PortfolioService(
            portfolio_repository=mock_portfolio_repo,
            trade_repository=mock_trade_repo,
            event_publisher=mock_event_publisher,
        )

        deposit_amount = Money(Decimal("500"), "USD")

        # Act
        updated_portfolio = await portfolio_service.deposit_cash(
            user_id, deposit_amount
        )

        # Assert
        assert updated_portfolio.cash_balance.amount == Decimal("1500")
        mock_portfolio_repo.save.assert_called_once()
