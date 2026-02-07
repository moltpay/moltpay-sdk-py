"""
API client for MoltPay API with retry logic and circuit breaker
"""

from typing import Optional, Dict, List, Any, TYPE_CHECKING
import httpx
import logging
from datetime import datetime

from .errors import NetworkError, ConfigurationError
from .types import Network
from .utils import (
    CircuitBreaker,
    RateLimiter,
    retry_with_exponential_backoff,
)
from .errors import CircuitBreakerOpenError, RateLimitError

if TYPE_CHECKING:
    from .sdk import SDKConfig

logger = logging.getLogger(__name__)


class ApiClient:
    """
    HTTP client for MoltPay API with resilience features.

    Features:
    - Automatic retry with exponential backoff
    - Circuit breaker to prevent cascading failures
    - Rate limiting
    - Request signing support
    """

    def __init__(
        self,
        base_url: str,
        timeout: int = 30,
        max_retries: int = 3,
        circuit_breaker_threshold: int = 5,
        rate_limit_capacity: int = 10,
        rate_limit_refill_rate: float = 1.0,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
    ):
        """
        Initialize API client.

        Args:
            base_url: Base URL for MoltPay API
            timeout: Request timeout in seconds
            max_retries: Maximum number of retry attempts
            circuit_breaker_threshold: Failures before opening circuit
            rate_limit_capacity: Rate limiter burst capacity
            rate_limit_refill_rate: Rate limiter refill rate (tokens/sec)
            api_key: Optional API key for authentication
            api_secret: Optional API secret for request signing
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.api_key = api_key
        self.api_secret = api_secret

        # Configure HTTP client with limits and connection pooling
        limits = httpx.Limits(
            max_keepalive_connections=20,
            max_connections=50,
            keepalive_expiry=30.0,
        )
        self.client = httpx.AsyncClient(
            timeout=timeout,
            limits=limits,
            headers={
                "User-Agent": "moltpay-sdk-py/0.1.0",
                "Content-Type": "application/json",
            },
        )

        # Circuit breaker for preventing cascading failures
        self._circuit_breaker = CircuitBreaker(
            failure_threshold=circuit_breaker_threshold,
            recovery_timeout=60.0,
            expected_exception=(NetworkError, httpx.HTTPError),
        )

        # Rate limiter
        self._rate_limiter = RateLimiter(
            capacity=rate_limit_capacity,
            refill_rate=rate_limit_refill_rate,
        )

    def _sign_request(self, payload: Dict[str, Any], timestamp: str) -> Optional[str]:
        """
        Sign request payload with HMAC-SHA256.

        Args:
            payload: Request payload to sign
            timestamp: Request timestamp

        Returns:
            Signature hex string or None if no api_secret configured
        """
        if not self.api_secret:
            return None

        import hmac
        import hashlib
        import json

        # Create payload string with timestamp
        payload_str = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        message = f"{timestamp}.{payload_str}"

        # Create HMAC signature
        signature = hmac.new(
            self.api_secret.encode(), message.encode(), hashlib.sha256
        ).hexdigest()

        return signature

    async def _make_request(
        self,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Make HTTP request with retry, circuit breaker, and rate limiting.

        Args:
            method: HTTP method (GET, POST, etc.)
            path: API path
            payload: Optional request payload

        Returns:
            Response JSON

        Raises:
            NetworkError: If request fails
            CircuitBreakerOpenError: If circuit breaker is open
            RateLimitError: If rate limit exceeded
        """
        # Check rate limit first
        await self._rate_limiter.acquire()

        url = f"{self.base_url}{path}"

        async def _do_request() -> Dict[str, Any]:
            # Prepare headers with authentication
            headers = {}
            if self.api_key:
                headers["X-API-Key"] = self.api_key

            # Add request signing if secret is configured
            if payload and self.api_secret:
                timestamp = datetime.utcnow().isoformat()
                signature = self._sign_request(payload, timestamp)
                if signature:
                    headers["X-Signature"] = signature
                    headers["X-Timestamp"] = timestamp

            # Make request
            if method.upper() == "GET":
                response = await self.client.get(url, params=payload, headers=headers)
            elif method.upper() == "POST":
                response = await self.client.post(url, json=payload, headers=headers)
            elif method.upper() == "PUT":
                response = await self.client.put(url, json=payload, headers=headers)
            elif method.upper() == "DELETE":
                response = await self.client.delete(url, headers=headers)
            else:
                raise NetworkError(f"Unsupported HTTP method: {method}")

            response.raise_for_status()
            return response.json()

        # Execute with circuit breaker protection
        try:
            return await self._circuit_breaker.call(_do_request)
        except CircuitBreakerOpenError:
            # Re-raise as-is
            raise
        except Exception as e:
            # Wrap in NetworkError for retry logic
            raise NetworkError(f"Request failed: {str(e)}") from e

    async def create_account(
        self, agent_id: str, initial_balance: str = "0"
    ) -> Dict[str, Any]:
        """
        Create agent account.

        Args:
            agent_id: Unique agent identifier
            initial_balance: Initial balance amount

        Returns:
            Account creation response
        """
        payload = {"agent_id": agent_id, "initial_balance": initial_balance}

        try:
            return await retry_with_exponential_backoff(
                self._make_request,
                max_retries=self.max_retries,
                method="POST",
                path="/api/v1/accounts",
                payload=payload,
            )
        except CircuitBreakerOpenError as e:
            logger.error(f"Circuit breaker open when creating account: {e}")
            raise
        except Exception as e:
            logger.error(f"Failed to create account after retries: {e}")
            raise NetworkError(f"Failed to create account: {str(e)}") from e

    async def get_account(self, agent_id: str) -> Dict[str, Any]:
        """
        Get agent account details.

        Args:
            agent_id: Agent identifier

        Returns:
            Account details
        """
        try:
            return await retry_with_exponential_backoff(
                self._make_request,
                max_retries=self.max_retries,
                method="GET",
                path=f"/api/v1/accounts/{agent_id}",
                payload=None,
            )
        except CircuitBreakerOpenError:
            logger.warning("Circuit breaker open when getting account")
            raise
        except Exception as e:
            raise NetworkError(f"Failed to get account: {str(e)}") from e

    async def send_payment(self, payment_request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Send payment.

        Args:
            payment_request: Payment request details

        Returns:
            Payment result
        """
        try:
            return await retry_with_exponential_backoff(
                self._make_request,
                max_retries=self.max_retries,
                method="POST",
                path="/api/v1/payments",
                payload=payment_request,
            )
        except CircuitBreakerOpenError as e:
            logger.error(f"Circuit breaker open when sending payment: {e}")
            raise
        except Exception as e:
            raise NetworkError(f"Failed to send payment: {str(e)}") from e

    async def get_transaction(self, tx_hash: str) -> Dict[str, Any]:
        """
        Get transaction details.

        Args:
            tx_hash: Transaction hash

        Returns:
            Transaction details
        """
        try:
            return await retry_with_exponential_backoff(
                self._make_request,
                max_retries=self.max_retries,
                method="GET",
                path=f"/api/v1/transactions/{tx_hash}",
                payload=None,
            )
        except CircuitBreakerOpenError:
            logger.warning("Circuit breaker open when getting transaction")
            raise
        except Exception as e:
            raise NetworkError(f"Failed to get transaction: {str(e)}") from e

    async def get_balance(self, agent_id: str, currency: str = "MPAY") -> Dict[str, Any]:
        """
        Get account balance.

        Args:
            agent_id: Agent identifier
            currency: Currency to query

        Returns:
            Balance details
        """
        try:
            return await retry_with_exponential_backoff(
                self._make_request,
                max_retries=self.max_retries,
                method="GET",
                path=f"/api/v1/accounts/{agent_id}/balance",
                payload={"currency": currency},
            )
        except Exception as e:
            raise NetworkError(f"Failed to get balance: {str(e)}") from e

    async def get_balances(self, agent_id: str) -> Dict[str, Any]:
        """
        Get all account balances.

        Args:
            agent_id: Agent identifier

        Returns:
            All balances
        """
        try:
            return await retry_with_exponential_backoff(
                self._make_request,
                max_retries=self.max_retries,
                method="GET",
                path=f"/api/v1/accounts/{agent_id}/balances",
                payload=None,
            )
        except Exception as e:
            raise NetworkError(f"Failed to get balances: {str(e)}") from e

    async def close(self) -> None:
        """Close HTTP client and cleanup resources"""
        try:
            await self.client.aclose()
        except Exception as e:
            logger.warning(f"Error closing HTTP client: {e}")

    async def __aenter__(self):
        """Async context manager entry"""
        return self

    async def __aexit__(self, *args):
        """Async context manager exit"""
        await self.close()

    @property
    def circuit_breaker_state(self) -> str:
        """Get current circuit breaker state"""
        return self._circuit_breaker.state

    @property
    def circuit_breaker_failures(self) -> int:
        """Get current circuit breaker failure count"""
        return self._circuit_breaker.failure_count

    @property
    def available_rate_limit_tokens(self) -> float:
        """Get available rate limit tokens"""
        return self._rate_limiter.get_available_tokens()

    def reset_circuit_breaker(self) -> None:
        """Reset circuit breaker to CLOSED state"""
        self._circuit_breaker.reset()
        logger.info("Circuit breaker manually reset")
