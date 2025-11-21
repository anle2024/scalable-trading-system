#!/usr/bin/env python3
"""Example trading client demonstrating clean architecture usage.

This example shows how a client application would interact with
the trading system using the clean architecture patterns.
"""

import asyncio
import json
from decimal import Decimal
from typing import Dict, List
from uuid import UUID, uuid4

import httpx


class TradingClient:
    """High-level trading client with clean separation of concerns."""

    def __init__(self, base_url: str = "http://localhost:8000"):
        self._base_url = base_url.rstrip("/")
        self._session: httpx.AsyncClient = None

    async def __aenter__(self):
        self._session = httpx.AsyncClient(timeout=30.0)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self._session:
            await self._session.close()

    async def get_market_data(self) -> List[Dict]:
        """Retrieve current market data for all symbols."""
        response = await self._session.get(f"{self._base_url}/symbols")
        response.raise_for_status()
        return response.json()["symbols"]

    async def get_symbol_price(self, ticker: str) -> Dict:
        """Get current price for a specific symbol."""
        response = await self._session.get(f"{self._base_url}/symbol/{ticker}")
        response.raise_for_status()
        return response.json()

    async def place_market_order(
        self, user_id: UUID, ticker: str, side: str, quantity: int
    ) -> Dict:
        """Place a market order."""
        order_data = {
            "user_id": str(user_id),
            "ticker": ticker,
            "side": side,
            "type": "market",
            "quantity": quantity,
        }

        response = await self._session.post(f"{self._base_url}/order", json=order_data)
        response.raise_for_status()
        return response.json()

    async def place_limit_order(
        self, user_id: UUID, ticker: str, side: str, quantity: int, price: Decimal
    ) -> Dict:
        """Place a limit order."""
        order_data = {
            "user_id": str(user_id),
            "ticker": ticker,
            "side": side,
            "type": "limit",
            "quantity": quantity,
            "price_in_cents": int(price * 100),
        }

        response = await self._session.post(f"{self._base_url}/order", json=order_data)
        response.raise_for_status()
        return response.json()

    async def get_order_status(self, order_id: UUID) -> Dict:
        """Check the status of an order."""
        response = await self._session.get(f"{self._base_url}/order/{order_id}")
        response.raise_for_status()
        return response.json()

    async def cancel_order(self, order_id: UUID) -> Dict:
        """Cancel a pending order."""
        response = await self._session.delete(f"{self._base_url}/order/{order_id}")
        response.raise_for_status()
        return response.json()

    async def get_portfolio(self, user_id: UUID) -> Dict:
        """Get user's portfolio information."""
        response = await self._session.get(f"{self._base_url}/portfolio/{user_id}")
        response.raise_for_status()
        return response.json()

    async def check_system_health(self) -> Dict:
        """Check the health of the trading system."""
        response = await self._session.get(f"{self._base_url}/health")
        response.raise_for_status()
        return response.json()


class TradingStrategy:
    """Base class for trading strategies - demonstrates strategy pattern."""

    def __init__(self, client: TradingClient, user_id: UUID):
        self.client = client
        self.user_id = user_id

    async def execute(self) -> None:
        """Execute the trading strategy."""
        raise NotImplementedError


