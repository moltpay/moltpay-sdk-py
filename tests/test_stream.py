"""
Tests for payment streaming functionality
"""

import pytest
from unittest.mock import AsyncMock, Mock, patch
import asyncio
from decimal import Decimal

from moltpay_sdk.stream import PaymentStream, StreamManager
from moltpay_sdk.types import Currency
from moltpay_sdk.errors import PaymentError


@pytest.fixture
def mock_sdk():
    """Create mock SDK fixture"""
    sdk = Mock()
    sdk.get_agent_account = AsyncMock()
    return sdk


@pytest.fixture
def payment_stream(mock_sdk):
    """Create payment stream fixture"""
    return PaymentStream(
        stream_id="test-stream",
        from_agent="agent-1",
        to_agent="agent-2",
        amount="100",
        currency=Currency.MPAY,
        duration=10,
        interval=1,
        sdk=mock_sdk,
    )


@pytest.mark.asyncio
async def test_payment_stream_init(payment_stream):
    """Test payment stream initialization"""
    assert payment_stream.stream_id == "test-stream"
    assert payment_stream.from_agent == "agent-1"
    assert payment_stream.to_agent == "agent-2"
    assert payment_stream.amount == "100"
    assert payment_stream.currency == Currency.MPAY
    assert payment_stream.status == "pending"


@pytest.mark.asyncio
async def test_payment_stream_get_status(payment_stream):
    """Test getting stream status"""
    status = payment_stream.get_status()

    assert status["stream_id"] == "test-stream"
    assert status["status"] == "pending"
    assert status["from"] == "agent-1"
    assert status["to"] == "agent-2"
    assert status["amount"] == "100"
    assert status["currency"] == "MPAY"


@pytest.mark.asyncio
async def test_stream_manager_init(mock_sdk):
    """Test stream manager initialization"""
    manager = StreamManager(mock_sdk)
    assert manager.sdk == mock_sdk
    assert manager._streams == {}


@pytest.mark.asyncio
async def test_stream_manager_create_stream(mock_sdk):
    """Test creating a stream through manager"""
    # Mock account and payment
    mock_account = Mock()
    mock_account.send_payment = AsyncMock()
    mock_sdk.get_agent_account.return_value = mock_account

    manager = StreamManager(mock_sdk)

    # Create stream (will run in background)
    stream = await manager.create_stream(
        from_agent="agent-1",
        to_agent="agent-2",
        amount="100",
        currency=Currency.MPAY,
        duration=1,
        interval=1,
    )

    assert stream.stream_id.startswith("stream_")
    assert stream.from_agent == "agent-1"
    assert stream.to_agent == "agent-2"
    assert stream.status == "active"

    # Wait a bit for stream to complete
    await asyncio.sleep(0.2)

    # Cancel stream to clean up
    await stream.cancel()


@pytest.mark.asyncio
async def test_payment_stream_cancel(payment_stream):
    """Test cancelling a payment stream"""
    await payment_stream.start()
    assert payment_stream.status == "active"

    await payment_stream.cancel()
    assert payment_stream.status == "cancelled"


@pytest.mark.asyncio
async def test_payment_stream_cancel_twice(payment_stream):
    """Test cancelling an already cancelled stream"""
    await payment_stream.start()
    await payment_stream.cancel()
    assert payment_stream.status == "cancelled"

    # Second cancel should be safe
    await payment_stream.cancel()
    assert payment_stream.status == "cancelled"


@pytest.mark.asyncio
async def test_payment_stream_start_not_pending(payment_stream):
    """Test starting a stream that's not in pending state"""
    await payment_stream.start()
    assert payment_stream.status == "active"

    # Trying to start again should raise error
    with pytest.raises(PaymentError):
        await payment_stream.start()


@pytest.mark.asyncio
async def test_stream_manager_get_stream(mock_sdk):
    """Test getting a stream by ID"""
    manager = StreamManager(mock_sdk)

    # Create a mock stream
    stream = PaymentStream(
        stream_id="test-stream",
        from_agent="agent-1",
        to_agent="agent-2",
        amount="100",
        currency=Currency.MPAY,
        duration=10,
        interval=1,
        sdk=mock_sdk,
    )
    manager._streams["test-stream"] = stream

    # Get stream
    retrieved = await manager.get_stream("test-stream")
    assert retrieved is not None
    assert retrieved.stream_id == "test-stream"

    # Get non-existent stream
    not_found = await manager.get_stream("non-existent")
    assert not_found is None


@pytest.mark.asyncio
async def test_stream_manager_list_streams(mock_sdk):
    """Test listing all streams"""
    manager = StreamManager(mock_sdk)

    # Add mock streams
    stream1 = PaymentStream(
        stream_id="stream-1",
        from_agent="agent-1",
        to_agent="agent-2",
        amount="100",
        currency=Currency.MPAY,
        duration=10,
        interval=1,
        sdk=mock_sdk,
    )
    stream2 = PaymentStream(
        stream_id="stream-2",
        from_agent="agent-2",
        to_agent="agent-3",
        amount="200",
        currency=Currency.MPAY,
        duration=10,
        interval=1,
        sdk=mock_sdk,
    )
    manager._streams["stream-1"] = stream1
    manager._streams["stream-2"] = stream2

    # List all streams
    all_streams = await manager.list_streams()
    assert len(all_streams) == 2

    # List streams for specific agent
    agent1_streams = await manager.list_streams("agent-1")
    assert len(agent1_streams) == 1
    assert agent1_streams[0].from_agent == "agent-1"


@pytest.mark.asyncio
async def test_stream_manager_cancel_stream(mock_sdk):
    """Test cancelling a stream through manager"""
    manager = StreamManager(mock_sdk)

    # Create a mock stream
    stream = PaymentStream(
        stream_id="test-stream",
        from_agent="agent-1",
        to_agent="agent-2",
        amount="100",
        currency=Currency.MPAY,
        duration=10,
        interval=1,
        sdk=mock_sdk,
    )
    stream.status = "active"
    manager._streams["test-stream"] = stream

    # Cancel through manager
    await manager.cancel_stream("test-stream")
    assert stream.status == "cancelled"
