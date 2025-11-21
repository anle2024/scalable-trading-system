#!/usr/bin/env python3
"""
Advanced Trading Simulation
Simulates realistic trading scenarios with multiple users and order types
"""

import asyncio
import aiohttp
import json
import time
import random
from typing import List, Dict, Any


class TradingSimulator:
    def __init__(self, base_url="http://localhost:8000"):
        self.base_url = base_url
        self.session = None

    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def get_symbols(self) -> Dict[str, Any]:
        """Get available trading symbols"""
        async with self.session.get(f"{self.base_url}/symbols") as response:
            data: Dict[str, Any] = await response.json()
            return data

    async def get_price(self, symbol):
        """Get current price for symbol"""
        async with self.session.get(f"{self.base_url}/price/{symbol}") as response:
            if response.status == 200:
                data = await response.json()
                return data["price_in_cents"] / 100
            return None

    async def place_order(self, order_data):
        """Place a trading order"""
        async with self.session.post(
            f"{self.base_url}/order",
            json=order_data,
            headers={"Content-Type": "application/json"},
        ) as response:
            if response.status == 200:
                return await response.json()
            else:
                error_text = await response.text()
                print(f"❌ Order failed: {error_text}")
                return None

    async def get_order_status(self, order_id):
        """Check order status"""
        async with self.session.get(f"{self.base_url}/order/{order_id}") as response:
            if response.status == 200:
                return await response.json()
            return None

    async def simulate_market_maker(self, symbol: str, duration: int = 30):
        """Simulate a market maker placing buy/sell orders around current price"""
        print(f"\n🏦 Market Maker starting for {symbol} (duration: {duration}s)")

        start_time = time.time()
        orders_placed = []

        while time.time() - start_time < duration:
            current_price = await self.get_price(symbol)
            if not current_price:
                await asyncio.sleep(2)
                continue

            # Place orders slightly above/below market price
            spread = current_price * 0.005  # 0.5% spread

            # Buy order (bid)
            bid_price = current_price - spread
            buy_order = {
                "user_id": f"market_maker_{symbol}",
                "ticker": symbol,
                "side": "buy",
                "type": "limit",
                "quantity": random.randint(5, 20),
                "price_in_cents": int(bid_price * 100),
            }

            # Sell order (ask)
            ask_price = current_price + spread
            sell_order = {
                "user_id": f"market_maker_{symbol}",
                "ticker": symbol,
                "side": "sell",
                "type": "limit",
                "quantity": random.randint(5, 20),
                "price_in_cents": int(ask_price * 100),
            }

            # Place orders
            buy_result = await self.place_order(buy_order)
            sell_result = await self.place_order(sell_order)

            if buy_result:
                orders_placed.append(buy_result)
                print(f"📈 MM Buy: {buy_order['quantity']} {symbol} @ ${bid_price:.2f}")

            if sell_result:
                orders_placed.append(sell_result)
                print(
                    f"📉 MM Sell: {sell_order['quantity']} {symbol} @ ${ask_price:.2f}"
                )

            await asyncio.sleep(random.uniform(3, 8))  # Wait 3-8 seconds

        print(
            f"🏦 Market Maker for {symbol} completed. Orders placed: {len(orders_placed)}"
        )
        return orders_placed

    async def simulate_retail_trader(
        self, user_id: str, symbols: List[str], duration: int = 25
    ):
        """Simulate a retail trader with various trading patterns"""
        print(f"\n👤 Retail Trader {user_id} starting (duration: {duration}s)")

        start_time = time.time()
        trades_made = 0

        while time.time() - start_time < duration:
            symbol = random.choice(symbols)
            current_price = await self.get_price(symbol)

            if not current_price:
                await asyncio.sleep(3)
                continue

            # Trading strategies
            strategy = random.choice(["momentum", "contrarian", "breakout"])

            if strategy == "momentum":
                # Buy on upward momentum, sell on downward
                side = random.choice(["buy", "sell"])
                order_type = "market" if random.random() < 0.7 else "limit"

            elif strategy == "contrarian":
                # Buy low, sell high
                price_change = random.uniform(-0.02, 0.02)  # Simulate price perception
                side = "buy" if price_change < 0 else "sell"
                order_type = "limit"  # Contrarians use limit orders

            else:  # breakout
                # Aggressive market orders
                side = random.choice(["buy", "sell"])
                order_type = "market"

            quantity = random.randint(1, 10)

            order_data = {
                "user_id": user_id,
                "ticker": symbol,
                "side": side,
                "type": order_type,
                "quantity": quantity,
            }

            # Add price for limit orders
            if order_type == "limit":
                price_variation = random.uniform(0.98, 1.02)  # ±2% from current price
                limit_price = current_price * price_variation
                order_data["price_in_cents"] = int(limit_price * 100)

            result = await self.place_order(order_data)
            if result:
                trades_made += 1
                price_str = (
                    f" @ ${order_data.get('price_in_cents', 0) / 100:.2f}"
                    if order_type == "limit"
                    else ""
                )
                print(
                    f"🎯 {user_id}: {side.upper()} {quantity} {symbol}{price_str} ({strategy})"
                )

            await asyncio.sleep(random.uniform(4, 12))  # Wait 4-12 seconds

        print(f"👤 Trader {user_id} completed. Trades made: {trades_made}")
        return trades_made

    async def simulate_algorithmic_trader(
        self, algo_name: str, symbols: List[str], duration: int = 20
    ):
        """Simulate algorithmic trading with high-frequency patterns"""
        print(f"\n🤖 Algorithmic Trader '{algo_name}' starting (duration: {duration}s)")

        start_time = time.time()
        orders_placed = 0

        while time.time() - start_time < duration:
            # Algo trades multiple symbols rapidly
            for symbol in random.sample(symbols, min(2, len(symbols))):
                current_price = await self.get_price(symbol)
                if not current_price:
                    continue

                # High-frequency pattern: small quantities, tight spreads
                for _ in range(random.randint(1, 3)):  # Burst of orders
                    side = random.choice(["buy", "sell"])
                    quantity = random.randint(1, 5)  # Small quantities

                    # Very tight pricing around current price
                    price_adjustment = random.uniform(0.999, 1.001)  # ±0.1%
                    limit_price = current_price * price_adjustment

                    order_data = {
                        "user_id": algo_name,
                        "ticker": symbol,
                        "side": side,
                        "type": "limit",
                        "quantity": quantity,
                        "price_in_cents": int(limit_price * 100),
                    }

                    result = await self.place_order(order_data)
                    if result:
                        orders_placed += 1
                        print(
                            f"⚡ {algo_name}: {side.upper()} {quantity} {symbol} @ ${limit_price:.2f}"
                        )

                    await asyncio.sleep(0.5)  # Very short delays

            await asyncio.sleep(random.uniform(2, 5))  # Brief pause between bursts

        print(f"🤖 Algo '{algo_name}' completed. Orders placed: {orders_placed}")
        return orders_placed


