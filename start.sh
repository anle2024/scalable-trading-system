#!/bin/bash

# Startup script for the Scalable Trading System
# This script starts all services and sets up the environment

set -e

echo "🚀 Starting Scalable Trading System"
echo "=================================="

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker first."
    exit 1
fi

# Check if Docker Compose is available (try both old and new syntax)
DOCKER_COMPOSE_CMD=""
if command -v docker-compose > /dev/null 2>&1; then
    DOCKER_COMPOSE_CMD="docker-compose"
elif docker compose version > /dev/null 2>&1; then
    DOCKER_COMPOSE_CMD="docker compose"
else
    echo "❌ Docker Compose not found. Please install Docker Compose or update Docker Desktop."
    echo "   Try: 'docker compose version' or 'docker-compose version'"
    exit 1
fi

echo "✅ Docker and Docker Compose are available ($DOCKER_COMPOSE_CMD)"

# Build and start services
echo ""
echo "📦 Building and starting services..."
$DOCKER_COMPOSE_CMD up --build -d

# Wait for services to be healthy
echo ""
echo "⏳ Waiting for services to be ready..."

# Wait for PostgreSQL
echo "   Waiting for PostgreSQL..."
for i in {1..30}; do
    if $DOCKER_COMPOSE_CMD exec -T postgres pg_isready -U trader -d trading_system > /dev/null 2>&1; then
        break
    fi
    if [ $i -eq 30 ]; then
        echo "❌ PostgreSQL failed to start"
        $DOCKER_COMPOSE_CMD logs postgres
        exit 1
    fi
    sleep 2
done
echo "   ✅ PostgreSQL is ready"

# Wait for Redis
echo "   Waiting for Redis..."
for i in {1..30}; do
    if $DOCKER_COMPOSE_CMD exec -T redis redis-cli ping > /dev/null 2>&1; then
        break
    fi
    if [ $i -eq 30 ]; then
        echo "❌ Redis failed to start"
        $DOCKER_COMPOSE_CMD logs redis
        exit 1
    fi
    sleep 2
done
echo "   ✅ Redis is ready"

# Wait for Exchange Simulator
echo "   Waiting for Exchange Simulator..."
for i in {1..30}; do
    if curl -s http://localhost:8001/health > /dev/null 2>&1; then
        break
    fi
    if [ $i -eq 30 ]; then
        echo "❌ Exchange Simulator failed to start"
        $DOCKER_COMPOSE_CMD logs exchange-simulator
        exit 1
    fi
    sleep 2
done
echo "   ✅ Exchange Simulator is ready"

# Wait for Symbol Service
echo "   Waiting for Symbol Service..."
for i in {1..30}; do
    if curl -s http://localhost:8002/health > /dev/null 2>&1; then
        break
    fi
    if [ $i -eq 30 ]; then
        echo "❌ Symbol Service failed to start"
        $DOCKER_COMPOSE_CMD logs symbol-service
        exit 1
    fi
    sleep 2
done
echo "   ✅ Symbol Service is ready"

# Wait for Order Service
echo "   Waiting for Order Service..."
for i in {1..30}; do
    if curl -s http://localhost:8003/health > /dev/null 2>&1; then
        break
    fi
    if [ $i -eq 30 ]; then
        echo "❌ Order Service failed to start"
        $DOCKER_COMPOSE_CMD logs order-service
        exit 1
    fi
    sleep 2
done
echo "   ✅ Order Service is ready"

# Wait for API Gateway
echo "   Waiting for API Gateway..."
for i in {1..30}; do
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        break
    fi
    if [ $i -eq 30 ]; then
        echo "❌ API Gateway failed to start"
        $DOCKER_COMPOSE_CMD logs api-gateway
        exit 1
    fi
    sleep 2
done
echo "   ✅ API Gateway is ready"

echo ""
echo "🎉 All services are running successfully!"
echo ""
echo "📊 Service URLs:"
echo "   API Gateway:        http://localhost:8000"
echo "   Exchange Simulator: http://localhost:8001" 
echo "   Symbol Service:     http://localhost:8002"
echo "   Order Service:      http://localhost:8003"
echo ""
echo "🔍 Health Checks:"
echo "   Overall Health:     curl http://localhost:8000/health"
echo "   Available Symbols:  curl http://localhost:8000/symbols"
echo "   Price Stream:       curl http://localhost:8000/prices/stream?ticker=AAPL"
echo ""
echo "🧪 Testing:"
echo "   Run test client:    python scripts/test_client.py"
echo "   Run load test:      python scripts/load_generator.py --users 10 --duration 60"
echo ""
echo "📝 Logs:"
echo "   View all logs:      $DOCKER_COMPOSE_CMD logs -f"
echo "   View specific:      $DOCKER_COMPOSE_CMD logs -f api-gateway"
echo ""
echo "🛑 To stop:"
echo "   Stop all services:  $DOCKER_COMPOSE_CMD down"
echo ""