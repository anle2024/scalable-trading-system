"""Portfolio service - Manages user positions and balances."""

from decimal import Decimal
from typing import Dict, Optional
from uuid import UUID

from src.domain.entities import Portfolio, Money, OrderSide, Trade
from src.interfaces.repositories import PortfolioRepository, TradeRepository
from src.interfaces.services import EventPublisher
from src.services.exceptions import PortfolioNotFoundError, InsufficientFundsError


class PortfolioService:
    """Service for portfolio management operations."""

    def __init__(
        self,
        portfolio_repository: PortfolioRepository,
        trade_repository: TradeRepository,
        event_publisher: EventPublisher,
    ):
        self._portfolio_repo = portfolio_repository
        self._trade_repo = trade_repository
        self._event_publisher = event_publisher

    async def get_portfolio(self, user_id: UUID) -> Portfolio:
        """Get user's portfolio, creating one if it doesn't exist."""
        portfolio = await self._portfolio_repo.find_by_user_id(user_id)
        if not portfolio:
            # Create default portfolio with initial cash balance
            portfolio = Portfolio(
                user_id=user_id,
                positions={},
                cash_balance=Money(Decimal("100000")),  # $1000 starting balance
            )
            await self._portfolio_repo.save(portfolio)
        return portfolio

    async def update_portfolio_for_trade(
        self, trade: Trade, buyer_id: UUID, seller_id: UUID
    ) -> None:
        """Update portfolios when a trade is executed."""
        buyer_portfolio = await self.get_portfolio(buyer_id)
        seller_portfolio = await self.get_portfolio(seller_id)

        trade_value = trade.total_value

        # Update buyer portfolio
        updated_buyer = Portfolio(
            user_id=buyer_id,
            positions={
                **buyer_portfolio.positions,
                trade.symbol.ticker: buyer_portfolio.positions.get(
                    trade.symbol.ticker, 0
                )
                + trade.quantity,
            },
            cash_balance=Money(
                buyer_portfolio.cash_balance.amount - trade_value.amount,
                buyer_portfolio.cash_balance.currency,
            ),
        )

        # Update seller portfolio
        updated_seller = Portfolio(
            user_id=seller_id,
            positions={
                **seller_portfolio.positions,
                trade.symbol.ticker: seller_portfolio.positions.get(
                    trade.symbol.ticker, 0
                )
                - trade.quantity,
            },
            cash_balance=Money(
                seller_portfolio.cash_balance.amount + trade_value.amount,
                seller_portfolio.cash_balance.currency,
            ),
        )

        # Validate updated portfolios
        if updated_buyer.cash_balance.amount < 0:
            raise InsufficientFundsError(f"Buyer {buyer_id} has insufficient funds")

        if updated_seller.positions.get(trade.symbol.ticker, 0) < 0:
            raise InsufficientFundsError(
                f"Seller {seller_id} has insufficient position in {trade.symbol.ticker}"
            )

        # Save updated portfolios
        await self._portfolio_repo.save(updated_buyer)
        await self._portfolio_repo.save(updated_seller)

    async def deposit_cash(self, user_id: UUID, amount: Money) -> Portfolio:
        """Deposit cash into user's portfolio."""
        portfolio = await self.get_portfolio(user_id)

        updated_portfolio = Portfolio(
            user_id=user_id,
            positions=portfolio.positions.copy(),
            cash_balance=portfolio.cash_balance.add(amount),
        )

        await self._portfolio_repo.save(updated_portfolio)
        return updated_portfolio

    async def get_portfolio_value(
        self, user_id: UUID, current_prices: Dict[str, Money]
    ) -> Money:
        """Calculate total portfolio value including positions and cash."""
        portfolio = await self.get_portfolio(user_id)

        total_value = portfolio.cash_balance

        for ticker, quantity in portfolio.positions.items():
            if quantity > 0 and ticker in current_prices:
                position_value = current_prices[ticker].multiply(Decimal(quantity))
                total_value = total_value.add(position_value)

        return total_value

    async def get_position(self, user_id: UUID, ticker: str) -> int:
        """Get user's position in a specific symbol."""
        portfolio = await self.get_portfolio(user_id)
        return portfolio.positions.get(ticker, 0)

    async def check_buying_power(self, user_id: UUID, required_amount: Money) -> bool:
        """Check if user has sufficient buying power."""
        portfolio = await self.get_portfolio(user_id)
        return portfolio.cash_balance.amount >= required_amount.amount
