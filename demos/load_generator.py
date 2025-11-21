"""
Load Generator - Simulates multiple trading clients
Generates realistic order flows and price monitoring
"""

import asyncio
import argparse
import json
import random
import statistics
import time
from datetime import datetime, timezone
from typing import List, Dict, Optional
import signal

import httpx
import aiohttp
from aiohttp_sse_client import client as sse_client


class TradingClient:
    """Simulates a single trading client"""

    def __init__(self, client_id: str, api_base_url: str, user_id: str):
        self.client_id = client_id
        self.api_base_url = api_base_url
        self.user_id = user_id
        self.http_client = None
        self.sse_session = None

        # Trading state
        self.watchlist = random.sample(
            ["AAPL", "META", "TSLA", "GOOGL", "MSFT"], k=random.randint(2, 4)
        )
        self.open_orders: List[str] = []  # Order IDs
        self.last_prices: Dict[str, int] = {}  # Symbol -> price in cents

        # Metrics
        self.orders_placed = 0
        self.orders_cancelled = 0
        self.price_updates_received = 0
        self.errors = 0

        # Behavior parameters
        self.order_frequency = random.uniform(0.1, 0.5)  # Orders per second
        self.cancel_probability = 0.15  # 15% chance to cancel open orders
        self.limit_order_ratio = 0.7  # 70% limit orders, 30% market orders

    async def start(self):
        """Start the trading client"""
        try:
            # Initialize HTTP client
            self.http_client = httpx.AsyncClient(timeout=30.0)

            # Initialize SSE session for price streaming
            self.sse_session = aiohttp.ClientSession()

            # Start concurrent tasks
            await asyncio.gather(
                self.stream_prices(), self.trading_loop(), return_exceptions=True
            )

        except Exception as e:
            print(f"Client {self.client_id} error: {e}")
        finally:
            await self.cleanup()

    async def cleanup(self):
        """Clean up resources"""
        if self.http_client:
            await self.http_client.aclose()
        if self.sse_session:
            await self.sse_session.close()

    async def stream_prices(self):
        """Stream price updates via SSE"""
        try:
            watchlist_str = ",".join(self.watchlist)
            url = f"{self.api_base_url}/prices/stream?ticker={watchlist_str}"

            print(
                f"Client {self.client_id} starting price stream for: {self.watchlist}"
            )

            async with sse_client.EventSource(
                url, session=self.sse_session
            ) as event_source:
                async for event in event_source:
                    if event.data:
                        try:
                            if event.data.strip() and not event.data.startswith(":"):
                                data = json.loads(event.data)
                                if "ticker" in data and "priceInCents" in data:
                                    ticker = data["ticker"]
                                    price = data["priceInCents"]
                                    self.last_prices[ticker] = price
                                    self.price_updates_received += 1
                        except json.JSONDecodeError:
                            pass  # Ignore malformed JSON
                        except Exception as e:
                            print(f"Client {self.client_id} price stream error: {e}")
                            self.errors += 1

        except Exception as e:
            print(f"Client {self.client_id} SSE error: {e}")
            self.errors += 1

    async def trading_loop(self):
        """Main trading loop"""
        while True:
            try:
                # Wait before next action
                await asyncio.sleep(1 / self.order_frequency + random.uniform(0, 2))

                # Decide what to do
                action = random.choices(
                    ["place_order", "cancel_order", "check_orders"],
                    weights=[0.7, 0.2, 0.1],
                    k=1,
                )[0]

                if action == "place_order":
                    await self.place_random_order()
                elif action == "cancel_order" and self.open_orders:
                    if random.random() < self.cancel_probability:
                        await self.cancel_random_order()
                elif action == "check_orders":
                    await self.check_order_status()

            except Exception as e:
                print(f"Client {self.client_id} trading loop error: {e}")
                self.errors += 1
                await asyncio.sleep(5)  # Wait before retrying

    async def place_random_order(self):
        """Place a random order"""
        try:
            # Choose random symbol from watchlist
            ticker = random.choice(self.watchlist)
            side = random.choice(["buy", "sell"])
            quantity = random.randint(1, 100)

            # Determine order type
            if random.random() < self.limit_order_ratio:
                order_type = "limit"
                # Get current price and add some spread
                current_price = self.last_prices.get(ticker)
                if current_price:
                    if side == "buy":
                        # Buy limit slightly below market
                        price_in_cents = int(current_price * random.uniform(0.95, 0.99))
                    else:
                        # Sell limit slightly above market
                        price_in_cents = int(current_price * random.uniform(1.01, 1.05))
                else:
                    # No current price, use reasonable default
                    price_in_cents = random.randint(10000, 50000)  # $100-$500
            else:
                order_type = "market"
                price_in_cents = None

            order_request = {
                "userId": self.user_id,
                "side": side,
                "type": order_type,
                "ticker": ticker,
                "quantity": quantity,
            }

            if price_in_cents:
                order_request["priceInCents"] = price_in_cents

            # Place order
            start_time = time.time()
            response = await self.http_client.post(
                f"{self.api_base_url}/order", json=order_request
            )
            latency = time.time() - start_time

            if response.status_code == 200:
                result = response.json()
                order_id = result["orderId"]
                self.open_orders.append(order_id)
                self.orders_placed += 1

                print(
                    f"Client {self.client_id} placed {side} {order_type} order for {quantity} {ticker} "
                    f"{'at $' + str(price_in_cents/100) if price_in_cents else 'at market'} "
                    f"(latency: {latency:.3f}s)"
                )
            else:
                print(f"Client {self.client_id} order failed: {response.status_code}")
                self.errors += 1

        except Exception as e:
            print(f"Client {self.client_id} order error: {e}")
            self.errors += 1

    async def cancel_random_order(self):
        """Cancel a random open order"""
        try:
            if not self.open_orders:
                return

            order_id = random.choice(self.open_orders)

            response = await self.http_client.delete(
                f"{self.api_base_url}/order/{order_id}"
            )

            if response.status_code == 200:
                result = response.json()
                if result.get("success"):
                    self.open_orders.remove(order_id)
                    self.orders_cancelled += 1
                    print(f"Client {self.client_id} cancelled order {order_id[:8]}...")
                else:
                    # Order might already be filled/cancelled
                    if order_id in self.open_orders:
                        self.open_orders.remove(order_id)
            else:
                print(f"Client {self.client_id} cancel failed: {response.status_code}")
                self.errors += 1

        except Exception as e:
            print(f"Client {self.client_id} cancel error: {e}")
            self.errors += 1

    async def check_order_status(self):
        """Check status of open orders"""
        try:
            if not self.open_orders:
                return

            # Check a few random orders
            orders_to_check = random.sample(
                self.open_orders, min(3, len(self.open_orders))
            )

            for order_id in orders_to_check:
                try:
                    response = await self.http_client.get(
                        f"{self.api_base_url}/order/{order_id}"
                    )

                    if response.status_code == 200:
                        order = response.json()
                        if order["status"] in ["filled", "cancelled", "failed"]:
                            # Remove from open orders
                            if order_id in self.open_orders:
                                self.open_orders.remove(order_id)
                                print(
                                    f"Client {self.client_id} order {order_id[:8]}... "
                                    f"completed with status: {order['status']}"
                                )

                except Exception:
                    pass  # Ignore individual order check errors

        except Exception as e:
            print(f"Client {self.client_id} order check error: {e}")
            self.errors += 1

    def get_metrics(self) -> dict:
        """Get client metrics"""
        return {
            "client_id": self.client_id,
            "orders_placed": self.orders_placed,
            "orders_cancelled": self.orders_cancelled,
            "open_orders": len(self.open_orders),
            "price_updates_received": self.price_updates_received,
            "errors": self.errors,
            "watchlist": self.watchlist,
            "last_prices": self.last_prices,
        }


