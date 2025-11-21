"""
Shared test fixtures and configuration for the trading system tests.
"""

import pytest
import asyncio
import httpx
from typing import AsyncGenerator
from unittest.mock import AsyncMock, Mock


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def async_client() -> AsyncGenerator[httpx.AsyncClient, None]:
    """Create async HTTP client for API testing."""
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(30.0), base_url="http://localhost:8000"
    ) as client:
        yield client


@pytest.fixture
def base_url() -> str:
    """Base URL for API testing."""
    return "http://localhost:8000"


# Mock repository fixtures
@pytest.fixture
def mock_order_repository():
    """Create mock order repository."""
    return AsyncMock()


@pytest.fixture
def mock_portfolio_repository():
    """Create mock portfolio repository."""
    return AsyncMock()


@pytest.fixture
def mock_matching_engine():
    """Create mock matching engine."""
    return AsyncMock()


@pytest.fixture
def mock_event_publisher():
    """Create mock event publisher."""
    return AsyncMock()


@pytest.fixture
def mock_notification_service():
    """Create mock notification service."""
    return AsyncMock()


@pytest.fixture
def mock_risk_service():
    """Create mock risk service."""
    risk_service = AsyncMock()
    risk_service.validate_order.return_value = True
    return risk_service
