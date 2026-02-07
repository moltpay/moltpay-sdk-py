"""
Base chain adapter interface
"""

from abc import ABC, abstractmethod
from typing import Dict, Any
from ..types import Currency, Network


class ChainAdapter(ABC):
    """Base class for chain adapters"""

    def __init__(self, rpc_url: str, network: Network):
        """
        Initialize chain adapter.

        Args:
            rpc_url: RPC endpoint URL
            network: Network (mainnet, testnet, local)
        """
        self.rpc_url = rpc_url
        self.network = network

    @abstractmethod
    async def send_transaction(
        self,
        from_address: str,
        to_address: str,
        amount: str,
        currency: Currency,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Send a transaction.

        Args:
            from_address: Sender address
            to_address: Recipient address
            amount: Amount to send
            currency: Currency
            **kwargs: Additional parameters

        Returns:
            Transaction result with tx_hash
        """
        pass

    @abstractmethod
    async def get_balance(self, address: str, currency: Currency) -> str:
        """
        Get balance for an address.

        Args:
            address: Address to query
            currency: Currency

        Returns:
            Balance as string
        """
        pass

    @abstractmethod
    async def estimate_gas(
        self, from_address: str, to_address: str, amount: str
    ) -> int:
        """
        Estimate gas for a transaction.

        Args:
            from_address: Sender address
            to_address: Recipient address
            amount: Amount to send

        Returns:
            Estimated gas
        """
        pass

    @abstractmethod
    async def wait_for_confirmation(self, tx_hash: str, timeout: int = 60) -> Dict[str, Any]:
        """
        Wait for transaction confirmation.

        Args:
            tx_hash: Transaction hash
            timeout: Timeout in seconds

        Returns:
            Transaction receipt
        """
        pass
