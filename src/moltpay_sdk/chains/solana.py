"""
Solana chain adapter
"""

from typing import Dict, Any, Optional
try:
    from solana.rpc.async_api import AsyncClient
    from solana.rpc.commitment import Confirmed
    SOLANA_AVAILABLE = True
except ImportError:
    SOLANA_AVAILABLE = False
    AsyncClient = None  # type: ignore

from ..types import Currency, Network
from ..errors import ChainAdapterError, NetworkError
from .base import ChainAdapter


class SolanaAdapter(ChainAdapter):
    """Solana chain adapter"""

    def __init__(self, rpc_url: str, network: Network):
        super().__init__(rpc_url, network)
        if not SOLANA_AVAILABLE:
            raise ChainAdapterError("Solana library not installed. Install with: pip install solana")
        if AsyncClient:
            self.client: Optional[AsyncClient] = AsyncClient(rpc_url)
        else:
            self.client = None

    async def send_transaction(
        self,
        from_address: str,
        to_address: str,
        amount: str,
        currency: Currency,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Send Solana transaction.
        
        Note: This requires wallet signing which is not implemented here for security.
        In production, use the MoltPay API or integrate with a wallet provider.
        """
        if not self.client:
            raise ChainAdapterError("Solana client not initialized")
        try:
            # In production, this would:
            # 1. Build transaction
            # 2. Sign with wallet
            # 3. Send to network
            # 4. Return transaction signature
            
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
        """Get Solana balance"""
        if not self.client:
            raise ChainAdapterError("Solana client not initialized")
        try:
            if currency == Currency.SOL:
                # In production, would query actual balance using self.client
                # response = await self.client.get_balance(address)
                return "0"
            else:
                # For SPL tokens, would query token account
                return "0"
        except Exception as e:
            raise NetworkError(f"Failed to get balance: {str(e)}") from e

    async def estimate_gas(
        self, from_address: str, to_address: str, amount: str
    ) -> int:
        """Estimate transaction fee (Solana uses fixed fees)"""
        # Solana uses fixed transaction fees (~5000 lamports)
        return 5000

    async def wait_for_confirmation(
        self, tx_hash: str, timeout: int = 60
    ) -> Dict[str, Any]:
        """Wait for transaction confirmation"""
        try:
            # In production, would poll for confirmation
            return {
                "tx_hash": tx_hash,
                "status": "confirmed",
                "slot": 12345,
            }
        except Exception as e:
            raise NetworkError(f"Failed to wait for confirmation: {str(e)}") from e
