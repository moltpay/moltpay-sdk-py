"""
Tests for batch payment operations
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, Mock
from decimal import Decimal

from moltpay_sdk.batch import BatchPayment
from moltpay_sdk.types import PaymentRequest, PaymentResult, Currency
from moltpay_sdk.errors import PaymentError


@pytest.fixture
def mock_account():
    """Create mock account fixture"""
    account = Mock()
    account.agent_id = "test-agent"
    account.send_payment = AsyncMock()
    return account


@pytest.fixture
def payment_requests():
    """Create sample payment requests"""
    return [
        PaymentRequest(
            recipient="agent-1",
            amount="10.5",
            currency=Currency.MPAY,
        ),
        PaymentRequest(
            recipient="agent-2",
            amount="20.0",
            currency=Currency.MPAY,
        ),
        PaymentRequest(
            recipient="agent-3",
            amount="15.75",
            currency=Currency.MPAY,
        ),
    ]


@pytest.mark.asyncio
async def test_batch_payment_init(mock_account):
    """Test batch payment initialization"""
    batch = BatchPayment(mock_account)
    assert batch.account == mock_account


@pytest.mark.asyncio
async def test_send_batch(mock_account, payment_requests):
    """Test sending batch payments"""
    from moltpay_sdk.types import Chain

    # Mock successful payments
    mock_account.send_payment.side_effect = [
        PaymentResult(
            transaction_hash="0x1",
            status="completed",
            from_address="test-agent",
            to_address="agent-1",
            amount="10.5",
            currency=Currency.MPAY,
            chain=Chain.ETHEREUM,
        ),
        PaymentResult(
            transaction_hash="0x2",
            status="completed",
            from_address="test-agent",
            to_address="agent-2",
            amount="20.0",
            currency=Currency.MPAY,
            chain=Chain.ETHEREUM,
        ),
        PaymentResult(
            transaction_hash="0x3",
            status="completed",
            from_address="test-agent",
            to_address="agent-3",
            amount="15.75",
            currency=Currency.MPAY,
            chain=Chain.ETHEREUM,
        ),
    ]

    batch = BatchPayment(mock_account)
    results = await batch.send_batch(payment_requests, concurrency=2)

    assert len(results) == 3
    assert all(r.status == "completed" for r in results)
    assert mock_account.send_payment.call_count == 3


@pytest.mark.asyncio
async def test_send_batch_with_failure(mock_account, payment_requests):
    """Test batch payment with some failures"""
    from moltpay_sdk.types import Chain

    # Mock with one failure
    mock_account.send_payment.side_effect = [
        PaymentResult(
            transaction_hash="0x1",
            status="completed",
            from_address="test-agent",
            to_address="agent-1",
            amount="10.5",
            currency=Currency.MPAY,
            chain=Chain.ETHEREUM,
        ),
        PaymentError("Payment failed"),
        PaymentResult(
            transaction_hash="0x3",
            status="completed",
            from_address="test-agent",
            to_address="agent-3",
            amount="15.75",
            currency=Currency.MPAY,
            chain=Chain.ETHEREUM,
        ),
    ]

    batch = BatchPayment(mock_account)
    results = await batch.send_batch(payment_requests, concurrency=2)

    assert len(results) == 3
    assert results[0].status == "completed"
    assert results[1].status == "failed"
    assert results[2].status == "completed"


@pytest.mark.asyncio
async def test_send_batch_with_retry(mock_account, payment_requests):
    """Test batch payment with retry logic"""
    from moltpay_sdk.types import Chain

    # All payments succeed
    mock_account.send_payment.return_value = PaymentResult(
        transaction_hash="0x123",
        status="completed",
        from_address="test-agent",
        to_address="recipient",
        amount="100",
        currency=Currency.MPAY,
        chain=Chain.ETHEREUM,
    )

    batch = BatchPayment(mock_account)
    result = await batch.send_batch_with_retry(
        payment_requests, max_retries=3, concurrency=2
    )

    assert result["total"] == 3
    assert result["success"] == 3
    assert result["failed"] == 0
    assert len(result["results"]) == 3


@pytest.mark.asyncio
async def test_send_batch_concurrency_limit(mock_account):
    """Test batch payment respects concurrency limit"""
    import asyncio
    from moltpay_sdk.types import Chain

    # Create many payments
    payments = [
        PaymentRequest(
            recipient=f"agent-{i}",
            amount="10",
            currency=Currency.MPAY,
        )
        for i in range(10)
    ]

    # Track concurrent calls
    concurrent_calls = 0
    max_concurrent = 0

    async def mock_send(payment):
        nonlocal concurrent_calls, max_concurrent
        concurrent_calls += 1
        max_concurrent = max(max_concurrent, concurrent_calls)
        await asyncio.sleep(0.01)  # Small delay
        concurrent_calls -= 1
        return PaymentResult(
            transaction_hash=f"0x{i}",
            status="completed",
            from_address="test-agent",
            to_address=payment.recipient,
            amount=payment.amount,
            currency=Currency.MPAY,
            chain=Chain.ETHEREUM,
        )

    mock_account.send_payment = mock_send

    batch = BatchPayment(mock_account)
    results = await batch.send_batch(payments, concurrency=3)

    # Should not exceed concurrency limit
    assert max_concurrent <= 3
    assert len(results) == 10