class LoadGenerator:
    """Manages multiple trading clients"""

    def __init__(self, api_base_url: str, num_clients: int):
        self.api_base_url = api_base_url
        self.num_clients = num_clients
        self.clients: List[TradingClient] = []
        self.running = False

        # Test user IDs (these should exist in the database)
        self.user_ids = [
            "550e8400-e29b-41d4-a716-446655440000",
            "550e8400-e29b-41d4-a716-446655440001",
            "550e8400-e29b-41d4-a716-446655440002",
        ]

    async def start(self, duration: Optional[int] = None):
        """Start the load test"""
        print(f"Starting load test with {self.num_clients} clients...")

        # Create clients
        for i in range(self.num_clients):
            user_id = self.user_ids[i % len(self.user_ids)]
            client = TradingClient(f"client_{i:03d}", self.api_base_url, user_id)
            self.clients.append(client)

        self.running = True

        # Start all clients
        client_tasks = [client.start() for client in self.clients]

        # Start metrics reporting
        metrics_task = asyncio.create_task(self.report_metrics())

        try:
            if duration:
                # Run for specified duration
                print(f"Running load test for {duration} seconds...")
                await asyncio.sleep(duration)
            else:
                # Run indefinitely
                print("Running load test indefinitely (Ctrl+C to stop)...")
                await asyncio.gather(*client_tasks, metrics_task)

        except KeyboardInterrupt:
            print("\nShutting down load test...")
        finally:
            self.running = False
            await self.print_final_metrics()

    async def report_metrics(self):
        """Periodically report metrics"""
        while self.running:
            await asyncio.sleep(30)  # Report every 30 seconds

            if not self.clients:
                continue

            # Aggregate metrics
            total_orders_placed = sum(c.orders_placed for c in self.clients)
            total_orders_cancelled = sum(c.orders_cancelled for c in self.clients)
            total_open_orders = sum(len(c.open_orders) for c in self.clients)
            total_price_updates = sum(c.price_updates_received for c in self.clients)
            total_errors = sum(c.errors for c in self.clients)

            print(f"\n=== Load Test Metrics (30s) ===")
            print(f"Active clients: {len(self.clients)}")
            print(f"Orders placed: {total_orders_placed}")
            print(f"Orders cancelled: {total_orders_cancelled}")
            print(f"Open orders: {total_open_orders}")
            print(f"Price updates: {total_price_updates}")
            print(f"Errors: {total_errors}")
            print(
                f"Orders/sec: {total_orders_placed / (time.time() - self.start_time):.2f}"
            )
            print(f"================================\n")

    async def print_final_metrics(self):
        """Print final metrics summary"""
        if not self.clients:
            return

        print(f"\n=== Final Load Test Results ===")

        # Aggregate all metrics
        total_orders_placed = sum(c.orders_placed for c in self.clients)
        total_orders_cancelled = sum(c.orders_cancelled for c in self.clients)
        total_price_updates = sum(c.price_updates_received for c in self.clients)
        total_errors = sum(c.errors for c in self.clients)

        print(f"Total clients: {len(self.clients)}")
        print(f"Total orders placed: {total_orders_placed}")
        print(f"Total orders cancelled: {total_orders_cancelled}")
        print(f"Total price updates: {total_price_updates}")
        print(f"Total errors: {total_errors}")

        if hasattr(self, "start_time"):
            duration = time.time() - self.start_time
            print(f"Test duration: {duration:.1f} seconds")
            print(f"Average orders/sec: {total_orders_placed / duration:.2f}")
            print(f"Average price updates/sec: {total_price_updates / duration:.2f}")

        print("===============================\n")


async def main():
    parser = argparse.ArgumentParser(description="Trading System Load Generator")
    parser.add_argument(
        "--url",
        default="http://localhost:8000",
        help="API Gateway URL (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--users", type=int, default=10, help="Number of simulated users (default: 10)"
    )
    parser.add_argument(
        "--duration",
        type=int,
        help="Test duration in seconds (default: run indefinitely)",
    )

    args = parser.parse_args()

    # Test API connectivity first
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{args.url}/health", timeout=10)
            if response.status_code != 200:
                print(f"API health check failed: {response.status_code}")
                return
            print(f"API Gateway at {args.url} is healthy")
    except Exception as e:
        print(f"Failed to connect to API Gateway at {args.url}: {e}")
        return

    # Setup signal handlers for graceful shutdown
    def signal_handler(signum, frame):
        print(f"\nReceived signal {signum}, shutting down gracefully...")
        raise KeyboardInterrupt()

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Start load generator
    generator = LoadGenerator(args.url, args.users)
    generator.start_time = time.time()

    await generator.start(args.duration)


if __name__ == "__main__":
    asyncio.run(main())