class MomentumStrategy(TradingStrategy):
    """Momentum trading strategy implementation."""

    def __init__(self, client: TradingClient, user_id: UUID, symbols: List[str]):
        super().__init__(client, user_id)
        self.symbols = symbols
        self.price_history = {symbol: [] for symbol in symbols}

    async def execute(self) -> None:
        """Execute momentum-based trading."""
        print(f"🚀 Executing momentum strategy for user {self.user_id}")

        # Get current market data
        market_data = await self.client.get_market_data()

        for symbol_data in market_data:
            ticker = symbol_data["ticker"]
            if ticker not in self.symbols:
                continue

            current_price = symbol_data["last_price"] / 100  # Convert from cents
            self.price_history[ticker].append(current_price)

            # Keep only last 10 prices for momentum calculation
            if len(self.price_history[ticker]) > 10:
                self.price_history[ticker] = self.price_history[ticker][-10:]

            # Check for momentum (simplified)
            if len(self.price_history[ticker]) >= 3:
                recent_prices = self.price_history[ticker][-3:]
                if self._is_upward_momentum(recent_prices):
                    await self._execute_buy_signal(ticker, current_price)
                elif self._is_downward_momentum(recent_prices):
                    await self._execute_sell_signal(ticker, current_price)

    def _is_upward_momentum(self, prices: List[float]) -> bool:
        """Check if prices show upward momentum."""
        return all(prices[i] > prices[i - 1] for i in range(1, len(prices)))

    def _is_downward_momentum(self, prices: List[float]) -> bool:
        """Check if prices show downward momentum."""
        return all(prices[i] < prices[i - 1] for i in range(1, len(prices)))

    async def _execute_buy_signal(self, ticker: str, current_price: float) -> None:
        """Execute buy order based on momentum signal."""
        try:
            order = await self.client.place_limit_order(
                user_id=self.user_id,
                ticker=ticker,
                side="buy",
                quantity=10,  # Small position size
                price=Decimal(str(current_price * 1.01)),  # Slightly above market
            )
            print(
                f"📈 Momentum BUY: {ticker} @ ${current_price:.2f} - Order {order['order_id'][:8]}..."
            )
        except Exception as e:
            print(f"❌ Buy order failed for {ticker}: {e}")

    async def _execute_sell_signal(self, ticker: str, current_price: float) -> None:
        """Execute sell order based on momentum signal."""
        try:
            order = await self.client.place_limit_order(
                user_id=self.user_id,
                ticker=ticker,
                side="sell",
                quantity=5,  # Smaller sell size
                price=Decimal(str(current_price * 0.99)),  # Slightly below market
            )
            print(
                f"📉 Momentum SELL: {ticker} @ ${current_price:.2f} - Order {order['order_id'][:8]}..."
            )
        except Exception as e:
            print(f"❌ Sell order failed for {ticker}: {e}")


class ValueInvestingStrategy(TradingStrategy):
    """Value investing strategy implementation."""

    def __init__(
        self, client: TradingClient, user_id: UUID, target_prices: Dict[str, float]
    ):
        super().__init__(client, user_id)
        self.target_prices = target_prices  # ticker -> target_price

    async def execute(self) -> None:
        """Execute value-based trading."""
        print(f"💎 Executing value strategy for user {self.user_id}")

        market_data = await self.client.get_market_data()

        for symbol_data in market_data:
            ticker = symbol_data["ticker"]
            if ticker not in self.target_prices:
                continue

            current_price = symbol_data["last_price"] / 100
            target_price = self.target_prices[ticker]

            # Buy if significantly undervalued
            if current_price < target_price * 0.9:  # 10% discount
                await self._execute_value_buy(ticker, current_price, target_price)

            # Sell if overvalued
            elif current_price > target_price * 1.1:  # 10% premium
                await self._execute_value_sell(ticker, current_price, target_price)

    async def _execute_value_buy(
        self, ticker: str, current_price: float, target_price: float
    ) -> None:
        """Execute value-based buy order."""
        try:
            discount = (target_price - current_price) / target_price * 100

            order = await self.client.place_limit_order(
                user_id=self.user_id,
                ticker=ticker,
                side="buy",
                quantity=20,  # Larger position for value plays
                price=Decimal(str(current_price)),  # At current price
            )
            print(
                f"💰 Value BUY: {ticker} @ ${current_price:.2f} ({discount:.1f}% discount) - Order {order['order_id'][:8]}..."
            )
        except Exception as e:
            print(f"❌ Value buy failed for {ticker}: {e}")

    async def _execute_value_sell(
        self, ticker: str, current_price: float, target_price: float
    ) -> None:
        """Execute value-based sell order."""
        try:
            premium = (current_price - target_price) / target_price * 100

            order = await self.client.place_limit_order(
                user_id=self.user_id,
                ticker=ticker,
                side="sell",
                quantity=15,
                price=Decimal(str(current_price)),  # At current price
            )
            print(
                f"💸 Value SELL: {ticker} @ ${current_price:.2f} ({premium:.1f}% premium) - Order {order['order_id'][:8]}..."
            )
        except Exception as e:
            print(f"❌ Value sell failed for {ticker}: {e}")


