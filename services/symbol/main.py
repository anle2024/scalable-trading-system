"""
Symbol Service - Manages real-time symbol prices and streaming
"""

import asyncio
import json
from datetime import datetime, timezone
from typing import Optional, Set

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import redis.asyncio as redis

# Import shared models
import sys

sys.path.append("/app/shared")

from models import SymbolResponse, PriceUpdate, HealthResponse
from utils import Config, setup_logging, get_redis_connection

# Setup logging
logger = setup_logging("symbol-service")

# Initialize FastAPI app
app = FastAPI(title="Symbol Service", version="1.0.0")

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
price_subscribers: Set[str] = set()  # Track active price stream connections


@app.on_event("startup")
async def startup_event():
    """Initialize Redis connection"""
    global redis_conn

    try:
        redis_conn = await get_redis_connection()

        # Initialize default symbol prices if not set
        for symbol_info in Config.DEFAULT_SYMBOLS:
            ticker = symbol_info["ticker"]
            price = symbol_info["initial_price"]

            # Check if price exists, if not set it
            existing_price = await redis_conn.hget(Config.SYMBOL_PRICES_KEY, ticker)
            if not existing_price:
                await redis_conn.hset(Config.SYMBOL_PRICES_KEY, ticker, price)
                logger.info(f"Initialized {ticker} price: {price}")

        logger.info("Symbol Service started successfully")

    except Exception as e:
        logger.error(f"Failed to start Symbol Service: {e}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    global redis_conn
    if redis_conn:
        await redis_conn.close()
    logger.info("Symbol Service shutdown complete")


@app.get("/symbol/{ticker}", response_model=SymbolResponse)
async def get_symbol(ticker: str):
    """Get current price for a symbol"""
    try:
        if not redis_conn:
            raise HTTPException(status_code=503, detail="Service unavailable")

        # Get price from Redis cache
        price_str = await redis_conn.hget(Config.SYMBOL_PRICES_KEY, ticker.upper())

        if not price_str:
            raise HTTPException(status_code=404, detail=f"Symbol {ticker} not found")

        price = int(price_str)

        return SymbolResponse(
            ticker=ticker.upper(),
            last_price=price,
            currency="USD",
            last_updated=datetime.now(timezone.utc),
        )

    except ValueError:
        raise HTTPException(status_code=500, detail="Invalid price data")
    except Exception as e:
        logger.error(f"Error getting symbol {ticker}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/symbols")
async def list_symbols():
    """List all available symbols with current prices"""
    try:
        if not redis_conn:
            raise HTTPException(status_code=503, detail="Service unavailable")

        # Get all symbol prices
        prices_data = await redis_conn.hgetall(Config.SYMBOL_PRICES_KEY)

        symbols = []
        for ticker, price_str in prices_data.items():
            symbols.append(
                {
                    "ticker": ticker,
                    "last_price": int(price_str),
                    "currency": "USD",
                    "last_updated": datetime.now(timezone.utc),
                }
            )

        return {"symbols": symbols}

    except Exception as e:
        logger.error(f"Error listing symbols: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/prices/stream")
async def stream_prices(ticker: str = ""):
    """Stream live price updates via Server-Sent Events (SSE)"""

    async def event_generator():
        """Generate SSE events for price updates"""
        # Parse requested tickers
        requested_tickers = [t.strip().upper() for t in ticker.split(",") if t.strip()]

        if not requested_tickers:
            # Default to all available symbols
            if redis_conn:
                prices_data = await redis_conn.hgetall(Config.SYMBOL_PRICES_KEY)
                requested_tickers = list(prices_data.keys())

        logger.info(f"Starting price stream for: {requested_tickers}")

        # Subscribe to Redis pub/sub channels for the requested tickers
        if not redis_conn:
            yield 'data: {"error": "Service unavailable"}\n\n'
            return

        pubsub = redis_conn.pubsub()

        try:
            # Subscribe to price channels
            for t in requested_tickers:
                channel = f"price:{t}"
                await pubsub.subscribe(channel)

            # Send current prices first
            for t in requested_tickers:
                current_price = await redis_conn.hget(Config.SYMBOL_PRICES_KEY, t)
                if current_price:
                    price_data = {
                        "ticker": t,
                        "priceInCents": int(current_price),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                    yield f"data: {json.dumps(price_data)}\n\n"

            # Listen for price updates
            while True:
                try:
                    # Wait for message with timeout
                    message = await asyncio.wait_for(pubsub.get_message(), timeout=30.0)

                    if message and message["type"] == "message":
                        channel = message["channel"]
                        price_value = message["data"]

                        # Extract ticker from channel name (price:AAPL -> AAPL)
                        ticker_name = channel.split(":")[-1]

                        price_data = {
                            "ticker": ticker_name,
                            "priceInCents": int(price_value),
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }

                        yield f"data: {json.dumps(price_data)}\n\n"

                except asyncio.TimeoutError:
                    # Send keepalive
                    yield ": keepalive\n\n"

                except Exception as e:
                    logger.error(f"Error in price stream: {e}")
                    yield f'data: {{"error": "Stream error: {str(e)}"}}\n\n'
                    break

        except Exception as e:
            logger.error(f"Error setting up price stream: {e}")
            yield f'data: {{"error": "Setup error: {str(e)}"}}\n\n'

        finally:
            try:
                await pubsub.unsubscribe()
                await pubsub.close()
            except:
                pass
            logger.info(f"Price stream ended for: {requested_tickers}")

    return StreamingResponse(
        event_generator(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Cache-Control",
            "Content-Type": "text/event-stream",
        },
    )


@app.post("/symbol/{ticker}/price")
async def update_symbol_price(ticker: str, price_data: PriceUpdate):
    """Update symbol price (internal API for exchange simulator)"""
    try:
        if not redis_conn:
            raise HTTPException(status_code=503, detail="Service unavailable")

        ticker = ticker.upper()

        # Update price in cache
        await redis_conn.hset(
            Config.SYMBOL_PRICES_KEY, ticker, price_data.price_in_cents
        )

        # Publish price update
        channel = f"price:{ticker}"
        await redis_conn.publish(channel, price_data.price_in_cents)

        logger.info(f"Updated price: {ticker} = {price_data.price_in_cents}")

        return {"success": True, "ticker": ticker, "price": price_data.price_in_cents}

    except Exception as e:
        logger.error(f"Error updating symbol price: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    try:
        if redis_conn:
            await redis_conn.ping()
            redis_status = "healthy"

            # Get number of symbols
            symbols_count = await redis_conn.hlen(Config.SYMBOL_PRICES_KEY)
        else:
            redis_status = "disconnected"
            symbols_count = 0

        return HealthResponse(
            status="healthy",
            timestamp=datetime.now(timezone.utc),
            services={
                "redis": redis_status,
                "symbols_count": symbols_count,
                "active_streams": len(price_subscribers),
            },
        )

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unhealthy")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8002)
