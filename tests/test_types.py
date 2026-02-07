"""
Tests for type definitions and validation
"""

import pytest
from decimal import Decimal
from datetime import datetime, timezone

from moltpay_sdk.types import (
    Network,
    Chain,
    Currency,
    SDKConfig,
    Balance,
    PaymentRequest,
    PaymentResult,
    Transaction,
    PolicyConfig,
)
from moltpay_sdk.errors import PaymentError


def test_network_enum():
    """Test Network enum values"""
    assert Network.MAINNET == "mainnet"
    assert Network.TESTNET == "testnet"
    assert Network.LOCAL == "local"


def test_chain_enum():
    """Test Chain enum values"""
    assert Chain.ETHEREUM == "ethereum"
    assert Chain.SOLANA == "solana"
    assert Chain.BASE == "base"
    assert Chain.POLYGON == "polygon"


def test_currency_enum():
    """Test Currency enum values"""
    assert Currency.MPAY == "MPAY"
    assert Currency.ETH == "ETH"
    assert Currency.SOL == "SOL"
    assert Currency.USDC == "USDC"
    assert Currency.USDT == "USDT"


def test_sdk_config_defaults():
    """Test SDKConfig default values"""
    config = SDKConfig()

    assert config.network == Network.TESTNET
    assert config.rpc_urls == {}
    assert config.api_url is None
    assert config.timeout == 30
    assert config.max_retries == 3


def test_sdk_config_full():
    """Test SDKConfig with all values"""
    config = SDKConfig(
        network=Network.MAINNET,
        rpc_urls={"ethereum": "https://eth.llamarpc.com"},
        api_url="https://api.moltpay.app",
        api_key="test-key",
        timeout=60,
        max_retries=5,
    )

    assert config.network == Network.MAINNET
    assert config.rpc_urls["ethereum"] == "https://eth.llamarpc.com"
    assert config.api_url == "https://api.moltpay.app"
    assert config.api_key == "test-key"
    assert config.timeout == 60
    assert config.max_retries == 5


def test_balance_creation():
    """Test Balance creation"""
    balance = Balance(
        currency=Currency.MPAY,
        amount="100.50",
        chain=Chain.ETHEREUM,
    )

    assert balance.currency == Currency.MPAY
    assert balance.amount == "100.50"
    assert balance.chain == Chain.ETHEREUM
    assert isinstance(balance.last_updated, datetime)


def test_balance_to_decimal():
    """Test Balance to_decimal conversion"""
    balance = Balance(currency=Currency.MPAY, amount="100.50")
    decimal_amount = balance.to_decimal()

    assert isinstance(decimal_amount, Decimal)
    assert decimal_amount == Decimal("100.50")


def test_balance_comparison():
    """Test Balance comparison operators"""
    balance1 = Balance(currency=Currency.MPAY, amount="100")
    balance2 = Balance(currency=Currency.MPAY, amount="200")

    assert balance1 < balance2
    assert balance1 <= balance2
    assert balance2 > balance1
    assert balance2 >= balance1


def test_payment_request_validation():
    """Test PaymentRequest validation"""
    # Valid request
    request = PaymentRequest(
        recipient="agent-2",
        amount="100",
        currency=Currency.MPAY,
    )

    assert request.recipient == "agent-2"
    assert request.amount == "100"


def test_payment_request_invalid_amount():
    """Test PaymentRequest with invalid amount"""
    from decimal import InvalidOperation
    from pydantic import ValidationError

    with pytest.raises((ValueError, ValidationError)):
        PaymentRequest(
            recipient="agent-2",
            amount="invalid",
            currency=Currency.MPAY,
        )


def test_payment_request_negative_amount():
    """Test PaymentRequest with negative amount"""
    with pytest.raises(ValueError) as exc_info:
        PaymentRequest(
            recipient="agent-2",
            amount="-10",
            currency=Currency.MPAY,
        )

    assert "positive" in str(exc_info.value).lower()


def test_payment_request_zero_amount():
    """Test PaymentRequest with zero amount"""
    with pytest.raises(ValueError) as exc_info:
        PaymentRequest(
            recipient="agent-2",
            amount="0",
            currency=Currency.MPAY,
        )

    assert "positive" in str(exc_info.value).lower()


