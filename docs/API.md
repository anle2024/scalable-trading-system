# API Documentation

## Overview

The Trading System API provides a REST interface for order management and real-time price streaming. All services are accessible through the API Gateway at `http://localhost:8000`.

## Authentication

**Note:** This demo system has simplified authentication. In production, all endpoints would require proper authentication tokens.

**Test Users:**

- `550e8400-e29b-41d4-a716-446655440000` - test-user-1
- `550e8400-e29b-41d4-a716-446655440001` - test-user-2
- `550e8400-e29b-41d4-a716-446655440002` - test-user-3

## Base URL

```
http://localhost:8000
```

## Endpoints

### Health & Monitoring

#### GET /health

Check system health and service status.

**Response:**

```json
{
  "status": "healthy",
  "timestamp": "2025-11-20T10:15:00.000Z",
  "services": {
    "redis": "healthy",
    "symbol_service": "healthy",
    "order_service": "healthy"
  }
}
```

#### GET /metrics

Get system performance metrics.

**Response:**

```json
{
  "timestamp": "2025-11-20T10:15:00.000Z",
  "gateway_status": "running",
  "redis_connected_clients": 5,
  "redis_used_memory": "2.1MB"
}
```

### Symbol Data

#### GET /symbols

List all available symbols with current prices.

**Response:**

```json
{
  "symbols": [
    {
      "ticker": "AAPL",
      "last_price": 18230,
      "currency": "USD",
      "last_updated": "2025-11-20T10:15:00.000Z"
    },
    {
      "ticker": "META",
      "last_price": 32850,
      "currency": "USD",
      "last_updated": "2025-11-20T10:15:00.000Z"
    }
  ]
}
```

#### GET /symbol/{ticker}

Get current price for a specific symbol.

**Parameters:**

- `ticker` (path) - Symbol ticker (e.g., AAPL)

**Response:**

```json
{
  "ticker": "AAPL",
  "last_price": 18230,
  "currency": "USD",
  "last_updated": "2025-11-20T10:15:00.000Z"
}
```

**Errors:**

- `404` - Symbol not found

### Order Management

#### POST /order

Create a new order.

**Request Body:**

```json
{
  "userId": "550e8400-e29b-41d4-a716-446655440000",
  "side": "buy",
  "type": "limit",
  "ticker": "AAPL",
  "priceInCents": 18200,
  "quantity": 10
}
```

**Field Details:**

- `userId` (string) - User UUID
- `side` (string) - "buy" or "sell"
- `type` (string) - "market" or "limit"
- `ticker` (string) - Symbol ticker
- `priceInCents` (integer, optional) - Limit price in cents (required for limit orders)
- `quantity` (integer) - Number of shares (must be > 0)

**Response:**

```json
{
  "orderId": "123e4567-e89b-12d3-a456-426614174000",
  "status": "pending"
}
```

**Possible Statuses:**

- `pending` - Order received, being processed
- `submitted` - Sent to exchange
- `filled` - Completely filled
- `failed` - Order failed

**Errors:**

- `400` - Invalid request (missing price for limit order, etc.)
- `404` - User or symbol not found
- `500` - Order processing failed

#### DELETE /order/{orderId}

Cancel an order.

**Parameters:**

- `orderId` (path) - Order UUID

**Response:**

```json
{
  "success": true
}
```

Or:

```json
{
  "success": false,
  "message": "Cannot cancel order in status: filled"
}
```

**Errors:**

- `404` - Order not found

#### GET /orders

List orders with optional filtering.

**Query Parameters:**

- `userId` (optional) - Filter by user UUID
- `ticker` (optional) - Filter by symbol ticker
- `limit` (optional) - Max results (1-1000, default: 100)

**Response:**

```json
[
  {
    "orderId": "123e4567-e89b-12d3-a456-426614174000",
    "userId": "550e8400-e29b-41d4-a716-446655440000",
    "ticker": "AAPL",
    "side": "buy",
    "type": "limit",
    "priceInCents": 18200,
    "quantity": 10,
    "filledQuantity": 5,
    "status": "partially_filled",
    "externalId": "EXT_A1B2C3D4",
    "createdAt": "2025-11-20T10:15:00.000Z",
    "updatedAt": "2025-11-20T10:16:30.000Z"
  }
]
```

#### GET /order/{orderId}

Get details for a specific order.

**Parameters:**

- `orderId` (path) - Order UUID

**Response:**

```json
{
  "orderId": "123e4567-e89b-12d3-a456-426614174000",
  "userId": "550e8400-e29b-41d4-a716-446655440000",
  "ticker": "AAPL",
  "side": "buy",
  "type": "limit",
  "priceInCents": 18200,
  "quantity": 10,
  "filledQuantity": 10,
  "status": "filled",
  "externalId": "EXT_A1B2C3D4",
  "createdAt": "2025-11-20T10:15:00.000Z",
  "updatedAt": "2025-11-20T10:16:30.000Z"
}
```

