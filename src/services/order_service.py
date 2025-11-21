"""Order service - Application layer business logic."""

from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from src.domain.entities import (
    Order,
    OrderStatus,
    OrderSide,
    Money,
    OrderPlacedEvent,
    OrderFilledEvent,
    Portfolio,
)
from src.interfaces.repositories import OrderRepository, PortfolioRepository
from src.interfaces.services import (
    OrderMatchingEngine,
    EventPublisher,
    NotificationService,
    RiskManagementService,
)
from src.services.exceptions import (
    OrderValidationError,
    InsufficientFundsError,
    RiskLimitExceededError,
    OrderNotFoundError,
)


class OrderService:
    """Service for order management operations."""

    def __init__(
        self,
        order_repository: OrderRepository,
        portfolio_repository: PortfolioRepository,
        matching_engine: OrderMatchingEngine,
        event_publisher: EventPublisher,
        notification_service: NotificationService,
        risk_service: RiskManagementService,
    ):
        self._order_repo = order_repository
        self._portfolio_repo = portfolio_repository
        self._matching_engine = matching_engine
        self._event_publisher = event_publisher
        self._notification_service = notification_service
        self._risk_service = risk_service

    async def place_order(self, order: Order) -> Order:
        """Place a new order with validation and risk checks."""
        # Validate order business rules
        await self._validate_order(order)

        # Check risk limits
        if not await self._risk_service.validate_order(order, order.user_id):
            raise RiskLimitExceededError(f"Order {order.order_id} exceeds risk limits")

        # Check portfolio constraints
        await self._validate_portfolio_constraints(order)

        # Submit to matching engine
        external_order_id = await self._matching_engine.submit_order(order)

        # Update order with external ID and submitted status
        updated_order = Order(
            user_id=order.user_id,
            symbol=order.symbol,
            side=order.side,
            order_type=order.order_type,
            quantity=order.quantity,
            price=order.price,
            order_id=order.order_id,
            external_order_id=external_order_id,
            status=OrderStatus.SUBMITTED,
            created_at=order.created_at,
            updated_at=order.updated_at,
            filled_quantity=order.filled_quantity,
            average_fill_price=order.average_fill_price,
        )

        # Persist order
        await self._order_repo.save(updated_order)

        # Publish event
        await self._event_publisher.publish(OrderPlacedEvent(updated_order))

        # Send notification
        await self._notification_service.send_order_notification(
            order.user_id, updated_order, "Order placed successfully"
        )

        return updated_order

    async def cancel_order(self, order_id: UUID) -> Order:
        """Cancel an existing order."""
        order = await self._order_repo.find_by_id(order_id)
        if not order:
            raise OrderNotFoundError(f"Order {order_id} not found")

        if not order.can_be_cancelled():
            raise OrderValidationError(
                f"Order {order_id} cannot be cancelled in {order.status.value} status"
            )

        # Cancel in matching engine
        success = await self._matching_engine.cancel_order(order.external_order_id)
        if not success:
            raise OrderValidationError(
                f"Failed to cancel order {order_id} in matching engine"
            )

        # Update order status
        cancelled_order = order.cancel()
        await self._order_repo.save(cancelled_order)

        # Send notification
        await self._notification_service.send_order_notification(
            order.user_id, cancelled_order, "Order cancelled successfully"
        )

        return cancelled_order

    async def get_order(self, order_id: UUID) -> Optional[Order]:
        """Retrieve order by ID."""
        return await self._order_repo.find_by_id(order_id)

    async def get_user_orders(self, user_id: UUID) -> List[Order]:
        """Retrieve all orders for a user."""
        return await self._order_repo.find_by_user_id(user_id)

    async def process_order_fill(
        self, order_id: UUID, fill_quantity: int, fill_price: Money
    ) -> Order:
        """Process an order fill from the matching engine."""
        order = await self._order_repo.find_by_id(order_id)
        if not order:
            raise OrderNotFoundError(f"Order {order_id} not found")

        if not order.can_be_filled(fill_quantity):
            raise OrderValidationError(
                f"Cannot fill order {order_id} with quantity {fill_quantity}"
            )

        # Apply fill to order
        filled_order = order.apply_fill(fill_quantity, fill_price)
        await self._order_repo.save(filled_order)

        # Publish fill event
        await self._event_publisher.publish(
            OrderFilledEvent(filled_order, fill_quantity, fill_price)
        )

        # Send notification
        message = (
            f"Order filled: {fill_quantity} shares at {fill_price.amount}"
            if filled_order.status == OrderStatus.PARTIALLY_FILLED
            else f"Order completely filled at average price {filled_order.average_fill_price.amount}"
        )
        await self._notification_service.send_order_notification(
            order.user_id, filled_order, message
        )

        return filled_order

    async def _validate_order(self, order: Order) -> None:
        """Validate order business rules."""
        if order.quantity <= 0:
            raise OrderValidationError("Order quantity must be positive")

        if order.price and order.price.amount <= 0:
            raise OrderValidationError("Order price must be positive")

    async def _validate_portfolio_constraints(self, order: Order) -> None:
        """Validate order against portfolio constraints."""
        portfolio = await self._portfolio_repo.find_by_user_id(order.user_id)
        if not portfolio:
            # Create default portfolio for new user
            portfolio = Portfolio(order.user_id)

        # For market orders, we need current price for validation
        # This would typically come from a price service
        estimated_price = order.price or Money(Decimal("100"))  # Placeholder

        if not portfolio.can_place_order(order, estimated_price):
            if order.side == OrderSide.BUY:
                raise InsufficientFundsError("Insufficient cash balance for buy order")
            else:
                raise InsufficientFundsError(
                    f"Insufficient position in {order.symbol.ticker} for sell order"
                )
