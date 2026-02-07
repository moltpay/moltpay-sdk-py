"""
Type definitions for MoltPay SDK
"""

from enum import Enum
from typing import Optional, Dict, Any, TYPE_CHECKING
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pydantic import BaseModel, Field, field_validator, ConfigDict

if TYPE_CHECKING:
    from .account import AgentAccount


def _utc_now() -> datetime:
    """Get current UTC datetime"""
    return datetime.now(timezone.utc)


class Network(str, Enum):
    """Supported networks"""

    MAINNET = "mainnet"
    TESTNET = "testnet"
    LOCAL = "local"


class Chain(str, Enum):
    """Supported blockchains"""

    ETHEREUM = "ethereum"
    SOLANA = "solana"
    BASE = "base"
    POLYGON = "polygon"


class Currency(str, Enum):
    """Supported currencies"""

    MPAY = "MPAY"
    ETH = "ETH"
    SOL = "SOL"
    USDC = "USDC"
    USDT = "USDT"


class SDKConfig(BaseModel):
    """SDK configuration"""

    network: Network = Field(default=Network.TESTNET, description="Network to use")
    rpc_urls: Dict[str, str] = Field(
        default_factory=dict, description="RPC URLs for each chain"
    )
    api_url: Optional[str] = Field(default=None, description="MoltPay API URL")
    api_key: Optional[str] = Field(default=None, description="API key for authentication")
    api_secret: Optional[str] = Field(
        default=None, description="API secret for request signing"
    )
    timeout: int = Field(default=30, description="Request timeout in seconds")
    max_retries: int = Field(default=3, description="Maximum retry attempts")
    circuit_breaker_threshold: int = Field(
        default=5, description="Circuit breaker failure threshold"
    )
    rate_limit_capacity: int = Field(
        default=10, description="Rate limiter burst capacity"
    )
    rate_limit_refill_rate: float = Field(
        default=1.0, description="Rate limiter refill rate (tokens/sec)"
    )
    enable_websocket: bool = Field(default=False, description="Enable WebSocket support")
    log_level: str = Field(default="INFO", description="Logging level")


class Balance(BaseModel):
    """Account balance"""

    currency: Currency
    amount: str
    chain: Optional[Chain] = None
    last_updated: datetime = Field(default_factory=_utc_now)

    def to_decimal(self) -> Decimal:
        """Convert amount to Decimal for safe calculations"""
        return Decimal(self.amount)

    def __lt__(self, other: "Balance") -> bool:
        """Compare balances by amount"""
        if not isinstance(other, Balance):
            return NotImplemented
        return self.to_decimal() < other.to_decimal()

    def __le__(self, other: "Balance") -> bool:
        if not isinstance(other, Balance):
            return NotImplemented
        return self.to_decimal() <= other.to_decimal()


class PaymentRequest(BaseModel):
    """Payment request"""

    recipient: str = Field(..., description="Recipient agent ID or address", min_length=1)
    amount: str = Field(..., description="Amount to send")
    currency: Currency = Field(default=Currency.MPAY, description="Currency")
    chain: Optional[Chain] = Field(default=None, description="Chain to use")
    memo: Optional[str] = Field(default=None, description="Payment memo")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v: str) -> str:
        """Validate amount is a valid decimal string"""
        try:
            amount = Decimal(v)
            if amount <= 0:
                raise ValueError("Amount must be positive")
            # Check for reasonable precision (max 18 decimal places like most chains)
            # Exponent is negative for decimal places (e.g., -2 means 2 decimal places)
            if hasattr(amount, "as_tuple"):
                exp = amount.as_tuple().exponent
                if exp < -18:  # More than 18 decimal places
                    raise ValueError("Amount precision exceeds 18 decimal places")
        except InvalidOperation as e:
            raise ValueError(f"Invalid amount format: {v}") from e
        except ValueError:
            # Re-raise our custom errors
            raise
        return v

    @field_validator("recipient")
    @classmethod
    def validate_recipient(cls, v: str) -> str:
        """Validate recipient is not empty"""
        if not v or not v.strip():
            raise ValueError("Recipient cannot be empty")
        return v.strip()

    def amount_as_decimal(self) -> Decimal:
        """Convert amount to Decimal for safe calculations"""
        return Decimal(self.amount)


class PaymentResult(BaseModel):
    """Payment result"""

    transaction_hash: str
    status: str
    from_address: str
    to_address: str
    amount: str
    currency: Currency
    chain: Chain
    timestamp: datetime = Field(default_factory=_utc_now)
    block_number: Optional[int] = None
    gas_used: Optional[int] = None


class Transaction(BaseModel):
    """Transaction details"""

    hash: str
    from_address: str
    to_address: str
    amount: str
    currency: Currency
    chain: Chain
    status: str
    timestamp: datetime = Field(default_factory=_utc_now)
    block_number: Optional[int] = None
    gas_used: Optional[int] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class PolicyConfig(BaseModel):
    """Policy configuration"""

    daily_spending_limit: Optional[str] = Field(default=None, description="Daily spending limit")
    per_transaction_limit: Optional[str] = Field(default=None, description="Per-transaction limit")
    allowed_recipients: Optional[list[str]] = Field(default=None, description="Allowed recipients whitelist")
    blocked_recipients: Optional[list[str]] = Field(default=None, description="Blocked recipients blacklist")
    require_approval_above: Optional[str] = Field(default=None, description="Require approval for amounts above this")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional policy metadata")

    @field_validator("daily_spending_limit", "per_transaction_limit", "require_approval_above", mode="before")
    @classmethod
    def validate_limit(cls, v: Optional[str]) -> Optional[str]:
        """Validate limit amounts"""
        if v is not None:
            try:
                amount = Decimal(v)
                if amount <= 0:
                    raise ValueError("Limit must be positive")
            except ValueError as e:
                if "Limit must be positive" in str(e):
                    raise
                raise ValueError(f"Invalid limit format: {v}") from e
        return v

    def get_daily_limit_decimal(self) -> Optional[Decimal]:
        """Get daily limit as Decimal"""
        return Decimal(self.daily_spending_limit) if self.daily_spending_limit else None

    def get_per_transaction_limit_decimal(self) -> Optional[Decimal]:
        """Get per-transaction limit as Decimal"""
        return Decimal(self.per_transaction_limit) if self.per_transaction_limit else None

    def get_approval_threshold_decimal(self) -> Optional[Decimal]:
        """Get approval threshold as Decimal"""
        return Decimal(self.require_approval_above) if self.require_approval_above else None