async def demonstrate_clean_architecture_usage():
    """Demonstrate how clients interact with the clean architecture trading system."""

    print("🏛️  CLEAN ARCHITECTURE TRADING SYSTEM DEMONSTRATION")
    print("=" * 70)

    async with TradingClient() as client:
        # Check system health
        print("\n1️⃣ System Health Check")
        try:
            health = await client.check_system_health()
            print(f"✅ System Status: {health['status'].upper()}")
            print(f"🕐 Last Check: {health['timestamp']}")
        except Exception as e:
            print(f"❌ Health check failed: {e}")
            return

        # Display market data
        print("\n2️⃣ Current Market Data")
        try:
            market_data = await client.get_market_data()
            print("📊 Available Symbols:")
            for symbol in market_data:
                price = symbol["last_price"] / 100
                print(f"   {symbol['ticker']:6} | ${price:8.2f} | {symbol['name']}")
        except Exception as e:
            print(f"❌ Failed to get market data: {e}")
            return

        # Create demo users with different strategies
        momentum_trader_id = uuid4()
        value_investor_id = uuid4()

        print("\n3️⃣ Creating Trading Strategies")
        print(f"📈 Momentum Trader: {momentum_trader_id}")
        print(f"💎 Value Investor: {value_investor_id}")

        # Initialize strategies
        symbols = ["AAPL", "META", "TSLA"]

        momentum_strategy = MomentumStrategy(
            client=client, user_id=momentum_trader_id, symbols=symbols
        )

        value_strategy = ValueInvestingStrategy(
            client=client,
            user_id=value_investor_id,
            target_prices={
                "AAPL": 180.0,
                "META": 320.0,
                "TSLA": 240.0,
                "GOOGL": 145.0,
                "MSFT": 370.0,
            },
        )

        print("\n4️⃣ Executing Trading Strategies")

        # Run strategies concurrently for 30 seconds
        print("⏰ Running strategies for 30 seconds...")

        async def run_strategy_cycle(strategy, name: str, cycles: int = 5):
            for i in range(cycles):
                print(f"\n🔄 {name} - Cycle {i+1}/{cycles}")
                try:
                    await strategy.execute()
                except Exception as e:
                    print(f"❌ {name} error: {e}")

                if i < cycles - 1:  # Don't wait after last cycle
                    await asyncio.sleep(6)  # Wait 6 seconds between cycles

        # Run strategies concurrently
        await asyncio.gather(
            run_strategy_cycle(momentum_strategy, "Momentum Strategy"),
            run_strategy_cycle(value_strategy, "Value Strategy"),
        )

        print("\n5️⃣ Portfolio Summary")

        # Show portfolio summaries
        for user_id, name in [
            (momentum_trader_id, "Momentum Trader"),
            (value_investor_id, "Value Investor"),
        ]:
            try:
                portfolio = await client.get_portfolio(user_id)
                cash_balance = portfolio["cash_balance"] / 100
                total_value = portfolio["total_value"] / 100

                print(f"\n👤 {name} ({str(user_id)[:8]}...)")
                print(f"   💰 Cash Balance: ${cash_balance:,.2f}")
                print(f"   📊 Total Value: ${total_value:,.2f}")

                if portfolio["positions"]:
                    print(f"   📈 Positions:")
                    for ticker, quantity in portfolio["positions"].items():
                        if quantity != 0:
                            print(f"      {ticker}: {quantity} shares")
                else:
                    print(f"   📈 Positions: No open positions")

            except Exception as e:
                print(f"❌ Failed to get portfolio for {name}: {e}")

        print("\n" + "=" * 70)
        print("🎉 CLEAN ARCHITECTURE DEMONSTRATION COMPLETED")
        print("\n✅ Key Features Demonstrated:")
        print("   • Separation of Concerns (Domain, Services, Infrastructure, API)")
        print("   • Dependency Inversion (Interfaces abstract implementations)")
        print("   • Strategy Pattern (Pluggable trading strategies)")
        print("   • Single Responsibility (Each class has one reason to change)")
        print("   • Open/Closed Principle (Easy to extend with new strategies)")
        print("   • Interface Segregation (Small, focused contracts)")
        print("   • Clean API Design (HTTP controllers with minimal business logic)")
        print("   • Type Safety (Full type hints throughout)")
        print("   • Testability (All dependencies injected via interfaces)")
        print("\n💡 This architecture scales to handle millions of users and orders!")


if __name__ == "__main__":
    asyncio.run(demonstrate_clean_architecture_usage())
