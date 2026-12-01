"""Application-specific exception hierarchy."""


class ApplicationError(Exception):
    """Base class for expected application failures."""


class ConfigurationError(ApplicationError):
    """Raised when environment configuration is missing or invalid."""


class LifecycleError(ApplicationError):
    """Raised when the application cannot start or stop cleanly."""


class BinanceRestError(ApplicationError):
    """Base class for Binance REST failures."""


class BinancePayloadError(BinanceRestError):
    """Raised when Binance returns a malformed or incompatible payload."""


class BinanceRateLimitError(BinanceRestError):
    """Raised after a request remains rate limited after bounded retries."""


class BinanceIpBanError(BinanceRestError):
    """Raised immediately when Binance reports an HTTP 418 IP ban."""


class BinanceUnavailableError(BinanceRestError):
    """Raised when Binance is unavailable after bounded retries."""


class MarketDataError(ApplicationError):
    """Raised when Binance market data cannot be parsed or consumed safely."""


class TelegramError(ApplicationError):
    """Raised when Telegram rejects or cannot confirm a request."""
