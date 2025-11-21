# Scalable Trading System

A high-performance, event-driven trading system built with Python, FastAPI, PostgreSQL, and Redis. This system simulates a modern brokerage backend with live price feeds, order management, and a simulated exchange.

## Architecture Overview

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Client Apps   │    │  Load Generator │    │   Monitoring    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 │
┌────────────────────────────────▼────────────────────────────────┐
│                        API Gateway                               │
│                     (FastAPI - Port 8000)                       │
└─────────────────┬─────────────────────────┬─────────────────────┘
                  │                         │
         ┌────────▼────────┐      ┌─────────▼─────────┐
         │ Symbol Service  │      │  Order Service    │
         │ (Port 8002)     │      │  (Port 8003)      │
         └─────────────────┘      └───────────────────┘
                  │                         │
                  │              ┌─────────▼─────────┐
                  │              │ Order Dispatcher  │
                  │              └─────────┬─────────┘
                  │                        │
         ┌────────▼────────┐      ┌────────▼────────┐
         │ Price Publisher │      │ Exchange Sim    │
         │                 │      │ (Port 8001)     │
         └─────────────────┘      └─────────────────┘
                  │                        │
                  └────────────────────────┼─────────┐
                                          │         │
                              ┌───────────▼─────────▼─┐
                              │   Trade Processor     │
                              │   (Background Job)    │
                              └───────────────────────┘
                                          │
              ┌───────────────────────────┼───────────────────────────┐
              │                           │                           │
    ┌─────────▼─────────┐       ┌─────────▼─────────┐       ┌─────────▼─────────┐
    │   PostgreSQL      │       │      Redis        │       │   Redis Streams   │
    │   (Orders DB)     │       │   (Prices Cache)  │       │   (Event Bus)     │
    └───────────────────┘       └───────────────────┘       └───────────────────┘
```

## Core Services

### 1. **Exchange Simulator** (Port 8001)

- Simulates a real exchange with basic order book
- Handles market and limit orders
- Publishes trade events and price updates
- Simple matching engine with random price movements

### 2. **Symbol Service** (Port 8002)

- Manages real-time symbol prices
- Provides price streaming via Server-Sent Events (SSE)
- Caches latest prices in Redis
- Subscribes to exchange price updates

### 3. **Order Service** (Port 8003)

- Handles order lifecycle (create, cancel, query)
- Maintains order state in PostgreSQL
- Dispatches orders to exchange
- Provides order management API

### 4. **Trade Processor** (Background Service)

- Processes trade events from exchange
- Updates order states (filled, partially filled, cancelled)
- Forwards price updates to Symbol Service
- Event-driven architecture using Redis Streams

### 5. **API Gateway** (Port 8000)

- Single entry point for all client requests
- Routes requests to appropriate services
- Handles authentication (simplified for demo)
- Provides unified API interface

## Features

- **Real-time Price Feeds**: Live price streaming via SSE
- **Order Management**: Market and limit orders with proper lifecycle
- **Event-driven Architecture**: Async processing with Redis Streams
- **Load Testing**: Built-in client simulator for performance testing
- **Monitoring**: Health checks and metrics endpoints
- **Scalable Design**: Microservices architecture with Docker Compose

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.9+ (for local development)

### Running the System

1. **Clone and start services:**

```bash
git clone <repo-url>
cd scalable-trading-system
docker-compose up -d
```

2. **Initialize test data:**

```bash
# The system will automatically create sample symbols (AAPL, META, TSLA, GOOGL, MSFT)
curl http://localhost:8000/health
```

3. **Test the API:**

```bash
# Get current price
curl http://localhost:8000/symbol/AAPL

# Create an order
curl -X POST http://localhost:8000/order \
  -H "Content-Type: application/json" \
  -d '{
    "userId": "test-user-1",
    "side": "buy",
    "type": "limit",
    "ticker": "AAPL",
    "priceInCents": 18200,
    "quantity": 10
  }'

# Stream live prices
curl http://localhost:8000/prices/stream?ticker=AAPL,META
```

### Running Load Tests

```bash
# Start the load generator
python scripts/load_generator.py --users 50 --duration 60

# Monitor performance
docker-compose logs -f api-gateway
```

## API Documentation

### Endpoints

#### Symbol API

- `GET /symbol/:ticker` - Get current price for symbol
- `GET /prices/stream?ticker=AAPL,META` - Stream live prices (SSE)

#### Order API

- `POST /order` - Create new order
- `DELETE /order/:id` - Cancel order
- `GET /orders?userId=:id` - List user orders

#### Health & Monitoring

- `GET /health` - Service health check
- `GET /metrics` - Performance metrics

### Example Responses

**Symbol Price:**

```json
{
  "ticker": "AAPL",
  "lastPrice": 18230,
  "currency": "USD",
  "lastUpdated": "2025-11-20T10:15:00Z"
}
```

**Order Creation:**

```json
{
  "orderId": "123e4567-e89b-12d3-a456-426614174000",
  "status": "pending"
}
```

## Database Schema

### Tables

- `users` - User accounts
- `symbols` - Tradable symbols (AAPL, META, etc.)
- `orders` - Order records with full lifecycle
- `trades` - Trade execution history

### Key Fields

- Orders support market/limit types
- Prices stored in cents (avoid floating point)
- Full audit trail with timestamps
- External order IDs for exchange integration

## Development

### Local Development Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables
export DATABASE_URL="postgresql://trader:trader123@localhost:5432/trading_system"
export REDIS_URL="redis://localhost:6379"

# Run individual services
cd services/exchange && python -m uvicorn main:app --reload --port 8001
cd services/symbol && python -m uvicorn main:app --reload --port 8002
# ... etc
```

### Testing

```bash
# Run unit tests
pytest tests/

# Integration tests
pytest tests/integration/

# Load tests
python scripts/load_generator.py --users 100 --duration 300
```

## Performance Characteristics

**Target Performance:**

- Order processing: < 50ms p95 latency
- Price updates: < 10ms propagation
- Throughput: 1000+ orders/second
- Concurrent users: 500+

**Monitoring:**

- All services expose `/metrics` endpoints
- Redis used for caching and pub/sub
- PostgreSQL for persistent order storage
- Horizontal scaling via Docker replicas

## Architecture Decisions

### Event-Driven Design

- Redis Streams for reliable event processing
- Async order state updates
- Separation of concerns between services

### Data Storage

- PostgreSQL for ACID compliance on orders
- Redis for high-speed price caching
- Prices in cents to avoid floating point issues

### Service Communication

- HTTP APIs for synchronous operations
- Redis pub/sub for real-time events
- SSE for client price streaming

## Future Enhancements

- [ ] WebSocket support for bidirectional communication
- [ ] Advanced order types (stop-loss, trailing stops)
- [ ] Real market data integration
- [ ] User authentication and authorization
- [ ] Risk management and position limits
- [ ] Advanced matching engine with depth of book
- [ ] Kubernetes deployment manifests
- [ ] Grafana dashboards for monitoring

## License

MIT License - see LICENSE file for details.
