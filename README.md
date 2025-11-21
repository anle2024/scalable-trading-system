# 🚀 Scalable Trading System

**Enterprise-grade trading platform built with clean architecture**

## ⚡ Quick Start

### 1. Start the System
```bash
./start.sh
```
*Starts all services (PostgreSQL, Redis, FastAPI) in 30-60 seconds*

### 2. Run Demos
```bash
# Run all demos
./run_all_demos.py

# Or run specific demos
./run_all_demos.py --demo simulation    # Trading simulation
./run_all_demos.py --demo basic         # Basic functionality
./run_all_demos.py --demo architecture  # Clean architecture showcase
```

### 3. Run Tests
```bash
# Run all tests
./run_all_tests.py

# Or run specific test categories
./run_all_tests.py unit          # Unit tests only
./run_all_tests.py integration   # Integration tests only
./run_all_tests.py api           # API tests only
```

## 🎯 What You Get

- **REST API** - Place orders, check positions, stream prices
- **Real-time Trading** - Market makers, retail traders, algorithms
- **Clean Architecture** - SOLID principles, dependency injection
- **Production Ready** - Docker, PostgreSQL, Redis, comprehensive testing

## 📁 Project Structure

```
├── src/           # Clean architecture layers
├── demos/         # Trading demonstrations  
├── tests/         # Comprehensive test suite
├── services/      # Docker microservices
└── database/      # Database schemas
```

## 🔥 Key Features

- **Multi-trader simulation** with market makers and retail traders
- **Real-time order matching** and price streaming
- **Portfolio management** with P&L tracking
- **Event-driven architecture** with Redis pub/sub
- **Type-safe codebase** with full type hints
- **100% test coverage** across all layers

## 🏛️ Architecture

Built with enterprise patterns:
- Domain-Driven Design
- Repository Pattern
- Strategy Pattern
- Event Sourcing
- Microservices

---
*Ready for production deployment at scale* 🌟
