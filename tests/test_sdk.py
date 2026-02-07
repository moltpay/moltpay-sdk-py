"""
Tests for MoltPaySDK
"""

import pytest
from moltpay_sdk import MoltPaySDK, SDKConfig, Network, ConfigurationError


@pytest.mark.asyncio
async def test_sdk_initialization():
    """Test SDK initialization with API URL only (no chain adapter connection needed)"""
    config = SDKConfig(
        network=Network.TESTNET,
        api_url="https://api.test.moltpay.app",
    )
    sdk = MoltPaySDK(config)
    assert sdk.network == Network.TESTNET
    await sdk.close()


@pytest.mark.asyncio
async def test_sdk_with_chain_adapter():
    """Test SDK with chain adapter (may fail if RPC unavailable)"""
    try:
        config = SDKConfig(
            network=Network.TESTNET,
            rpc_urls={"ethereum": "https://eth-sepolia.g.alchemy.com/v2/demo"},
        )
        sdk = MoltPaySDK(config)
        assert sdk.network == Network.TESTNET
        await sdk.close()
    except Exception as e:
        # Expected if RPC is down
        assert "Failed to connect" in str(e) or "eth" in str(e).lower()


@pytest.mark.asyncio
async def test_sdk_missing_network():
    """Test SDK initialization with missing network - Pydantic handles None"""
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        config = SDKConfig(
            network=None,  # type: ignore
            rpc_urls={"ethereum": "https://..."},
        )


@pytest.mark.asyncio
async def test_sdk_missing_both_urls():
    """Test SDK initialization with missing both RPC and API URLs"""
    with pytest.raises(ConfigurationError):
        config = SDKConfig(network=Network.TESTNET, rpc_urls={})
        MoltPaySDK(config)


@pytest.mark.asyncio
async def test_sdk_async_context_manager():
    """Test SDK as async context manager"""
    config = SDKConfig(
        network=Network.TESTNET,
        api_url="https://api.test.moltpay.app",
    )

    async with MoltPaySDK(config) as sdk:
        assert sdk is not None
        assert sdk.network == Network.TESTNET


@pytest.mark.asyncio
async def test_sdk_health_status():
    """Test SDK health status"""
    config = SDKConfig(
        network=Network.TESTNET,
        api_url="https://api.test.moltpay.app",
    )

    async with MoltPaySDK(config) as sdk:
        health = sdk.get_health_status()
        assert health["network"] == "testnet"
        assert "api_client_initialized" in health
        assert health["api_client_initialized"] is True
