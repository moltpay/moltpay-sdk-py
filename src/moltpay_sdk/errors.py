"""
Error types for MoltPay SDK
"""


class MoltPaySDKError(Exception):
    """Base exception for MoltPay SDK"""

    pass


class ConfigurationError(MoltPaySDKError):
    """Configuration error"""

    pass


class NetworkError(MoltPaySDKError):
    """Network/connection error"""

    pass


class PaymentError(MoltPaySDKError):
    """Payment processing error"""

    pass


class PolicyViolationError(MoltPaySDKError):
    """Policy violation error"""

    def __init__(self, message: str, violation_details: dict = None):
        super().__init__(message)
        self.violation_details = violation_details or {}


class InsufficientBalanceError(PaymentError):
    """Insufficient balance error"""

    pass


class TransactionError(PaymentError):
    """Transaction error"""

    pass


class ChainAdapterError(MoltPaySDKError):
    """Chain adapter error"""

    pass


class CircuitBreakerOpenError(NetworkError):
    """Raised when circuit breaker is OPEN and blocking requests"""

    pass


class RateLimitError(NetworkError):
    """Raised when rate limit is exceeded"""

    pass
