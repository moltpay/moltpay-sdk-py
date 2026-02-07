"""
Utility functions for MoltPay SDK
"""

import asyncio
import time
import logging
from typing import Optional, Callable, TypeVar, Any, List
from functools import wraps
from datetime import datetime, timedelta

from .errors import NetworkError, CircuitBreakerOpenError, RateLimitError

T = TypeVar("T")

logger = logging.getLogger(__name__)


class CircuitBreaker:
    """
    Circuit breaker pattern for preventing cascading failures.

    States:
    - CLOSED: Requests pass through normally
    - OPEN: Requests fail immediately with CircuitBreakerOpenError
    - HALF_OPEN: One request allowed to test if service has recovered
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
        expected_exception: type = Exception,
    ):
        """
        Initialize circuit breaker.

        Args:
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Seconds to wait before attempting recovery
            expected_exception: Exception type that counts as failure
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception

        self._failure_count: int = 0
        self._last_failure_time: Optional[float] = None
        self._state: str = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
        self._lock = asyncio.Lock()

    def _is_circuit_open(self) -> bool:
        """Check if circuit should be open based on failures"""
        if self._failure_count >= self.failure_threshold:
            if self._last_failure_time is not None:
                elapsed = time.time() - self._last_failure_time
                if elapsed < self.recovery_timeout:
                    return True
                # Recovery timeout elapsed, transition to HALF_OPEN
                self._state = "HALF_OPEN"
                self._failure_count = 0
        return False

    async def call(self, func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """
        Execute function with circuit breaker protection.

        Args:
            func: Function to execute
            *args: Function arguments
            **kwargs: Function keyword arguments

        Returns:
            Function result

        Raises:
            CircuitBreakerOpenError: If circuit is open
            Exception: If function raises exception
        """
        async with self._lock:
            if self._state == "OPEN" or self._is_circuit_open():
                if self._state != "HALF_OPEN":
                    self._state = "OPEN"
                raise CircuitBreakerOpenError(
                    f"Circuit breaker is OPEN. Will retry after {self.recovery_timeout} seconds."
                )

        try:
            result = await func(*args, **kwargs)

            # Success - reset failures and close circuit
            async with self._lock:
                self._failure_count = 0
                self._state = "CLOSED"

            return result

        except self.expected_exception as e:
            async with self._lock:
                self._failure_count += 1
                self._last_failure_time = time.time()

                if self._failure_count >= self.failure_threshold:
                    self._state = "OPEN"
                    logger.warning(
                        f"Circuit breaker OPEN after {self._failure_count} failures"
                    )

            raise

    def reset(self) -> None:
        """Reset circuit breaker to CLOSED state"""
        self._failure_count = 0
        self._last_failure_time = None
        self._state = "CLOSED"
        logger.info("Circuit breaker reset to CLOSED state")

    @property
    def state(self) -> str:
        """Get current circuit state"""
        return self._state

    @property
    def failure_count(self) -> int:
        """Get current failure count"""
        return self._failure_count


async def retry_with_exponential_backoff(
    func: Callable[..., T],
    max_retries: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 32.0,
    backoff_multiplier: float = 2.0,
    jitter: bool = True,
    retryable_exceptions: Optional[List[type]] = None,
    *args: Any,
    **kwargs: Any,
) -> T:
    """
    Retry function with exponential backoff.

    Args:
        func: Async function to retry
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay in seconds
        max_delay: Maximum delay in seconds
        backoff_multiplier: Multiplier for exponential backoff
        jitter: Add random jitter to delays
        retryable_exceptions: List of exception types to retry
        *args: Function arguments
        **kwargs: Function keyword arguments

    Returns:
        Function result

    Raises:
        Exception: If all retries exhausted
    """
    if retryable_exceptions is None:
        retryable_exceptions = [NetworkError, asyncio.TimeoutError]

    last_exception: Optional[Exception] = None
    delay = initial_delay

    for attempt in range(max_retries + 1):
        try:
            return await func(*args, **kwargs)

        except tuple(retryable_exceptions) as e:
            last_exception = e

            if attempt == max_retries:
                logger.error(
                    f"Max retries ({max_retries}) exceeded for {func.__name__}: {e}"
                )
                raise

            # Calculate delay with jitter
            actual_delay = delay
            if jitter:
                import random

                actual_delay = delay * (0.5 + random.random() * 0.5)

            actual_delay = min(actual_delay, max_delay)

            logger.warning(
                f"Attempt {attempt + 1}/{max_retries + 1} failed for {func.__name__}: {e}. "
                f"Retrying in {actual_delay:.2f}s..."
            )

            await asyncio.sleep(actual_delay)
            delay *= backoff_multiplier

        except Exception as e:
            # Non-retryable exception - raise immediately
            logger.error(f"Non-retryable exception in {func.__name__}: {e}")
            raise

    # Shouldn't reach here, but just in case
    if last_exception:
        raise last_exception
    raise RuntimeError("Unexpected state in retry logic") from None


class RateLimiter:
    """
    Token bucket rate limiter.

    Allows burst requests up to capacity, then refills at refill_rate.
    """

    def __init__(self, capacity: int = 10, refill_rate: float = 1.0):
        """
        Initialize rate limiter.

        Args:
            capacity: Maximum number of tokens (burst capacity)
            refill_rate: Tokens per second refill rate
        """
        self.capacity = capacity
        self.refill_rate = refill_rate
        self._tokens: float = float(capacity)
        self._last_update: float = time.time()
        self._lock = asyncio.Lock()

    async def acquire(self, tokens: int = 1) -> None:
        """
        Acquire tokens from bucket.

        Args:
            tokens: Number of tokens to acquire

        Raises:
            RateLimitError: If rate limit exceeded
        """
        async with self._lock:
            now = time.time()
            elapsed = now - self._last_update

            # Refill tokens based on elapsed time
            self._tokens = min(
                self.capacity, self._tokens + elapsed * self.refill_rate
            )
            self._last_update = now

            if self._tokens < tokens:
                raise RateLimitError(
                    f"Rate limit exceeded: need {tokens} tokens, "
                    f"have {self._tokens:.2f} tokens"
                )

            self._tokens -= tokens

    def get_available_tokens(self) -> float:
        """Get current available tokens (approximate)"""
        return self._tokens

    def reset(self) -> None:
        """Reset rate limiter to full capacity"""
        self._tokens = float(self.capacity)
        self._last_update = time.time()


def with_retry(
    max_retries: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 32.0,
    backoff_multiplier: float = 2.0,
    jitter: bool = True,
):
    """
    Decorator for adding retry logic to async functions.

    Args:
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay in seconds
        max_delay: Maximum delay in seconds
        backoff_multiplier: Multiplier for exponential backoff
        jitter: Add random jitter to delays
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> T:
            return await retry_with_exponential_backoff(
                func,
                max_retries=max_retries,
                initial_delay=initial_delay,
                max_delay=max_delay,
                backoff_multiplier=backoff_multiplier,
                jitter=jitter,
                *args,
                **kwargs,
            )

        return wrapper

    return decorator
