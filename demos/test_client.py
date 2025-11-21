"""
Simple client example for testing the trading system API
"""

import asyncio
import json
import httpx


async def test_trading_api():
    """Test the trading system API with basic operations"""
    base_url = "http://localhost:8000"

    async with httpx.AsyncClient() as client:
        print("🚀 Testing Trading System API")
        print("=" * 50)

        # Test 1: Health check
        print("1. Testing health endpoint...")
        try:
            response = await client.get(f"{base_url}/health", timeout=10)
            if response.status_code == 200:
                print("✅ API is healthy")
                health_data = response.json()
                print(f"   Services: {health_data.get('services', {})}")
            else:
                print(f"❌ Health check failed: {response.status_code}")
                return
        except Exception as e:
            print(f"❌ Failed to connect: {e}")
            return

        print()

        # Test 2: List symbols
        print("2. Testing symbols endpoint...")
        try:
            response = await client.get(f"{base_url}/symbols", timeout=10)
            if response.status_code == 200:
                symbols_data = response.json()
                symbols = symbols_data.get("symbols", [])
                print(f"✅ Found {len(symbols)} symbols:")
                for symbol in symbols[:3]:  # Show first 3
                    price_dollars = symbol["last_price"] / 100
                    print(f"   {symbol['ticker']}: ${price_dollars:.2f}")
            else:
                print(f"❌ Symbols request failed: {response.status_code}")
        except Exception as e:
            print(f"❌ Symbols request error: {e}")

        print()

        # Test 3: Get specific symbol
        print("3. Testing individual symbol...")
        try:
            response = await client.get(f"{base_url}/symbol/AAPL", timeout=10)
            if response.status_code == 200:
                symbol_data = response.json()
                price_dollars = symbol_data["last_price"] / 100
                print(f"✅ AAPL: ${price_dollars:.2f}")
            else:
                print(f"❌ AAPL request failed: {response.status_code}")
        except Exception as e:
            print(f"❌ AAPL request error: {e}")

        print()

        # Test 4: Place an order
        print("4. Testing order placement...")
        test_user_id = "550e8400-e29b-41d4-a716-446655440000"

        order_request = {
            "user_id": test_user_id,
            "side": "buy",
            "type": "limit",
            "ticker": "AAPL",
            "price_in_cents": 18000,  # $180.00
            "quantity": 10,
        }

        try:
            response = await client.post(
                f"{base_url}/order", json=order_request, timeout=30
            )

            if response.status_code == 200:
                order_data = response.json()
                order_id = order_data["order_id"]  # Fixed: was "orderId"
                print(f"✅ Order placed successfully: {order_id[:8]}...")
                print(f"   Status: {order_data['status']}")

                # Test 5: Check order status
                print()
                print("5. Testing order status...")

                await asyncio.sleep(1)  # Wait a moment

                status_response = await client.get(
                    f"{base_url}/order/{order_id}", timeout=10
                )
                if status_response.status_code == 200:
                    status_data = status_response.json()
                    print(f"✅ Order status: {status_data['status']}")
                    print(
                        f"   Filled: {status_data['filled_quantity']}/{status_data['quantity']}"
                    )

                    # Test 6: Cancel order (if still open)
                    if status_data["status"] in [
                        "pending",
                        "submitted",
                        "partially_filled",
                    ]:
                        print()
                        print("6. Testing order cancellation...")

                        cancel_response = await client.delete(
                            f"{base_url}/order/{order_id}", timeout=30
                        )
                        if cancel_response.status_code == 200:
                            cancel_data = cancel_response.json()
                            if cancel_data.get("success"):
                                print("✅ Order cancelled successfully")
                            else:
                                print(f"⚠️  Order cancellation response: {cancel_data}")
                        else:
                            print(
                                f"❌ Order cancellation failed: {cancel_response.status_code}"
                            )

                else:
                    print(
                        f"❌ Order status check failed: {status_response.status_code}"
                    )

            else:
                print(f"❌ Order placement failed: {response.status_code}")
                error_text = response.text
                print(f"   Error: {error_text}")

        except Exception as e:
            print(f"❌ Order placement error: {e}")

        print()

        # Test 7: List user orders
        print("7. Testing order listing...")
        try:
            response = await client.get(
                f"{base_url}/orders",
                params={"user_id": test_user_id, "limit": 5},
                timeout=10,
            )

            if response.status_code == 200:
                orders = response.json()
                print(f"✅ Found {len(orders)} recent orders for user")
                for order in orders:
                    price_str = (
                        f"${order['price_in_cents']/100:.2f}"
                        if order["price_in_cents"]
                        else "market"
                    )
                    print(
                        f"   {order['ticker']} {order['side']} {order['quantity']} @ {price_str} - {order['status']}"
                    )
            else:
                print(f"❌ Order listing failed: {response.status_code}")

        except Exception as e:
            print(f"❌ Order listing error: {e}")

        print()
        print("🎉 API testing complete!")


async def test_price_streaming():
    """Test the price streaming endpoint"""
    base_url = "http://localhost:8000"

    print("\n🔄 Testing Price Streaming")
    print("=" * 50)
    print("Connecting to price stream... (will show 10 updates)")

    try:
        async with httpx.AsyncClient() as client:
            # Use AsyncClient's stream method
            async with client.stream(
                "GET", f"{base_url}/prices/stream?ticker=AAPL,META", timeout=30
            ) as response:

                if response.status_code != 200:
                    print(f"❌ Stream connection failed: {response.status_code}")
                    return

                print("✅ Connected to price stream")

                count = 0
                async for chunk in response.aiter_text():
                    lines = chunk.strip().split("\n")
                    for line in lines:
                        if line.startswith("data: ") and line != "data: ":
                            try:
                                data_str = line[6:]  # Remove 'data: '
                                data = json.loads(data_str)

                                if "ticker" in data:
                                    ticker = data["ticker"]
                                    price = data["priceInCents"] / 100
                                    timestamp = data.get("timestamp", "")
                                    print(f"📊 {ticker}: ${price:.2f}")

                                    count += 1
                                    if count >= 10:
                                        print("✅ Price streaming test complete")
                                        return

                            except json.JSONDecodeError:
                                pass  # Ignore malformed data
                            except Exception as e:
                                print(f"⚠️  Error processing price data: {e}")

    except Exception as e:
        print(f"❌ Price streaming error: {e}")


if __name__ == "__main__":
    asyncio.run(test_trading_api())
    asyncio.run(test_price_streaming())
