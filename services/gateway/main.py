"""
API Gateway - Unified entry point for all client requests
Routes requests to appropriate services and provides SSE for price streaming
"""

import asyncio
import json
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import httpx
import redis.asyncio as redis

# Import shared models
import sys

sys.path.append("/app/shared")

from models import (
    CreateOrderRequest,
    CreateOrderResponse,
    OrderResponse,
    SymbolResponse,
    HealthResponse,
    ErrorResponse,
)
from utils import Config, setup_logging, get_redis_connection

# Setup logging
logger = setup_logging("api-gateway")

# Initialize FastAPI app
app = FastAPI(
    title="Trading System API Gateway",
    version="1.0.0",
    description="Unified API for the scalable trading system",
)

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
http_client: Optional[httpx.AsyncClient] = None


class ServiceProxy:
    """Proxy for communicating with backend services"""

    def __init__(self, http_client: httpx.AsyncClient):
        self.http_client = http_client
        self.symbol_service_url = Config.SYMBOL_SERVICE_URL
        self.order_service_url = Config.ORDER_SERVICE_URL

    async def get_symbol(self, ticker: str) -> dict:
        """Get symbol data from Symbol Service"""
        try:
            response = await self.http_client.get(
                f"{self.symbol_service_url}/symbol/{ticker}", timeout=10.0
            )

            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                raise HTTPException(
                    status_code=404, detail=f"Symbol {ticker} not found"
                )
            else:
                raise HTTPException(status_code=502, detail="Symbol service error")

        except httpx.RequestError as e:
            logger.error(f"Error communicating with Symbol Service: {e}")
            raise HTTPException(status_code=503, detail="Symbol service unavailable")

    async def list_symbols(self) -> dict:
        """List all symbols from Symbol Service"""
        try:
            response = await self.http_client.get(
                f"{self.symbol_service_url}/symbols", timeout=10.0
            )

            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(status_code=502, detail="Symbol service error")

        except httpx.RequestError as e:
            logger.error(f"Error communicating with Symbol Service: {e}")
            raise HTTPException(status_code=503, detail="Symbol service unavailable")

    async def create_order(self, order_request: CreateOrderRequest) -> dict:
        """Create order via Order Service"""
        try:
            response = await self.http_client.post(
                f"{self.order_service_url}/order",
                json=order_request.dict(),
                timeout=30.0,
            )

            if response.status_code == 200:
                return response.json()
            else:
                error_detail = response.text
                raise HTTPException(
                    status_code=response.status_code, detail=error_detail
                )

        except httpx.RequestError as e:
            logger.error(f"Error communicating with Order Service: {e}")
            raise HTTPException(status_code=503, detail="Order service unavailable")

    async def cancel_order(self, order_id: str) -> dict:
        """Cancel order via Order Service"""
        try:
            response = await self.http_client.delete(
                f"{self.order_service_url}/order/{order_id}", timeout=30.0
            )

            if response.status_code == 200:
                return response.json()
            else:
                error_detail = response.text
                raise HTTPException(
                    status_code=response.status_code, detail=error_detail
                )

        except httpx.RequestError as e:
            logger.error(f"Error communicating with Order Service: {e}")
            raise HTTPException(status_code=503, detail="Order service unavailable")

    async def list_orders(
        self,
        user_id: Optional[str] = None,
        ticker: Optional[str] = None,
        limit: int = 100,
    ) -> List[dict]:
        """List orders via Order Service"""
        try:
            params = {"limit": limit}
            if user_id:
                params["user_id"] = user_id
            if ticker:
                params["ticker"] = ticker

            response = await self.http_client.get(
                f"{self.order_service_url}/orders", params=params, timeout=10.0
            )

            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(status_code=502, detail="Order service error")

        except httpx.RequestError as e:
            logger.error(f"Error communicating with Order Service: {e}")
            raise HTTPException(status_code=503, detail="Order service unavailable")

    async def get_order(self, order_id: str) -> dict:
        """Get specific order via Order Service"""
        try:
            response = await self.http_client.get(
                f"{self.order_service_url}/order/{order_id}", timeout=10.0
            )

            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                raise HTTPException(status_code=404, detail="Order not found")
            else:
                raise HTTPException(status_code=502, detail="Order service error")

        except httpx.RequestError as e:
            logger.error(f"Error communicating with Order Service: {e}")
            raise HTTPException(status_code=503, detail="Order service unavailable")


# Initialize service proxy
service_proxy: Optional[ServiceProxy] = None


