"""FastAPI application with dependency injection and routing."""

from typing import List
from uuid import UUID
import os

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import uvicorn

from src.api.controllers import (
    OrderController,
    MarketDataController,
    PortfolioController,
    HealthController,
    CreateOrderRequest,
    OrderResponse,
    SymbolResponse,
    PortfolioResponse,
    HealthResponse,
)
from src.api.dependencies import (
    get_order_service,
    get_market_data_service,
    get_portfolio_service,
    get_order_controller,
    get_market_data_controller,
    get_portfolio_controller,
    get_health_controller,
)


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""

    app = FastAPI(
        title="Scalable Trading System API",
        description="Production-grade trading platform with clean architecture",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Order endpoints
    @app.post(
        "/order",
        response_model=OrderResponse,
        summary="Place a new order",
        description="Submit a buy or sell order to the trading system",
    )
    async def create_order(
        request: CreateOrderRequest,
        controller: OrderController = Depends(get_order_controller),
    ) -> OrderResponse:
        return await controller.create_order(request)

    @app.get(
        "/order/{order_id}",
        response_model=OrderResponse,
        summary="Get order status",
        description="Retrieve the current status of an order",
    )
    async def get_order(
        order_id: UUID, controller: OrderController = Depends(get_order_controller)
    ) -> OrderResponse:
        return await controller.get_order(order_id)

    @app.delete(
        "/order/{order_id}",
        response_model=OrderResponse,
        summary="Cancel an order",
        description="Cancel a pending or partially filled order",
    )
    async def cancel_order(
        order_id: UUID, controller: OrderController = Depends(get_order_controller)
    ) -> OrderResponse:
        return await controller.cancel_order(order_id)

    # Market data endpoints
    @app.get(
        "/symbols",
        response_model=dict,
        summary="Get all trading symbols",
        description="Retrieve all available trading symbols with current prices",
    )
    async def get_symbols(
        controller: MarketDataController = Depends(get_market_data_controller),
    ) -> dict:
        symbols = await controller.get_symbols()
        return {"symbols": symbols}

    @app.get(
        "/symbol/{ticker}",
        response_model=SymbolResponse,
        summary="Get symbol details",
        description="Retrieve details and current price for a specific symbol",
    )
    async def get_symbol(
        ticker: str,
        controller: MarketDataController = Depends(get_market_data_controller),
    ) -> SymbolResponse:
        return await controller.get_symbol(ticker.upper())

    # Portfolio endpoints
    @app.get(
        "/portfolio/{user_id}",
        response_model=PortfolioResponse,
        summary="Get user portfolio",
        description="Retrieve user's portfolio including positions and cash balance",
    )
    async def get_portfolio(
        user_id: UUID,
        controller: PortfolioController = Depends(get_portfolio_controller),
    ) -> PortfolioResponse:
        return await controller.get_portfolio(user_id)

    # Health check endpoint
    @app.get(
        "/health",
        response_model=HealthResponse,
        summary="Health check",
        description="Check the health status of all system components",
    )
    async def health_check(
        controller: HealthController = Depends(get_health_controller),
    ) -> HealthResponse:
        return await controller.health_check()

    # Price streaming endpoint
    @app.get(
        "/prices/stream",
        summary="Real-time price stream",
        description="Server-sent events stream of real-time price updates",
    )
    async def price_stream(
        symbols: str = "AAPL,META,TSLA,GOOGL,MSFT",
        market_service=Depends(get_market_data_service),
    ):
        """Stream real-time price updates via Server-Sent Events."""

        async def generate_price_stream():
            symbol_list = [s.strip().upper() for s in symbols.split(",")]

            async for price in market_service.subscribe_to_price_stream(symbol_list):
                yield f'data: {{"ticker": "{price.symbol.ticker}", "price": {price.price.cents}, "timestamp": "{price.timestamp.isoformat()}"}}\n\n'

        return StreamingResponse(
            generate_price_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*",
            },
        )

    return app


if __name__ == "__main__":
    app = create_app()

    # Get configuration from environment
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))

    uvicorn.run(app, host=host, port=port, log_level="info", access_log=True)
