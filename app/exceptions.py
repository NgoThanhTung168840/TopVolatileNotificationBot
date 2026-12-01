"""Application-specific exception hierarchy."""


class ApplicationError(Exception):
    """Base class for expected application failures."""


class ConfigurationError(ApplicationError):
    """Raised when environment configuration is missing or invalid."""


class LifecycleError(ApplicationError):
    """Raised when the application cannot start or stop cleanly."""


class MarketDataError(ApplicationError):
    """Raised when Binance market data cannot be parsed or consumed safely."""
