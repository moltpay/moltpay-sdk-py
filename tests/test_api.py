"""
Tests for API client
"""

import pytest
from unittest.mock import AsyncMock, Mock, patch
from moltpay_sdk.api import ApiClient
from moltpay_sdk.errors import NetworkError, CircuitBreakerOpenError, RateLimitError
from moltpay_sdk.utils import CircuitBreaker, RateLimiter


@pytest.fixture
def api_client():
    """Create API client fixture"""
    return ApiClient(
        base_url="https://api.test.moltpay.app",
        timeout=30,
        max_retries=2,
        circuit_breaker_threshold=3,
        rate_limit_capacity=5,
    )


@pytest.mark.asyncio
async def test_api_client_init():
    """Test API client initialization"""
    client = ApiClient(
        base_url="https://api.test.moltpay.app",
        api_key="test-key",
        api_secret="test-secret",
    )

    assert client.base_url == "https://api.test.moltpay.app"
    assert client.api_key == "test-key"
    assert client.api_secret == "test-secret"
    assert client.max_retries == 3

    await client.close()


@pytest.mark.asyncio
async def test_create_account(api_client):
    """Test account creation"""
    with patch.object(api_client._circuit_breaker, "call", new=AsyncMock()) as mock_cb:
        mock_cb.return_value = {"agent_id": "test-agent", "balances": {"MPAY": "1000"}}

        result = await api_client.create_account("test-agent", "1000")

        assert result["agent_id"] == "test-agent"
        assert result["balances"]["MPAY"] == "1000"


@pytest.mark.asyncio
async def test_get_account(api_client):
    """Test getting account"""
    with patch.object(api_client._circuit_breaker, "call", new=AsyncMock()) as mock_cb:
        mock_cb.return_value = {"agent_id": "test-agent", "balances": {"MPAY": "500"}}

        result = await api_client.get_account("test-agent")

        assert result["agent_id"] == "test-agent"
        assert result["balances"]["MPAY"] == "500"


@pytest.mark.asyncio
async def test_send_payment(api_client):
    """Test sending payment"""
    payment_request = {
        "from": "agent-1",
        "to": "agent-2",
        "amount": "100",
        "currency": "MPAY",
    }

    with patch.object(api_client._circuit_breaker, "call", new=AsyncMock()) as mock_cb:
        mock_cb.return_value = {
            "transaction_hash": "0x123",
            "status": "completed",
        }

        result = await api_client.send_payment(payment_request)

        assert result["transaction_hash"] == "0x123"
        assert result["status"] == "completed"


@pytest.mark.asyncio
async def test_circuit_breaker_open():
    """Test circuit breaker opens after threshold"""
    circuit_breaker = CircuitBreaker(
        failure_threshold=2,
        recovery_timeout=60.0,
    )

    # Mock function that always fails
    async def failing_func():
        raise NetworkError("Connection failed")

    # First failure - NetworkError should be raised
    try:
        await circuit_breaker.call(failing_func)
        assert False, "Should have raised NetworkError"
    except NetworkError:
        pass

    assert circuit_breaker.failure_count == 1
    assert circuit_breaker.state == "CLOSED"

    # Second failure - NetworkError should be raised, circuit opens
    try:
        await circuit_breaker.call(failing_func)
        assert False, "Should have raised NetworkError"
    except NetworkError:
        pass

    assert circuit_breaker.failure_count == 2
    assert circuit_breaker.state == "OPEN"

    # Third call should raise CircuitBreakerOpenError immediately
    with pytest.raises(CircuitBreakerOpenError):
        await circuit_breaker.call(failing_func)


@pytest.mark.asyncio
async def test_circuit_breaker_reset():
    """Test circuit breaker reset functionality"""
    circuit_breaker = CircuitBreaker(failure_threshold=2)

    async def failing_func():
        raise NetworkError("Failed")

    # Trigger failures to open circuit
    try:
        await circuit_breaker.call(failing_func)
    except NetworkError:
        pass
    try:
        await circuit_breaker.call(failing_func)
    except NetworkError:
        pass

    assert circuit_breaker.state == "OPEN"

    # Reset circuit breaker
    circuit_breaker.reset()
    assert circuit_breaker.state == "CLOSED"
    assert circuit_breaker.failure_count == 0


@pytest.mark.asyncio
async def test_rate_limiter():
    """Test rate limiter functionality"""
    from moltpay_sdk.utils import RateLimitError

    rate_limiter = RateLimiter(capacity=5, refill_rate=1.0)

    # Should allow acquiring tokens within capacity
    for _ in range(5):
        await rate_limiter.acquire()

    # Next acquire should fail (rate limited)
    with pytest.raises(RateLimitError):
        await rate_limiter.acquire()


@pytest.mark.asyncio
async def test_rate_limiter_reset():
    """Test rate limiter reset"""
    rate_limiter = RateLimiter(capacity=5)

    # Use all tokens
    for _ in range(5):
        await rate_limiter.acquire()

    assert rate_limiter.get_available_tokens() < 1

    # Reset
    rate_limiter.reset()
    assert rate_limiter.get_available_tokens() == 5.0


@pytest.mark.asyncio
async def test_request_signing(api_client):
    """Test request signing functionality"""
    api_client.api_secret = "test-secret"

    payload = {"agent_id": "test", "amount": "100"}
    timestamp = "2024-01-01T00:00:00"

    signature = api_client._sign_request(payload, timestamp)

    assert signature is not None
    assert isinstance(signature, str)
    assert len(signature) == 64  # SHA256 hex length


@pytest.mark.asyncio
async def test_async_context_manager():
    """Test API client as async context manager"""
    async with ApiClient(base_url="https://api.test.moltpay.app") as client:
        assert client is not None
        assert client.base_url == "https://api.test.moltpay.app"


@pytest.mark.asyncio
async def test_circuit_breaker_properties(api_client):
    """Test circuit breaker properties"""
    assert api_client.circuit_breaker_state == "CLOSED"
    assert api_client.circuit_breaker_failures == 0
    assert api_client.available_rate_limit_tokens > 0


@pytest.mark.asyncio
async def test_reset_circuit_breaker(api_client):
    """Test manual circuit breaker reset"""
    # Open the circuit breaker
    api_client._circuit_breaker._state = "OPEN"
    api_client._circuit_breaker._failure_count = 10

    assert api_client.circuit_breaker_state == "OPEN"

    # Reset
    api_client.reset_circuit_breaker()

    assert api_client.circuit_breaker_state == "CLOSED"
    assert api_client.circuit_breaker_failures == 0
