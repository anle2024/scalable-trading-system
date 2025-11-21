"""Application exceptions - Clear error types for business logic failures."""

from typing import Optional
from uuid import UUID


class TradingSystemError(Exception):
    """Base exception for trading system errors."""

    def __init__(self, message: str, error_code: Optional[str] = None):
        self.message = message
        self.error_code = error_code
        super().__init__(message)


class OrderValidationError(TradingSystemError):
    """Raised when order validation fails."""

    def __init__(self, message: str, order_id: Optional[UUID] = None):
        self.order_id = order_id
        super().__init__(message, "ORDER_VALIDATION_FAILED")


class InsufficientFundsError(TradingSystemError):
    """Raised when user has insufficient funds or positions."""

    def __init__(self, message: str, user_id: Optional[UUID] = None):
        self.user_id = user_id
        super().__init__(message, "INSUFFICIENT_FUNDS")


class RiskLimitExceededError(TradingSystemError):
    """Raised when order exceeds risk limits."""

    def __init__(self, message: str, user_id: Optional[UUID] = None):
        self.user_id = user_id
        super().__init__(message, "RISK_LIMIT_EXCEEDED")


class OrderNotFoundError(TradingSystemError):
    """Raised when order is not found."""

    def __init__(self, message: str, order_id: Optional[UUID] = None):
        self.order_id = order_id
        super().__init__(message, "ORDER_NOT_FOUND")


class SymbolNotFoundError(TradingSystemError):
    """Raised when symbol is not found."""

    def __init__(self, message: str, ticker: Optional[str] = None):
        self.ticker = ticker
        super().__init__(message, "SYMBOL_NOT_FOUND")


class PortfolioNotFoundError(TradingSystemError):
    """Raised when portfolio is not found."""

    def __init__(self, message: str, user_id: Optional[UUID] = None):
        self.user_id = user_id
        super().__init__(message, "PORTFOLIO_NOT_FOUND")


class MarketClosedError(TradingSystemError):
    """Raised when attempting to trade while market is closed."""

    def __init__(self, message: str = "Market is currently closed"):
        super().__init__(message, "MARKET_CLOSED")


class ExternalServiceError(TradingSystemError):
    """Raised when external service call fails."""

    def __init__(self, message: str, service_name: Optional[str] = None):
        self.service_name = service_name
        super().__init__(message, "EXTERNAL_SERVICE_ERROR")
