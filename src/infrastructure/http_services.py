"""HTTP service implementations for external APIs."""

from typing import Optional, List, AsyncIterator
import json
from decimal import Decimal
from datetime import datetime, timezone

import httpx

from src.domain.entities import Order, Price, Money, Symbol
from src.interfaces.services import OrderMatchingEngine, PriceStreamService


class HTTPOrderMatchingEngine(OrderMatchingEngine):
    """HTTP client implementation for external order matching engine."""

    def __init__(self, base_url: str, timeout: float = 30.0):
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    async def submit_order(self, order: Order) -> str:
        """Submit order to external matching engine."""
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            order_data = {
                "order_id": str(order.order_id),
                "ticker": order.symbol.ticker,
                "side": order.side.value,
                "type": order.order_type.value,
                "quantity": order.quantity,
                "price_in_cents": order.price.cents if order.price else None,
            }

            response = await client.post(
                f"{self._base_url}/order",
                json=order_data,
                headers={"Content-Type": "application/json"},
            )

            if response.status_code == 200:
                result = response.json()
                return result["external_order_id"]
            else:
                raise Exception(
                    f"Failed to submit order: {response.status_code} - {response.text}"
                )

    async def cancel_order(self, external_order_id: str) -> bool:
        """Cancel order in external matching engine."""
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.delete(
                f"{self._base_url}/order/{external_order_id}"
            )
            return response.status_code == 200

    async def get_order_status(self, external_order_id: str) -> Optional[dict]:
        """Get order status from external matching engine."""
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.get(f"{self._base_url}/order/{external_order_id}")

            if response.status_code == 200:
                return response.json()
            return None


class HTTPPriceStreamService(PriceStreamService):
    """HTTP/SSE implementation for real-time price streaming."""

    def __init__(self, base_url: str, timeout: float = 30.0):
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    async def subscribe_to_prices(self, symbols: List[str]) -> AsyncIterator[Price]:
        """Subscribe to real-time price updates via SSE."""
        # This would be implemented with SSE client in production
        # For now, simulate with periodic polling

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            while True:
                try:
                    for symbol in symbols:
                        price = await self.get_current_price(symbol)
                        if price:
                            yield price

                    # Wait before next poll
                    import asyncio

                    await asyncio.sleep(2)
                except Exception:
                    # Log error and continue
                    import asyncio

                    await asyncio.sleep(5)

    async def get_current_price(self, symbol: str) -> Optional[Price]:
        """Get current price for symbol."""
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                response = await client.get(f"{self._base_url}/symbol/{symbol}")

                if response.status_code == 200:
                    data = response.json()

                    symbol_obj = Symbol(
                        ticker=data["ticker"],
                        name=data["name"],
                        currency=data["currency"],
                    )

                    return Price(
                        symbol=symbol_obj,
                        price=Money.from_cents(data["last_price"], data["currency"]),
                        timestamp=datetime.now(timezone.utc),
                    )

                return None
            except Exception:
                return None