**Errors:**

- `404` - Order not found

### Real-time Price Streaming

#### GET /prices/stream

Stream live price updates via Server-Sent Events (SSE).

**Query Parameters:**

- `ticker` (optional) - Comma-separated list of tickers (default: all symbols)

**Example:**

```bash
curl "http://localhost:8000/prices/stream?ticker=AAPL,META"
```

**Response:** Server-Sent Events stream

```
data: {"ticker":"AAPL","priceInCents":18230,"timestamp":"2025-11-20T10:15:00.000Z"}

data: {"ticker":"META","priceInCents":32850,"timestamp":"2025-11-20T10:15:01.500Z"}

data: {"ticker":"AAPL","priceInCents":18235,"timestamp":"2025-11-20T10:15:03.200Z"}
```

**JavaScript Client Example:**

```javascript
const eventSource = new EventSource(
  "http://localhost:8000/prices/stream?ticker=AAPL,META"
);

eventSource.onmessage = function (event) {
  const data = JSON.parse(event.data);
  console.log(`${data.ticker}: $${data.priceInCents / 100}`);
};

eventSource.onerror = function (event) {
  console.error("SSE error:", event);
};
```

## Order Lifecycle

```
1. Client creates order → API Gateway → Order Service
2. Order Service saves to DB (status: pending)
3. Order Service → Exchange Simulator
4. Exchange processes order:
   - Market orders: Fill immediately
   - Limit orders: Add to book or fill if price crosses
5. Exchange → Trade Event → Redis Stream
6. Trade Processor updates order status in DB
7. Price changes → Symbol Service → SSE to clients
```

## Error Handling

All endpoints return structured error responses:

```json
{
  "error": "HTTP 400",
  "message": "Limit orders must specify price",
  "timestamp": "2025-11-20T10:15:00.000Z"
}
```

**Common HTTP Status Codes:**

- `200` - Success
- `400` - Bad Request (validation error)
- `404` - Resource not found
- `500` - Internal server error
- `503` - Service unavailable

## Rate Limiting

**Note:** This demo system doesn't implement rate limiting. In production:

- Order placement: 100 requests/minute per user
- Price streaming: 10 concurrent connections per IP
- API queries: 1000 requests/minute per IP

## Data Formats

**Prices:** Always in cents (integer) to avoid floating-point precision issues

- Example: `18250` = $182.50

**Timestamps:** ISO 8601 format with timezone

- Example: `2025-11-20T10:15:00.000Z`

**UUIDs:** Standard UUID v4 format

- Example: `123e4567-e89b-12d3-a456-426614174000`

## Client SDKs

### Python Example

```python
import httpx
import json

class TradingClient:
    def __init__(self, base_url="http://localhost:8000"):
        self.base_url = base_url
        self.client = httpx.AsyncClient()

    async def get_symbol(self, ticker):
        response = await self.client.get(f"{self.base_url}/symbol/{ticker}")
        return response.json()

    async def place_order(self, user_id, side, ticker, quantity, order_type="market", price_cents=None):
        order = {
            "userId": user_id,
            "side": side,
            "type": order_type,
            "ticker": ticker,
            "quantity": quantity
        }
        if price_cents:
            order["priceInCents"] = price_cents

        response = await self.client.post(f"{self.base_url}/order", json=order)
        return response.json()

    async def cancel_order(self, order_id):
        response = await self.client.delete(f"{self.base_url}/order/{order_id}")
        return response.json()

# Usage
client = TradingClient()
symbol = await client.get_symbol("AAPL")
order = await client.place_order("user-123", "buy", "AAPL", 10, "limit", 18000)
```

### cURL Examples

```bash
# Get symbol price
curl http://localhost:8000/symbol/AAPL

# Place market buy order
curl -X POST http://localhost:8000/order \
  -H "Content-Type: application/json" \
  -d '{
    "userId": "550e8400-e29b-41d4-a716-446655440000",
    "side": "buy",
    "type": "market",
    "ticker": "AAPL",
    "quantity": 10
  }'

# Place limit sell order
curl -X POST http://localhost:8000/order \
  -H "Content-Type: application/json" \
  -d '{
    "userId": "550e8400-e29b-41d4-a716-446655440000",
    "side": "sell",
    "type": "limit",
    "ticker": "AAPL",
    "priceInCents": 18500,
    "quantity": 5
  }'

# Cancel order
curl -X DELETE http://localhost:8000/order/123e4567-e89b-12d3-a456-426614174000

# List user orders
curl "http://localhost:8000/orders?userId=550e8400-e29b-41d4-a716-446655440000&limit=10"

# Stream prices
curl "http://localhost:8000/prices/stream?ticker=AAPL,META"
```
