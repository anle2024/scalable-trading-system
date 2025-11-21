"""
Exchange Simulator - Simulates a real stock exchange
Handles order placement, cancellation, and generates realistic fills
"""

import asyncio
import json
import random
from datetime import datetime, timezone
from typing import Dict, List, Optional
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import redis.asyncio as redis
from pydantic import BaseModel

# Import shared models - adjust path as needed for Docker
import sys
import os

sys.path.append("/app/shared")

from models import (
    ExchangeOrderRequest,
    ExchangeOrderResponse,
    ExchangeCancelRequest,
    ExchangeCancelResponse,
    OrderSide,
    OrderType,
    TradeEvent,
    PriceEvent,
    HealthResponse,
)
from utils import Config, EventPublisher, setup_logging, generate_external_id

# Setup logging
logger = setup_logging("exchange-simulator")

# Initialize FastAPI app
app = FastAPI(title="Exchange Simulator", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
redis_conn: Optional[redis.Redis] = None
event_publisher: Optional[EventPublisher] = None


class OrderBookEntry(BaseModel):
    """Order book entry for limit orders"""

    external_order_id: str
    order_id: str
    side: OrderSide
    price_in_cents: int
    quantity: int
    timestamp: datetime


class ExchangeState:
    """Maintains exchange state - prices and order books"""

    def __init__(self):
        # Current prices for each symbol (in cents)
        self.prices: Dict[str, int] = {}

        # Order books: ticker -> side -> price -> list of orders
        self.order_books: Dict[str, Dict[str, Dict[int, List[OrderBookEntry]]]] = {}

        # Active orders by external_id for cancellation
        self.active_orders: Dict[str, OrderBookEntry] = {}

        # Initialize with default symbols
        for symbol_info in Config.DEFAULT_SYMBOLS:
            ticker = symbol_info["ticker"]
            price = symbol_info["initial_price"]
            self.prices[ticker] = price
            self.order_books[ticker] = {"buy": {}, "sell": {}}

    def get_current_price(self, ticker: str) -> int:
        """Get current market price for symbol"""
        return self.prices.get(ticker, 10000)  # Default $100.00

    def update_price(self, ticker: str, new_price: int):
        """Update current price and trigger price event"""
        old_price = self.prices.get(ticker, new_price)
        self.prices[ticker] = new_price

        if old_price != new_price:
            logger.info(f"Price updated: {ticker} {old_price} -> {new_price}")

    def add_limit_order(self, order: OrderBookEntry):
        """Add limit order to order book"""
        ticker = order.order_id.split("_")[0] if "_" in order.order_id else "UNKNOWN"

        # Extract ticker from order_id or use a default approach
        # For now, we'll need to pass ticker separately or modify the order structure
        # Let's assume ticker is passed in the order data

        price_level = order.price_in_cents
        side = order.side.value

        if price_level not in self.order_books[ticker][side]:
            self.order_books[ticker][side][price_level] = []

        self.order_books[ticker][side][price_level].append(order)
        self.active_orders[order.external_order_id] = order

    def remove_order(self, external_order_id: str) -> Optional[OrderBookEntry]:
        """Remove order from order book"""
        if external_order_id not in self.active_orders:
            return None

        order = self.active_orders.pop(external_order_id)

        # Find and remove from order book
        for ticker in self.order_books:
            for side in ["buy", "sell"]:
                for price_level, orders in self.order_books[ticker][side].items():
                    for i, book_order in enumerate(orders):
                        if book_order.external_order_id == external_order_id:
                            del orders[i]
                            if not orders:
                                del self.order_books[ticker][side][price_level]
                            return order

        return order

    def get_best_prices(self, ticker: str) -> tuple:
        """Get best bid/ask prices"""
        buy_orders = self.order_books.get(ticker, {}).get("buy", {})
        sell_orders = self.order_books.get(ticker, {}).get("sell", {})

        best_bid = max(buy_orders.keys()) if buy_orders else None
        best_ask = min(sell_orders.keys()) if sell_orders else None

        return best_bid, best_ask


# Global exchange state
exchange = ExchangeState()


async def simulate_price_movement():
    """Background task to simulate random price movements"""
    while True:
        try:
            await asyncio.sleep(1 + random.random() * 4)  # 1-5 seconds

            # Pick a random symbol
            ticker = random.choice(list(exchange.prices.keys()))
            current_price = exchange.prices[ticker]

            # Random walk with slight mean reversion
            change_pct = random.normalvariate(0, 0.002)  # 0.2% std deviation
            new_price = max(int(current_price * (1 + change_pct)), 1)

            if new_price != current_price:
                exchange.update_price(ticker, new_price)

                # Publish price event
                if event_publisher:
                    price_event = PriceEvent(
                        ticker=ticker,
                        price_in_cents=new_price,
                        volume=random.randint(100, 10000),
                    )
                    await event_publisher.publish_price_event(price_event.dict())
                    await event_publisher.set_symbol_price(ticker, new_price)

                # Check if any limit orders should be filled
                await check_limit_orders(ticker, new_price)

        except Exception as e:
            logger.error(f"Error in price simulation: {e}")


async def check_limit_orders(ticker: str, new_price: int):
    """Check if any limit orders should be filled due to price movement"""
    try:
        # Check buy orders (fill if market price <= limit price)
        buy_orders = exchange.order_books.get(ticker, {}).get("buy", {})
        filled_orders = []

        for price_level, orders in list(buy_orders.items()):
            if new_price <= price_level:  # Price hit the limit
                for order in orders[
                    :
                ]:  # Copy list to avoid modification during iteration
                    # Fill the order
                    await fill_order(order, new_price, order.quantity, ticker)
                    filled_orders.append(order)

        # Remove filled orders
        for order in filled_orders:
            exchange.remove_order(order.external_order_id)

        # Check sell orders (fill if market price >= limit price)
        sell_orders = exchange.order_books.get(ticker, {}).get("sell", {})
        filled_orders = []

        for price_level, orders in list(sell_orders.items()):
            if new_price >= price_level:  # Price hit the limit
                for order in orders[:]:
                    await fill_order(order, new_price, order.quantity, ticker)
                    filled_orders.append(order)

        # Remove filled orders
        for order in filled_orders:
            exchange.remove_order(order.external_order_id)

    except Exception as e:
        logger.error(f"Error checking limit orders: {e}")


async def fill_order(
    order: OrderBookEntry, fill_price: int, fill_quantity: int, ticker: str
):
    """Fill an order and publish trade event"""
    try:
        if event_publisher:
            trade_event = TradeEvent(
                order_id=order.order_id,
                external_order_id=order.external_order_id,
                ticker=ticker,
                side=order.side,
                price_in_cents=fill_price,
                quantity=fill_quantity,
                filled_quantity=fill_quantity,  # Assume full fill for now
                remaining_quantity=0,
            )

            await event_publisher.publish_trade_event(trade_event.dict())
            logger.info(
                f"Order filled: {order.external_order_id} at {fill_price} for {fill_quantity}"
            )

    except Exception as e:
        logger.error(f"Error filling order: {e}")


@app.on_event("startup")
async def startup_event():
    """Initialize Redis connection and start background tasks"""
    global redis_conn, event_publisher

    try:
        redis_conn = redis.from_url(
            Config.REDIS_URL, encoding="utf-8", decode_responses=True
        )
        event_publisher = EventPublisher(redis_conn)

        # Initialize symbol prices in Redis
        for symbol_info in Config.DEFAULT_SYMBOLS:
            ticker = symbol_info["ticker"]
            price = symbol_info["initial_price"]
            await event_publisher.set_symbol_price(ticker, price)

        # Start background tasks
        asyncio.create_task(simulate_price_movement())

        logger.info("Exchange Simulator started successfully")

    except Exception as e:
        logger.error(f"Failed to start Exchange Simulator: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    global redis_conn
    if redis_conn:
        await redis_conn.close()
    logger.info("Exchange Simulator shutdown complete")


@app.post("/order", response_model=ExchangeOrderResponse)
async def place_order(order_request: ExchangeOrderRequest):
    """Place an order on the exchange"""
    try:
        external_order_id = generate_external_id()
        current_price = exchange.get_current_price(order_request.ticker)

        logger.info(f"Received order: {order_request.dict()}")

        if order_request.type == OrderType.MARKET:
            # Market orders fill immediately
            fill_price = current_price

            # Add some random slippage
            slippage_bps = random.randint(-5, 15)  # -0.05% to +0.15%
            fill_price = max(int(fill_price * (1 + slippage_bps / 10000)), 1)

            # Create trade event
            if event_publisher:
                trade_event = TradeEvent(
                    order_id=order_request.order_id,
                    external_order_id=external_order_id,
                    ticker=order_request.ticker,
                    side=order_request.side,
                    price_in_cents=fill_price,
                    quantity=order_request.quantity,
                    filled_quantity=order_request.quantity,
                    remaining_quantity=0,
                )

                await event_publisher.publish_trade_event(trade_event.dict())

            return ExchangeOrderResponse(
                external_order_id=external_order_id,
                status="filled",
                filled_quantity=order_request.quantity,
                fill_price_in_cents=fill_price,
            )

        else:  # Limit order
            limit_price = order_request.price_in_cents

            # Check if limit order can be filled immediately
            if (
                order_request.side == OrderSide.BUY and current_price <= limit_price
            ) or (
                order_request.side == OrderSide.SELL and current_price >= limit_price
            ):

                # Fill immediately
                if event_publisher:
                    trade_event = TradeEvent(
                        order_id=order_request.order_id,
                        external_order_id=external_order_id,
                        ticker=order_request.ticker,
                        side=order_request.side,
                        price_in_cents=limit_price,  # Fill at limit price
                        quantity=order_request.quantity,
                        filled_quantity=order_request.quantity,
                        remaining_quantity=0,
                    )

                    await event_publisher.publish_trade_event(trade_event.dict())

                return ExchangeOrderResponse(
                    external_order_id=external_order_id,
                    status="filled",
                    filled_quantity=order_request.quantity,
                    fill_price_in_cents=limit_price,
                )

            else:
                # Add to order book
                order_entry = OrderBookEntry(
                    external_order_id=external_order_id,
                    order_id=order_request.order_id,
                    side=order_request.side,
                    price_in_cents=limit_price,
                    quantity=order_request.quantity,
                    timestamp=datetime.now(timezone.utc),
                )

                # Add to order book
                ticker = order_request.ticker
                side = order_request.side.value
                price_level = limit_price

                if ticker not in exchange.order_books:
                    exchange.order_books[ticker] = {"buy": {}, "sell": {}}
                if price_level not in exchange.order_books[ticker][side]:
                    exchange.order_books[ticker][side][price_level] = []

                exchange.order_books[ticker][side][price_level].append(order_entry)
                exchange.active_orders[external_order_id] = order_entry

                logger.info(f"Limit order added to book: {external_order_id}")

                return ExchangeOrderResponse(
                    external_order_id=external_order_id,
                    status="accepted",
                    filled_quantity=0,
                )

    except Exception as e:
        logger.error(f"Error placing order: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/cancel", response_model=ExchangeCancelResponse)
async def cancel_order(cancel_request: ExchangeCancelRequest):
    """Cancel an order"""
    try:
        external_order_id = cancel_request.external_order_id

        # Remove from order book
        removed_order = exchange.remove_order(external_order_id)

        if removed_order:
            logger.info(f"Order cancelled: {external_order_id}")
            return ExchangeCancelResponse(
                external_order_id=external_order_id, status="cancelled"
            )
        else:
            return ExchangeCancelResponse(
                external_order_id=external_order_id, status="not_found"
            )

    except Exception as e:
        logger.error(f"Error cancelling order: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/prices/{ticker}")
async def get_price(ticker: str):
    """Get current price for a symbol"""
    price = exchange.get_current_price(ticker)
    return {"ticker": ticker, "price_in_cents": price}


@app.get("/orderbook/{ticker}")
async def get_order_book(ticker: str):
    """Get current order book for a symbol"""
    order_book = exchange.order_books.get(ticker, {"buy": {}, "sell": {}})

    # Format for display
    formatted_book = {"ticker": ticker, "bids": {}, "asks": {}}

    # Format buy orders (bids)
    for price, orders in order_book["buy"].items():
        total_quantity = sum(order.quantity for order in orders)
        formatted_book["bids"][str(price)] = total_quantity

    # Format sell orders (asks)
    for price, orders in order_book["sell"].items():
        total_quantity = sum(order.quantity for order in orders)
        formatted_book["asks"][str(price)] = total_quantity

    return formatted_book


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    try:
        # Test Redis connection
        if redis_conn:
            await redis_conn.ping()
            redis_status = "healthy"
        else:
            redis_status = "disconnected"

        return HealthResponse(
            status="healthy",
            timestamp=datetime.now(timezone.utc),
            services={
                "redis": redis_status,
                "active_orders": len(exchange.active_orders),
                "symbols": len(exchange.prices),
            },
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unhealthy")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8001)