@app.on_event("startup")
async def startup_event():
    """Initialize connections and dependencies"""
    global redis_conn, http_client, service_proxy

    try:
        # Initialize Redis
        redis_conn = await get_redis_connection()

        # Initialize HTTP client
        http_client = httpx.AsyncClient()
        service_proxy = ServiceProxy(http_client)

        logger.info("API Gateway started successfully")

    except Exception as e:
        logger.error(f"Failed to start API Gateway: {e}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    global redis_conn, http_client

    if http_client:
        await http_client.aclose()
    if redis_conn:
        await redis_conn.close()

    logger.info("API Gateway shutdown complete")


# Symbol endpoints
@app.get("/symbol/{ticker}", response_model=SymbolResponse)
async def get_symbol(ticker: str):
    """Get current price for a symbol"""
    if not service_proxy:
        raise HTTPException(status_code=503, detail="Service unavailable")

    return await service_proxy.get_symbol(ticker)


@app.get("/symbols")
async def list_symbols():
    """List all available symbols"""
    if not service_proxy:
        raise HTTPException(status_code=503, detail="Service unavailable")

    return await service_proxy.list_symbols()


# Order endpoints
@app.post("/order", response_model=CreateOrderResponse)
async def create_order(order_request: CreateOrderRequest):
    """Create a new order"""
    if not service_proxy:
        raise HTTPException(status_code=503, detail="Service unavailable")

    logger.info(f"Creating order: {order_request.dict()}")
    return await service_proxy.create_order(order_request)


@app.delete("/order/{order_id}")
async def cancel_order(order_id: str):
    """Cancel an order"""
    if not service_proxy:
        raise HTTPException(status_code=503, detail="Service unavailable")

    logger.info(f"Cancelling order: {order_id}")
    return await service_proxy.cancel_order(order_id)


@app.get("/orders", response_model=List[OrderResponse])
async def list_orders(
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    ticker: Optional[str] = Query(None, description="Filter by ticker symbol"),
    limit: int = Query(
        100, ge=1, le=1000, description="Maximum number of orders to return"
    ),
):
    """List orders with optional filtering"""
    if not service_proxy:
        raise HTTPException(status_code=503, detail="Service unavailable")

    return await service_proxy.list_orders(user_id, ticker, limit)


@app.get("/order/{order_id}", response_model=OrderResponse)
async def get_order(order_id: str):
    """Get a specific order by ID"""
    if not service_proxy:
        raise HTTPException(status_code=503, detail="Service unavailable")

    return await service_proxy.get_order(order_id)


# Price streaming endpoint
@app.get("/prices/stream")
async def stream_prices(
    ticker: str = Query("", description="Comma-separated list of tickers to stream")
):
    """Stream live price updates via Server-Sent Events (SSE)"""

    async def event_generator():
        """Generate SSE events for price updates"""
        # Parse requested tickers
        requested_tickers = [t.strip().upper() for t in ticker.split(",") if t.strip()]

        if not requested_tickers:
            # Default to all available symbols
            try:
                if service_proxy:
                    symbols_data = await service_proxy.list_symbols()
                    requested_tickers = [
                        s["ticker"] for s in symbols_data.get("symbols", [])
                    ]
            except:
                requested_tickers = [
                    "AAPL",
                    "META",
                    "TSLA",
                    "GOOGL",
                    "MSFT",
                ]  # Fallback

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
                try:
                    current_price = await redis_conn.hget(Config.SYMBOL_PRICES_KEY, t)
                    if current_price:
                        price_data = {
                            "ticker": t,
                            "priceInCents": int(current_price),
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                        yield f"data: {json.dumps(price_data)}\n\n"
                except Exception as e:
                    logger.error(f"Error getting current price for {t}: {e}")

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


# Health and monitoring
@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    try:
        services_status = {}

        # Test Redis connection
        if redis_conn:
            try:
                await redis_conn.ping()
                services_status["redis"] = "healthy"
            except:
                services_status["redis"] = "unhealthy"
        else:
            services_status["redis"] = "disconnected"

        # Test Symbol Service
        if service_proxy:
            try:
                await service_proxy.list_symbols()
                services_status["symbol_service"] = "healthy"
            except:
                services_status["symbol_service"] = "unhealthy"
        else:
            services_status["symbol_service"] = "no_proxy"

        # Test Order Service
        if service_proxy:
            try:
                # Just test connection, don't actually list orders
                await http_client.get(f"{Config.ORDER_SERVICE_URL}/health", timeout=5.0)
                services_status["order_service"] = "healthy"
            except:
                services_status["order_service"] = "unhealthy"
        else:
            services_status["order_service"] = "no_proxy"

        return HealthResponse(
            status="healthy",
            timestamp=datetime.now(timezone.utc),
            services=services_status,
        )

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unhealthy")


@app.get("/metrics")
async def get_metrics():
    """Get system metrics"""
    try:
        metrics = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "gateway_status": "running",
        }

        # Add Redis metrics if available
        if redis_conn:
            try:
                info = await redis_conn.info()
                metrics["redis_connected_clients"] = info.get("connected_clients", 0)
                metrics["redis_used_memory"] = info.get("used_memory_human", "0B")
            except:
                metrics["redis_metrics"] = "unavailable"

        return metrics

    except Exception as e:
        logger.error(f"Error getting metrics: {e}")
        raise HTTPException(status_code=500, detail="Metrics unavailable")


# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Custom HTTP exception handler"""
    return ErrorResponse(
        error=f"HTTP {exc.status_code}",
        message=str(exc.detail),
        timestamp=datetime.now(timezone.utc),
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """General exception handler"""
    logger.error(f"Unhandled exception: {exc}")
    return ErrorResponse(
        error="Internal Server Error",
        message="An unexpected error occurred",
        timestamp=datetime.now(timezone.utc),
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
