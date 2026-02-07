"""
MoltPay SDK main class
"""

import logging
from typing import Optional, Dict, Any, TYPE_CHECKING

from .types import SDKConfig, Network
from .errors import ConfigurationError
from .chains.base import ChainAdapter
from .chains.ethereum import EthereumAdapter
from .chains.solana import SolanaAdapter
from .api import ApiClient

if TYPE_CHECKING:
    from .account import AgentAccount
    from .stream import StreamManager

logger = logging.getLogger(__name__)


class MoltPaySDK:
    """
    Main SDK class for MoltPay protocol interactions.

    Features:
    - Multi-chain support (Ethereum, Solana, etc.)
    - Automatic retry with exponential backoff
    - Circuit breaker for resilience
    - Rate limiting
    - Async context manager support
    """

    def __init__(self, config: SDKConfig):
        """
        Initialize MoltPay SDK.

        Args:
            config: SDK configuration
        """
        if not config.network:
            raise ConfigurationError("Network is required")

        # Allow empty rpc_urls if API URL is provided
        if not config.rpc_urls and not config.api_url:
            raise ConfigurationError(
                "At least one RPC URL or API URL is required"
            )

        self.config = config
        self._chain_adapters: Dict[str, ChainAdapter] = {}

        # Setup logging
        logging.basicConfig(
            level=getattr(logging, config.log_level.upper()),
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        )

        # Initialize API client if API URL provided
        self._api_client: Optional[ApiClient] = None
        if config.api_url:
            self._api_client = ApiClient(
                base_url=config.api_url,
                timeout=config.timeout,
                max_retries=config.max_retries,
                circuit_breaker_threshold=config.circuit_breaker_threshold,
                rate_limit_capacity=config.rate_limit_capacity,
                rate_limit_refill_rate=config.rate_limit_refill_rate,
                api_key=config.api_key,
                api_secret=config.api_secret,
            )
            logger.info(f"API client initialized for {config.api_url}")

        # Initialize chain adapters
        self._initialize_chain_adapters()

    def _initialize_chain_adapters(self) -> None:
        """Initialize chain adapters based on RPC URLs"""
        if "ethereum" in self.config.rpc_urls:
            self._chain_adapters["ethereum"] = EthereumAdapter(
                rpc_url=self.config.rpc_urls["ethereum"],
                network=self.config.network,
            )

        if "solana" in self.config.rpc_urls:
            self._chain_adapters["solana"] = SolanaAdapter(
                rpc_url=self.config.rpc_urls["solana"],
                network=self.config.network,
            )

    async def create_agent_account(
        self, agent_id: str, policy_config: Optional[dict] = None
    ) -> "AgentAccount":
        """
        Create a new agent account.

        Args:
            agent_id: Unique agent identifier
            policy_config: Optional policy configuration

        Returns:
            AgentAccount instance
        """
        from .account import AgentAccount

        account = AgentAccount(
            agent_id=agent_id,
            sdk=self,
            policy_config=policy_config,
        )

        await account.initialize()
        return account

    async def get_agent_account(self, agent_id: str) -> "AgentAccount":
        """
        Get existing agent account.

        Args:
            agent_id: Agent identifier

        Returns:
            AgentAccount instance
        """
        from .account import AgentAccount

        account = AgentAccount(agent_id=agent_id, sdk=self)
        await account.load()
        return account

    def get_chain_adapter(self, chain: str) -> ChainAdapter:
        """
        Get chain adapter for a specific chain.

        Args:
            chain: Chain name (ethereum, solana, etc.)

        Returns:
            ChainAdapter instance

        Raises:
            ConfigurationError: If chain adapter not found
        """
        if chain not in self._chain_adapters:
            raise ConfigurationError(f"Chain adapter for '{chain}' not configured")

        return self._chain_adapters[chain]

    @property
    def network(self) -> Network:
        """Get current network"""
        return self.config.network

    @property
    def api_client(self) -> Optional[ApiClient]:
        """Get API client if configured"""
        return self._api_client

    def get_stream_manager(self) -> "StreamManager":
        """Get stream manager instance"""
        from .stream import StreamManager

        return StreamManager(self)

    async def close(self) -> None:
        """
        Close SDK and cleanup resources.

        This should be called when done using the SDK to properly
        close HTTP connections and cleanup resources.
        """
        if self._api_client:
            await self._api_client.close()
            logger.info("SDK closed successfully")

    async def __aenter__(self):
        """Async context manager entry"""
        return self

    async def __aexit__(self, *args):
        """Async context manager exit"""
        await self.close()

    def get_health_status(self) -> Dict[str, Any]:
        """
        Get SDK health status including circuit breaker and rate limiter state.

        Returns:
            Dictionary with health status information
        """
        status = {
            "network": self.config.network.value if hasattr(self.config.network, "value") else str(self.config.network),
            "api_client_initialized": self._api_client is not None,
            "chain_adapters": list(self._chain_adapters.keys()),
        }

        if self._api_client:
            status["circuit_breaker"] = {
                "state": self._api_client.circuit_breaker_state,
                "failures": self._api_client.circuit_breaker_failures,
            }
            status["rate_limiter"] = {
                "available_tokens": self._api_client.available_rate_limit_tokens,
            }

        return status
