"""
Agent Account management
"""

import asyncio
import logging
from typing import Optional, Dict, List, TYPE_CHECKING
from datetime import datetime
from decimal import Decimal, InvalidOperation

from .types import (
    Balance,
    PaymentRequest,
    PaymentResult,
    Currency,
    Chain,
    PolicyConfig,
)
from .errors import (
    PaymentError,
    InsufficientBalanceError,
    PolicyViolationError,
    NetworkError,
)

if TYPE_CHECKING:
    from .sdk import MoltPaySDK


class AgentAccount:
    """
    Represents an agent account with balance management and payment capabilities.
    """

    def __init__(
        self,
        agent_id: str,
        sdk: "MoltPaySDK",
        policy_config: Optional[dict] = None,
    ):
        """
        Initialize agent account.

        Args:
            agent_id: Unique agent identifier
            sdk: MoltPaySDK instance
            policy_config: Optional policy configuration
        """
        self.agent_id = agent_id
        self.sdk = sdk
        self.policy_config = PolicyConfig(**policy_config) if policy_config else None
        self._balances: Dict[str, Balance] = {}
        self._initialized = False
        self._lock = asyncio.Lock()
        self.logger = logging.getLogger(__name__)

    async def initialize(self) -> None:
        """Initialize account (create on-chain if needed)"""
        async with self._lock:
            if self._initialized:
                return

            # Use API client if available
            if self.sdk.api_client:
                try:
                    result = await self.sdk.api_client.create_account(self.agent_id, "0")
                    # Update balances from API response
                    if "balances" in result:
                        for currency_str, amount in result["balances"].items():
                            try:
                                currency = Currency(currency_str)
                                key = f"{currency.value}:default"
                                self._balances[key] = Balance(
                                    currency=currency, amount=str(amount)
                                )
                            except ValueError:
                                continue
                except Exception:
                    # If API fails, continue with local initialization
                    pass

            self._initialized = True

    async def load(self) -> None:
        """Load account data from storage"""
        async with self._lock:
            if self._initialized:
                return

            # Use API client if available
            if self.sdk.api_client:
                try:
                    result = await self.sdk.api_client.get_account(self.agent_id)
                    # Update balances from API response
                    if "balances" in result:
                        for currency_str, amount in result["balances"].items():
                            try:
                                currency = Currency(currency_str)
                                key = f"{currency.value}:default"
                                self._balances[key] = Balance(
                                    currency=currency, amount=str(amount)
                                )
                            except ValueError:
                                continue
                except Exception:
                    # If API fails, continue with local initialization
                    pass

            self._initialized = True

    async def get_balance(
        self, currency: Currency, chain: Optional[Chain] = None
    ) -> Balance:
        """
        Get account balance for a currency and chain.

        Args:
            currency: Currency to query
            chain: Optional chain to query

        Returns:
            Balance object
        """
        key = f"{currency.value}:{chain.value if chain else 'default'}"
        return self._balances.get(key, Balance(currency=currency, amount="0", chain=chain))

    async def get_balances(self) -> List[Balance]:
        """
        Get all account balances.

        Returns:
            List of Balance objects
        """
        return list(self._balances.values())

    async def send_payment(self, request: PaymentRequest) -> PaymentResult:
        """
        Send a payment.

        Args:
            request: Payment request

        Returns:
            PaymentResult with transaction details

        Raises:
            InsufficientBalanceError: If balance is insufficient
            PolicyViolationError: If payment violates policy
            PaymentError: If payment fails
        """
        async with self._lock:
            # Validate policy
            if self.policy_config:
                await self._validate_policy(request)

            # Check balance using Decimal for precision
            balance = await self.get_balance(request.currency, request.chain)
            try:
                amount_decimal = request.amount_as_decimal()
                balance_decimal = balance.to_decimal()
            except (InvalidOperation, ValueError) as e:
                raise PaymentError(f"Invalid amount format: {e}") from e

            if balance_decimal < amount_decimal:
                raise InsufficientBalanceError(
                    f"Insufficient balance: have {balance.amount}, need {request.amount}"
                )

            # Determine chain
            chain = request.chain or Chain.ETHEREUM
            chain_adapter = self.sdk.get_chain_adapter(chain.value)

            try:
                # Try API first if available
                if self.sdk.api_client:
                    try:
                        api_result = await self.sdk.api_client.send_payment({
                            "from": self.agent_id,
                            "to": request.recipient,
                            "amount": request.amount,
                            "currency": request.currency.value,
                            "chain": chain.value if chain else None,
                            "memo": request.memo,
                        })

                        # Update balance using Decimal
                        new_balance = balance_decimal - amount_decimal
                        key = f"{request.currency.value}:{chain.value if chain else 'default'}"
                        self._balances[key] = Balance(
                            currency=request.currency,
                            amount=str(new_balance),
                            chain=chain,
                        )

                        return PaymentResult(
                            transaction_hash=api_result.get("transaction_hash", ""),
                            status=api_result.get("status", "pending"),
                            from_address=self.agent_id,
                            to_address=request.recipient,
                            amount=request.amount,
                            currency=request.currency,
                            chain=chain,
                        )
                    except Exception as api_error:
                        # Fall back to chain adapter if API fails
                        self.logger.warning(f"API payment failed, using chain adapter: {api_error}")

                # Fallback to chain adapter
                result = await chain_adapter.send_transaction(
                    from_address=self.agent_id,
                    to_address=request.recipient,
                    amount=request.amount,
                    currency=request.currency,
                )

                # Update balance using Decimal
                new_balance = balance_decimal - amount_decimal
                key = f"{request.currency.value}:{chain.value if chain else 'default'}"
                self._balances[key] = Balance(
                    currency=request.currency,
                    amount=str(new_balance),
                    chain=chain,
                )

                return PaymentResult(
                    transaction_hash=result["tx_hash"],
                    status="completed",
                    from_address=self.agent_id,
                    to_address=request.recipient,
                    amount=request.amount,
                    currency=request.currency,
                    chain=chain,
                )

            except Exception as e:
                raise PaymentError(f"Payment failed: {str(e)}") from e

    async def _validate_policy(self, request: PaymentRequest) -> None:
        """Validate payment against policy"""
        if not self.policy_config:
            return

        # Check per-transaction limit using Decimal
        if self.policy_config.per_transaction_limit:
            limit = self.policy_config.get_per_transaction_limit_decimal()
            amount = request.amount_as_decimal()
            if amount > limit:
                raise PolicyViolationError(
                    f"Transaction amount {amount} exceeds limit {limit}",
                    {"rule": "per_transaction_limit", "limit": str(limit), "amount": str(amount)},
                )

        # Check recipient whitelist/blacklist
        if self.policy_config.allowed_recipients:
            if request.recipient not in self.policy_config.allowed_recipients:
                raise PolicyViolationError(
                    f"Recipient {request.recipient} not in whitelist",
                    {"rule": "recipient_whitelist", "recipient": request.recipient},
                )

        if self.policy_config.blocked_recipients:
            if request.recipient in self.policy_config.blocked_recipients:
                raise PolicyViolationError(
                    f"Recipient {request.recipient} is blocked",
                    {"rule": "recipient_blacklist", "recipient": request.recipient},
                )

    def get_agent_id(self) -> str:
        """Get agent ID"""
        return self.agent_id

    def is_initialized(self) -> bool:
        """Check if account is initialized"""
        return self._initialized
