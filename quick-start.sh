#!/bin/bash

# Quick start script for Docker Desktop users
# This script assumes Docker Desktop is already running

echo "🚀 Quick Start - Trading System"
echo "================================"

# Determine Docker Compose command
DOCKER_COMPOSE_CMD=""
if command -v docker-compose > /dev/null 2>&1; then
    DOCKER_COMPOSE_CMD="docker-compose"
elif docker compose version > /dev/null 2>&1; then
    DOCKER_COMPOSE_CMD="docker compose"
else
    echo "❌ Docker Compose not found!"
    echo ""
    echo "🔧 Installation options:"
    echo "1. Install Docker Desktop (includes Docker Compose): https://docker.com/products/docker-desktop"
    echo "2. Or install docker-compose separately: pip install docker-compose"
    echo "3. Or use newer Docker CLI: ensure 'docker compose' works"
    exit 1
fi

echo "✅ Using: $DOCKER_COMPOSE_CMD"

# Quick start
echo ""
echo "📦 Starting services..."
$DOCKER_COMPOSE_CMD up -d

echo ""
echo "⏳ Waiting for services (30 seconds)..."
sleep 30

# Quick health check
echo ""
echo "🔍 Health check..."
if curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo "✅ Trading System is ready!"
    echo ""
    echo "🎯 Try these commands:"
    echo "   curl http://localhost:8000/health"
    echo "   curl http://localhost:8000/symbol/AAPL"
    echo "   python scripts/test_client.py"
else
    echo "⚠️  System may still be starting up..."
    echo "   Check logs: $DOCKER_COMPOSE_CMD logs -f"
    echo "   Or try the full start script: ./start.sh"
fi

echo ""
echo "🛑 To stop: $DOCKER_COMPOSE_CMD down"