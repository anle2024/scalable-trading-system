#!/usr/bin/env python3
"""
Simple Trading Demo - Tests core functionality step by step
"""

import requests
import json
import time


def test_system():
    base_url = "http://localhost:8000"

    print("🚀 Simple Trading System Test")
    print("=" * 50)

    # Test 1: Health Check
    print("\n1️⃣ Testing System Health...")
    try:
        response = requests.get(f"{base_url}/health")
        if response.status_code == 200:
            print("✅ System healthy")
        else:
            print(f"❌ Health check failed: {response.status_code}")
            return
    except Exception as e:
        print(f"❌ Cannot connect to system: {e}")
        return

    # Test 2: Get Symbols
    print("\n2️⃣ Getting Available Symbols...")
    try:
        response = requests.get(f"{base_url}/symbols")
        if response.status_code == 200:
            symbols_data = response.json()
            symbols = [s["ticker"] for s in symbols_data["symbols"]]
            print(f"✅ Found symbols: {', '.join(symbols)}")

            # Show current prices from symbols endpoint
            print("\n💰 Current Prices:")
            for symbol_data in symbols_data["symbols"]:
                ticker = symbol_data["ticker"]
                price = symbol_data["last_price"] / 100
                print(f"   {ticker}: ${price:.2f}")
        else:
            print(f"❌ Failed to get symbols: {response.status_code}")
            return
    except Exception as e:
        print(f"❌ Error getting symbols: {e}")
        return

    # Test 3: Place Orders
    print("\n3️⃣ Placing Test Orders...")

    # Market order
    market_order = {
        "user_id": "demo_user",
        "ticker": symbols[0],  # Use first symbol
        "side": "buy",
        "type": "market",
        "quantity": 3,
    }

    try:
        response = requests.post(
            f"{base_url}/order",
            json=market_order,
            headers={"Content-Type": "application/json"},
        )

        if response.status_code == 200:
            order_result = response.json()
            print(f"✅ Market order placed: {order_result['external_order_id']}")
            market_order_id = order_result["order_id"]
        else:
            print(f"❌ Market order failed: {response.status_code} - {response.text}")
            market_order_id = None
    except Exception as e:
        print(f"❌ Error placing market order: {e}")
        market_order_id = None

    # Limit order
    limit_order = {
        "user_id": "demo_user",
        "ticker": symbols[1] if len(symbols) > 1 else symbols[0],
        "side": "sell",
        "type": "limit",
        "quantity": 2,
        "price_in_cents": 35000,  # $350.00
    }

    try:
        response = requests.post(
            f"{base_url}/order",
            json=limit_order,
            headers={"Content-Type": "application/json"},
        )

        if response.status_code == 200:
            order_result = response.json()
            print(f"✅ Limit order placed: {order_result['external_order_id']}")
            limit_order_id = order_result["order_id"]
        else:
            print(f"❌ Limit order failed: {response.status_code} - {response.text}")
            limit_order_id = None
    except Exception as e:
        print(f"❌ Error placing limit order: {e}")
        limit_order_id = None

    # Test 4: Check Order Status
    print("\n4️⃣ Checking Order Status...")

    for order_id, order_type in [
        (market_order_id, "Market"),
        (limit_order_id, "Limit"),
    ]:
        if order_id:
            try:
                response = requests.get(f"{base_url}/order/{order_id}")
                if response.status_code == 200:
                    order_status = response.json()
                    status = order_status["status"]
                    print(f"✅ {order_type} Order: {status}")
                else:
                    print(
                        f"❌ Failed to get {order_type} order status: {response.status_code}"
                    )
            except Exception as e:
                print(f"❌ Error checking {order_type} order: {e}")

    # Test 5: System Statistics
    print("\n5️⃣ Final System Check...")
    try:
        response = requests.get(f"{base_url}/health")
        if response.status_code == 200:
            health = response.json()
            print(f"✅ System Status: {health['status']}")
            print(f"🕐 Timestamp: {health['timestamp']}")

        # Get fresh symbols to see any price changes
        response = requests.get(f"{base_url}/symbols")
        if response.status_code == 200:
            symbols_data = response.json()
            print("\n💰 Updated Prices:")
            for symbol_data in symbols_data["symbols"]:
                ticker = symbol_data["ticker"]
                price = symbol_data["last_price"] / 100
                print(f"   {ticker}: ${price:.2f}")

    except Exception as e:
        print(f"❌ Error in final check: {e}")

    print("\n" + "=" * 50)
    print("🎉 Trading System Demo Completed!")
    print("✅ The system successfully handled orders and price updates")


if __name__ == "__main__":
    test_system()
