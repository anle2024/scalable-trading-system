# Development Guide

## Local Development Setup

### Prerequisites

- Docker Desktop (latest version)
- Python 3.9+
- Git

**Docker Compose Note:** Modern Docker installations use `docker compose` (without hyphen). Our scripts automatically detect which version you have.

### Quick Start

1. **Clone and start the system:**

```bash
git clone <repo-url>
cd scalable-trading-system
./start.sh
```

2. **Test the API:**

```bash
# Install test dependencies
pip install httpx aiohttp aiohttp-sse-client

# Run test client
python scripts/test_client.py

# Run load test
python scripts/load_generator.py --users 10 --duration 60
```

## Architecture Deep Dive

### Service Communication Flow

```
Client Request → API Gateway → Service → Database/Exchange
                      ↓
Price Updates → Redis Pub/Sub → Symbol Service → Clients (SSE)
                      ↓
Trade Events → Redis Streams → Trade Processor → Database
```

### Database Design

**Key Design Decisions:**

- Prices stored in cents (BIGINT) to avoid floating-point precision issues
- UUIDs for order IDs to enable distributed scaling
- Separate trades table for audit trail
- Status-based order lifecycle management

**Order States:**

```
pending → submitted → partially_filled → filled
   ↓            ↓            ↓
cancelled   cancelled   cancelled
   ↓            ↓
failed      failed
```

### Event-Driven Architecture

**Redis Streams:**

- `trades` - Trade execution events from exchange
- `orders` - Order status change events
- `prices` - Price update events

**Redis Pub/Sub:**

- `price:{ticker}` - Real-time price broadcasts for SSE

### Performance Considerations

**Caching Strategy:**

- Symbol prices cached in Redis hash
- Order book maintained in memory (Exchange Simulator)
- Database connection pooling

**Scaling Points:**

- API Gateway: Stateless, can scale horizontally
- Services: Independent scaling based on load
- Database: Read replicas for order history
- Redis: Cluster mode for high availability

## Development Workflow

### Running Individual Services

For development, you can run services individually:

```bash
# Start dependencies
docker-compose up postgres redis -d

# Run Exchange Simulator
cd services/exchange
pip install -r ../../requirements.txt
python -m uvicorn main:app --reload --port 8001

# Run Symbol Service
cd services/symbol
python -m uvicorn main:app --reload --port 8002

# Run Order Service
cd services/order
python -m uvicorn main:app --reload --port 8003

# Run Trade Processor
cd services/trade-processor
python main.py

# Run API Gateway
cd services/gateway
python -m uvicorn main:app --reload --port 8000
```

### Database Management

```bash
# Connect to PostgreSQL
docker-compose exec postgres psql -U trader -d trading_system

# View orders
SELECT id, user_id, symbol_id, side, type, quantity, status, created_at
FROM orders ORDER BY created_at DESC LIMIT 10;

# View trades
SELECT t.id, o.side, s.ticker, t.price, t.quantity, t.created_at
FROM trades t
JOIN orders o ON t.order_id = o.id
JOIN symbols s ON t.symbol_id = s.id
ORDER BY t.created_at DESC LIMIT 10;
```

### Redis Operations

```bash
# Connect to Redis
docker-compose exec redis redis-cli

# View current prices
HGETALL symbol_prices

# Monitor price updates
PSUBSCRIBE price:*

# View streams
XREAD STREAMS trades 0
XREAD STREAMS prices 0
```

## Testing Strategies

### Unit Tests

```bash
# Run unit tests for individual services
cd services/order
pytest tests/

# Test with coverage
pytest --cov=main tests/
```

### Integration Tests

```bash
# Test full API workflow
python scripts/test_client.py

# Test concurrent users
python scripts/load_generator.py --users 50 --duration 120
```

### Performance Testing

**Load Test Scenarios:**

1. **Price Streaming:** Multiple clients subscribing to price feeds
2. **Order Placement:** High-frequency order submission
3. **Mixed Workload:** Combination of orders, cancellations, and queries

**Key Metrics:**

- Order placement latency (target: <50ms p95)
- Price update propagation (target: <10ms)
- Throughput (target: >1000 orders/sec)
- Error rate (target: <0.1%)

## Monitoring and Debugging

### Health Checks

- `GET /health` - Overall system health
- `GET /metrics` - Performance metrics
- Docker Compose health checks for dependencies

### Logging

- Structured JSON logging with correlation IDs
- Centralized log aggregation via Docker logs
- Different log levels per service (DEBUG in development)

### Common Issues

**Docker Compose Issues:**

- `docker-compose not found` → Install Docker Desktop or try `docker compose` command
- `permission denied` → Ensure Docker Desktop is running and you have permissions
- `port already in use` → Stop existing services on ports 8000-8003, 5432, 6379

**Service Startup:**

- Ensure PostgreSQL is fully initialized before starting Order Service
- Redis connection failures → check Redis container health
- Port conflicts → verify no other services using 8000-8003

**Performance:**

- High memory usage → Check for Redis memory leaks in price data
- Slow responses → Profile database queries and connection pools
- Message backlog → Monitor Redis stream lag

**Quick Fixes:**

```bash
# Reset everything
docker compose down -v  # Remove volumes
docker compose up --build -d

# Check service status
docker compose ps
docker compose logs <service-name>

# Test connectivity
curl http://localhost:8000/health
```

## Extension Ideas

### Advanced Features

1. **WebSocket Support:** Real-time bidirectional communication
2. **Advanced Order Types:** Stop-loss, trailing stops, iceberg orders
3. **Risk Management:** Position limits, margin requirements
4. **Market Data:** Level 2 order book, historical data
5. **User Authentication:** JWT tokens, role-based access

### Infrastructure Improvements

1. **Kubernetes Deployment:** Production-ready orchestration
2. **Message Queues:** Replace Redis Streams with Kafka
3. **Distributed Tracing:** Jaeger/Zipkin for request tracing
4. **Metrics Collection:** Prometheus + Grafana dashboards
5. **Circuit Breakers:** Resilience patterns for service communication

### Scalability Enhancements

1. **Database Sharding:** Partition orders by user or symbol
2. **Caching Layers:** Multi-level caching strategy
3. **Read Replicas:** Separate read/write database instances
4. **CDN Integration:** Static asset delivery
5. **Geographic Distribution:** Multi-region deployment
