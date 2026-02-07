"""
MoltPay Python SDK

Python SDK for interacting with MoltPay protocol from Python applications.
"""

from .sdk import MoltPaySDK
from .account import AgentAccount
from .stream import PaymentStream, StreamManager
from .batch import BatchPayment
from .types import (
    SDKConfig,
    Network,
    Chain,
    Currency,
    Balance,
    PaymentRequest,
    PaymentResult,
    Transaction,
    PolicyConfig,
)
from .errors import (
    MoltPaySDKError,
    ConfigurationError,
    NetworkError,
    PaymentError,
    PolicyViolationError,
    InsufficientBalanceError,
    CircuitBreakerOpenError,
    RateLimitError,
)
from .utils import (
    CircuitBreaker,
    RateLimiter,
    with_retry,
)

__version__ = "0.2.0"

__all__ = [
    # Core
    "MoltPaySDK",
    "AgentAccount",
    "PaymentStream",
    "StreamManager",
    "BatchPayment",
    # Types
    "SDKConfig",
    "Network",
    "Chain",
    "Currency",
    "Balance",
    "PaymentRequest",
    "PaymentResult",
    "Transaction",
    "PolicyConfig",
    # Errors
    "MoltPaySDKError",
    "ConfigurationError",
    "NetworkError",
    "PaymentError",
    "PolicyViolationError",
    "InsufficientBalanceError",
    "CircuitBreakerOpenError",
    "RateLimitError",
    # Utilities
    "CircuitBreaker",
    "RateLimiter",
    "with_retry",
]