async def run_comprehensive_simulation():
    """Run a comprehensive trading simulation with multiple participant types"""

    print("🚀 Starting Comprehensive Trading Simulation")
    print("=" * 60)

    async with TradingSimulator() as sim:
        # Get available symbols
        symbols_response = await sim.get_symbols()
        symbols = [s["ticker"] for s in symbols_response["symbols"]]
        print(f"📊 Available symbols: {', '.join(symbols)}")

        # Show initial prices
        print("\n💰 Current Market Prices:")
        for symbol in symbols:
            price = await sim.get_price(symbol)
            if price:
                print(f"   {symbol}: ${price:.2f}")

        print(f"\n⏰ Starting simulation with {len(symbols)} symbols...")
        print("🎭 Participants: Market Makers, Retail Traders, Algorithmic Traders")

        # Create simulation tasks
        tasks = []

        # Market makers for major symbols
        major_symbols = symbols[:3]  # Focus on first 3 symbols
        for symbol in major_symbols:
            tasks.append(sim.simulate_market_maker(symbol, duration=30))

        # Retail traders
        for i in range(3):
            user_id = f"retail_trader_{i+1}"
            tasks.append(sim.simulate_retail_trader(user_id, symbols, duration=25))

        # Algorithmic traders
        for i in range(2):
            algo_name = f"algo_trader_{i+1}"
            tasks.append(
                sim.simulate_algorithmic_trader(algo_name, symbols, duration=20)
            )

        print(f"\n🎬 Running {len(tasks)} concurrent trading simulations...")

        # Run all simulations concurrently
        start_time = time.time()
        results = await asyncio.gather(*tasks, return_exceptions=True)
        elapsed_time = time.time() - start_time

        # Summary
        print("\n" + "=" * 60)
        print("📈 SIMULATION COMPLETED")
        print(f"⏱️  Total Duration: {elapsed_time:.1f} seconds")
        print(
            f"🎯 Tasks Completed: {len([r for r in results if not isinstance(r, Exception)])}/{len(tasks)}"
        )

        if any(isinstance(r, Exception) for r in results):
            print(
                "⚠️  Some tasks encountered errors (this is normal in high-load scenarios)"
            )

        # Show final prices
        print("\n💰 Final Market Prices:")
        for symbol in symbols:
            price = await sim.get_price(symbol)
            if price:
                print(f"   {symbol}: ${price:.2f}")

        print(f"\n✅ Scalable Trading System simulation completed successfully!")
        print(
            "🏁 The system handled multiple concurrent traders, market makers, and algorithms."
        )


if __name__ == "__main__":
    asyncio.run(run_comprehensive_simulation())
