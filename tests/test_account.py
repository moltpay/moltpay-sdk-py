"""
Tests for AgentAccount
"""

import pytest
from unittest.mock import AsyncMock, Mock, patch
from moltpay_sdk import (
    MoltPaySDK,
    SDKConfig,
    Network,
    Currency,
    PaymentRequest,
    InsufficientBalanceError,
    PolicyViolationError,
)
from moltpay_sdk.types import Balance


@pytest.fixture
def mock_api_client():
    """Create mock API client"""
    client = Mock()
    client.create_account = AsyncMock(return_value={"balances": {"MPAY": "1000"}})
    client.get_account = AsyncMock(return_value={"balances": {"MPAY": "500"}})
    client.send_payment = AsyncMock(
        return_value={
            "transaction_hash": "0x123",
            "status": "completed",
        }
    )
    return client


@pytest.mark.asyncio
async def test_account_creation(mock_api_client):
    """Test account creation"""
    config = SDKConfig(
        network=Network.TESTNET,
        api_url="https://api.test.moltpay.app",
    )

    with patch.object(MoltPaySDK, "__init__", lambda self, config: None):
        sdk = MoltPaySDK.__new__(MoltPaySDK)
        sdk.config = config
        sdk._api_client = mock_api_client
        sdk._chain_adapters = {}
        sdk.logger = Mock()

        from moltpay_sdk.account import AgentAccount

        account = AgentAccount(
            agent_id="test-agent-123",
            sdk=sdk,
        )
        await account.initialize()

        assert account.get_agent_id() == "test-agent-123"
        assert account.is_initialized()


@pytest.mark.asyncio
async def test_insufficient_balance(mock_api_client):
    """Test insufficient balance error"""
    config = SDKConfig(
        network=Network.TESTNET,
        api_url="https://api.test.moltpay.app",
    )

    with patch.object(MoltPaySDK, "__init__", lambda self, config: None):
        sdk = MoltPaySDK.__new__(MoltPaySDK)
        sdk.config = config
        sdk._api_client = mock_api_client
        sdk._chain_adapters = {}
        sdk.logger = Mock()

        from moltpay_sdk.account import AgentAccount

        account = AgentAccount(
            agent_id="test-agent-123",
            sdk=sdk,
        )
        # Initialize with balance
        await account.initialize()
        account._balances["MPAY:default"] = Balance(
            currency=Currency.MPAY, amount="1000"
        )

        request = PaymentRequest(
            recipient="agent-456",
            amount="2000",  # More than balance
            currency=Currency.MPAY,
        )

        with pytest.raises(InsufficientBalanceError):
            await account.send_payment(request)


@pytest.mark.asyncio
async def test_policy_violation(mock_api_client):
    """Test policy violation"""
    config = SDKConfig(
        network=Network.TESTNET,
        api_url="https://api.test.moltpay.app",
    )

    with patch.object(MoltPaySDK, "__init__", lambda self, config: None):
        sdk = MoltPaySDK.__new__(MoltPaySDK)
        sdk.config = config
        sdk._api_client = mock_api_client
        sdk._chain_adapters = {}
        sdk.logger = Mock()

        from moltpay_sdk.account import AgentAccount

        account = AgentAccount(
            agent_id="test-agent-123",
            sdk=sdk,
            policy_config={
                "per_transaction_limit": "100",
                "allowed_recipients": ["agent-456"],
            },
        )
        await account.initialize()

        # Set balance
        account._balances["MPAY:default"] = Balance(
            currency=Currency.MPAY, amount="1000"
        )

        # Test transaction limit violation
        request = PaymentRequest(
            recipient="agent-456",
            amount="200",  # Exceeds limit
            currency=Currency.MPAY,
        )

        with pytest.raises(PolicyViolationError):
            await account.send_payment(request)


@pytest.mark.asyncio
async def test_get_balance(mock_api_client):
    """Test getting account balance"""
    config = SDKConfig(
        network=Network.TESTNET,
        api_url="https://api.test.moltpay.app",
    )

    with patch.object(MoltPaySDK, "__init__", lambda self, config: None):
        sdk = MoltPaySDK.__new__(MoltPaySDK)
        sdk.config = config
        sdk._api_client = mock_api_client
        sdk._chain_adapters = {}
        sdk.logger = Mock()

        from moltpay_sdk.account import AgentAccount

        account = AgentAccount(
            agent_id="test-agent-123",
            sdk=sdk,
        )
        await account.initialize()

        balance = await account.get_balance(Currency.MPAY)
        assert balance.currency == Currency.MPAY
        assert balance.amount == "1000"
