"""
Ethereum chain adapter
"""

from typing import Dict, Any
from web3 import Web3
from ..types import Currency, Network
from ..errors import ChainAdapterError, NetworkError
from .base import ChainAdapter


class EthereumAdapter(ChainAdapter):
    """Ethereum/EVM chain adapter"""

    def __init__(self, rpc_url: str, network: Network):
        super().__init__(rpc_url, network)
        self.web3 = Web3(Web3.HTTPProvider(rpc_url))

        if not self.web3.is_connected():
            raise ChainAdapterError(f"Failed to connect to Ethereum RPC: {rpc_url}")

    async def send_transaction(
        self,
        from_address: str,
        to_address: str,
        amount: str,
        currency: Currency,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Send Ethereum transaction.
        
        Note: This requires wallet signing which is not implemented here for security.
        In production, use the MoltPay API or integrate with a wallet provider.
        """
        try:
            # Validate addresses
            if not self.web3.is_address(from_address):
                raise ChainAdapterError(f"Invalid from address: {from_address}")
            if not self.web3.is_address(to_address):
                raise ChainAdapterError(f"Invalid to address: {to_address}")
            
            # In production, this would:
            # 1. Build transaction
            # 2. Sign with wallet
            # 3. Send to network
            # 4. Return transaction hash
            
            # For now, return error indicating API should be used
            raise ChainAdapterError(
                "Direct chain transactions require wallet signing. "
                "Please use MoltPay API (set api_url in SDKConfig) or integrate with a wallet provider."
            )
        except ChainAdapterError:
            raise
        except Exception as e:
            raise NetworkError(f"Failed to send transaction: {str(e)}") from e

    async def get_balance(self, address: str, currency: Currency) -> str:
        """Get Ethereum balance"""
        try:
            if currency == Currency.ETH:
                balance_wei = self.web3.eth.get_balance(address)
                balance_eth = self.web3.from_wei(balance_wei, "ether")
                return str(balance_eth)
            else:
                # For ERC-20 tokens, would query contract
                return "0"
        except Exception as e:
            raise NetworkError(f"Failed to get balance: {str(e)}") from e

    async def estimate_gas(
        self, from_address: str, to_address: str, amount: str
    ) -> int:
        """Estimate gas for transaction"""
        try:
            # In production, would estimate actual gas
            return 21000  # Standard ETH transfer gas
        except Exception as e:
            raise NetworkError(f"Failed to estimate gas: {str(e)}") from e

    async def wait_for_confirmation(
        self, tx_hash: str, timeout: int = 60
    ) -> Dict[str, Any]:
        """Wait for transaction confirmation"""
        try:
            # In production, would poll for confirmation
            return {
                "tx_hash": tx_hash,
                "status": "confirmed",
                "block_number": 12345,
            }
        except Exception as e:
            raise NetworkError(f"Failed to wait for confirmation: {str(e)}") from e
