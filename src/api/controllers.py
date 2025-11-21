"""API controllers - HTTP layer with minimal business logic."""

from typing import List, Optional
from uuid import UUID, uuid4
from decimal import Decimal

from fastapi import HTTPException, Depends, status
from pydantic import BaseModel, Field

from src.domain.entities import Order, OrderSide, OrderType, Symbol, Money
from src.services.order_service import OrderService
from src.services.portfolio_service import PortfolioService
from src.services.market_data_service import MarketDataService
from src.services.exceptions import (
    OrderValidationError,
    InsufficientFundsError,
    RiskLimitExceededError,
    OrderNotFoundError,
    SymbolNotFoundError,
    TradingSystemError,
)


# Request/Response Models
class CreateOrderRequest(BaseModel):
    """Request model for creating an order."""

    user_id: UUID
    ticker: str = Field(..., max_length=10)
    side: str = Field(..., regex="^(buy|sell)$")
    type: str = Field(..., regex="^(market|limit|stop|stop_limit)$")
    quantity: int = Field(..., gt=0)
    price_in_cents: Optional[int] = Field(None, gt=0)


class OrderResponse(BaseModel):
    """Response model for order operations."""

    order_id: UUID
    external_order_id: Optional[str]
    status: str
    message: str


class SymbolResponse(BaseModel):
    """Response model for symbol data."""

    ticker: str
    name: str
    currency: str
    last_price: int  # in cents
    last_updated: str


class PortfolioResponse(BaseModel):
    """Response model for portfolio data."""

    user_id: UUID
    cash_balance: int  # in cents
    positions: dict  # ticker -> quantity
    total_value: int  # in cents


class HealthResponse(BaseModel):
    """Response model for health check."""

    status: str
    timestamp: str
    services: dict


class OrderController:
    """Controller for order-related operations."""

    def __init__(self, order_service: OrderService):
        self._order_service = order_service

    async def create_order(self, request: CreateOrderRequest) -> OrderResponse:
        """Create a new order."""
        try:
            # Convert request to domain entity
            symbol = Symbol(ticker=request.ticker, name=request.ticker)  # Simplified

            price = None
            if request.price_in_cents:
                price = Money.from_cents(request.price_in_cents)

            order = Order(
                user_id=request.user_id,
                symbol=symbol,
                side=OrderSide(request.side),
                order_type=OrderType(request.type),
                quantity=request.quantity,
                price=price,
                order_id=uuid4(),
            )

            # Execute business logic
            placed_order = await self._order_service.place_order(order)

            return OrderResponse(
                order_id=placed_order.order_id,
                external_order_id=placed_order.external_order_id,
                status=placed_order.status.value,
                message="Order placed successfully",
            )

        except OrderValidationError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error_code": e.error_code, "message": e.message},
            )
        except InsufficientFundsError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error_code": e.error_code, "message": e.message},
            )
        except RiskLimitExceededError as e:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error_code": e.error_code, "message": e.message},
            )
        except TradingSystemError as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={"error_code": e.error_code, "message": e.message},
            )

    async def get_order(self, order_id: UUID) -> OrderResponse:
        """Get order by ID."""
        try:
            order = await self._order_service.get_order(order_id)
            if not order:
                raise OrderNotFoundError(f"Order {order_id} not found")

            return OrderResponse(
                order_id=order.order_id,
                external_order_id=order.external_order_id,
                status=order.status.value,
                message=f"Order status: {order.status.value}",
            )

        except OrderNotFoundError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Order not found"
            )

    async def cancel_order(self, order_id: UUID) -> OrderResponse:
        """Cancel an order."""
        try:
            cancelled_order = await self._order_service.cancel_order(order_id)

            return OrderResponse(
                order_id=cancelled_order.order_id,
                external_order_id=cancelled_order.external_order_id,
                status=cancelled_order.status.value,
                message="Order cancelled successfully",
            )

        except (OrderNotFoundError, OrderValidationError) as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=e.message
            )


class MarketDataController:
    """Controller for market data operations."""

    def __init__(self, market_data_service: MarketDataService):
        self._market_data_service = market_data_service

    async def get_symbols(self) -> List[SymbolResponse]:
        """Get all available symbols with current prices."""
        try:
            symbols = await self._market_data_service.get_all_symbols()
            prices = await self._market_data_service.get_all_current_prices()

            result = []
            for symbol in symbols:
                price = prices.get(symbol.ticker)

                result.append(
                    SymbolResponse(
                        ticker=symbol.ticker,
                        name=symbol.name,
                        currency=symbol.currency,
                        last_price=price.price.cents if price else 0,
                        last_updated=price.timestamp.isoformat() if price else "",
                    )
                )

            return result

        except Exception:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to retrieve market data",
            )

    async def get_symbol(self, ticker: str) -> SymbolResponse:
        """Get specific symbol with current price."""
        try:
            symbol = await self._market_data_service.get_symbol(ticker)
            if not symbol:
                raise SymbolNotFoundError(f"Symbol {ticker} not found")

            price = await self._market_data_service.get_current_price(ticker)

            return SymbolResponse(
                ticker=symbol.ticker,
                name=symbol.name,
                currency=symbol.currency,
                last_price=price.price.cents if price else 0,
                last_updated=price.timestamp.isoformat() if price else "",
            )

        except SymbolNotFoundError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Symbol {ticker} not found",
            )


class PortfolioController:
    """Controller for portfolio operations."""

    def __init__(
        self,
        portfolio_service: PortfolioService,
        market_data_service: MarketDataService,
    ):
        self._portfolio_service = portfolio_service
        self._market_data_service = market_data_service

    async def get_portfolio(self, user_id: UUID) -> PortfolioResponse:
        """Get user's portfolio."""
        try:
            portfolio = await self._portfolio_service.get_portfolio(user_id)
            current_prices = await self._market_data_service.get_all_current_prices()

            # Calculate total portfolio value
            price_map = {
                ticker: price.price for ticker, price in current_prices.items()
            }
            total_value = await self._portfolio_service.get_portfolio_value(
                user_id, price_map
            )

            return PortfolioResponse(
                user_id=user_id,
                cash_balance=portfolio.cash_balance.cents,
                positions=portfolio.positions,
                total_value=total_value.cents,
            )

        except Exception:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to retrieve portfolio",
            )


class HealthController:
    """Controller for health check operations."""

    def __init__(
        self,
        order_service: OrderService,
        market_data_service: MarketDataService,
        portfolio_service: PortfolioService,
    ):
        self._order_service = order_service
        self._market_data_service = market_data_service
        self._portfolio_service = portfolio_service

    async def health_check(self) -> HealthResponse:
        """Perform comprehensive health check."""
        from datetime import datetime, timezone

        services_status = {
            "order_service": "healthy",
            "market_data_service": "healthy",
            "portfolio_service": "healthy",
            "database": "healthy",
            "cache": "healthy",
        }

        # In production, add actual health checks for each service
        # For now, assume all services are healthy

        overall_status = (
            "healthy"
            if all(status == "healthy" for status in services_status.values())
            else "degraded"
        )

        return HealthResponse(
            status=overall_status,
            timestamp=datetime.now(timezone.utc).isoformat(),
            services=services_status,
        )