def test_payment_request_too_much_precision():
    """Test PaymentRequest with too much precision"""
    from pydantic import ValidationError

    # More than 18 decimal places (19 here)
    with pytest.raises((ValueError, ValidationError)):
        PaymentRequest(
            recipient="agent-2",
            amount="10.1234567890123456789",  # 19 decimal places
            currency=Currency.MPAY,
        )


def test_payment_request_empty_recipient():
    """Test PaymentRequest with empty recipient"""
    with pytest.raises(ValueError) as exc_info:
        PaymentRequest(
            recipient="   ",
            amount="100",
            currency=Currency.MPAY,
        )

    assert "empty" in str(exc_info.value).lower() or "cannot be empty" in str(
        exc_info.value
    )


def test_payment_request_strip_recipient():
    """Test PaymentRequest strips whitespace from recipient"""
    request = PaymentRequest(
        recipient="  agent-2  ",
        amount="100",
        currency=Currency.MPAY,
    )

    assert request.recipient == "agent-2"


def test_payment_request_amount_as_decimal():
    """Test PaymentRequest amount_as_decimal conversion"""
    request = PaymentRequest(
        recipient="agent-2",
        amount="100.50",
        currency=Currency.MPAY,
    )

    decimal_amount = request.amount_as_decimal()
    assert isinstance(decimal_amount, Decimal)
    assert decimal_amount == Decimal("100.50")


def test_payment_result_creation():
    """Test PaymentResult creation"""
    result = PaymentResult(
        transaction_hash="0x123",
        status="completed",
        from_address="agent-1",
        to_address="agent-2",
        amount="100",
        currency=Currency.MPAY,
        chain=Chain.ETHEREUM,
    )

    assert result.transaction_hash == "0x123"
    assert result.status == "completed"
    assert result.from_address == "agent-1"
    assert result.to_address == "agent-2"
    assert result.amount == "100"


def test_transaction_creation():
    """Test Transaction creation"""
    tx = Transaction(
        hash="0x456",
        from_address="agent-1",
        to_address="agent-2",
        amount="50",
        currency=Currency.ETH,
        chain=Chain.ETHEREUM,
        status="pending",
    )

    assert tx.hash == "0x456"
    assert tx.status == "pending"


def test_policy_config_validation():
    """Test PolicyConfig validation"""
    # Valid policy
    policy = PolicyConfig(
        per_transaction_limit="1000",
        allowed_recipients=["agent-2", "agent-3"],
        blocked_recipients=["agent-bad"],
    )

    assert policy.per_transaction_limit == "1000"
    assert "agent-2" in policy.allowed_recipients
    assert "agent-bad" in policy.blocked_recipients


def test_policy_config_invalid_limit():
    """Test PolicyConfig with invalid limit"""
    from decimal import InvalidOperation
    from pydantic import ValidationError

    # Pydantic may raise ValueError or ValidationError
    with pytest.raises((ValueError, ValidationError, InvalidOperation)):
        PolicyConfig(daily_spending_limit="invalid")


def test_policy_config_negative_limit():
    """Test PolicyConfig with negative limit"""
    with pytest.raises(ValueError):
        PolicyConfig(per_transaction_limit="-100")


def test_policy_config_get_methods():
    """Test PolicyConfig decimal conversion methods"""
    policy = PolicyConfig(
        daily_spending_limit="5000",
        per_transaction_limit="1000",
        require_approval_above="2500",
    )

    assert policy.get_daily_limit_decimal() == Decimal("5000")
    assert policy.get_per_transaction_limit_decimal() == Decimal("1000")
    assert policy.get_approval_threshold_decimal() == Decimal("2500")


def test_policy_config_get_methods_none():
    """Test PolicyConfig get methods return None when not set"""
    policy = PolicyConfig()

    assert policy.get_daily_limit_decimal() is None
    assert policy.get_per_transaction_limit_decimal() is None
    assert policy.get_approval_threshold_decimal() is None
