"""
Payment streaming example
"""

import asyncio
from moltpay_sdk import (
    MoltPaySDK,
    SDKConfig,
    Network,
    Currency,
)


async def main():
    config = SDKConfig(
        network=Network.TESTNET,
        api_url="https://api.testnet.moltpay.app",
        rpc_urls={"ethereum": "https://eth-sepolia.g.alchemy.com/v2/YOUR_KEY"},
    )

    sdk = MoltPaySDK(config)
    stream_manager = sdk.get_stream_manager()

    # Create a payment stream: 100 MPAY over 10 seconds, 1 second intervals
    stream = await stream_manager.create_stream(
        from_agent="agent-123",
        to_agent="agent-456",
        amount="100",
        currency=Currency.MPAY,
        duration=10,
        interval=1,
    )

    print(f"Stream created: {stream.stream_id}")
    print(f"Status: {stream.get_status()}")

    # Wait for stream to complete
    await asyncio.sleep(12)

    # Check final status
    print(f"Final status: {stream.get_status()}")


if __name__ == "__main__":
    asyncio.run(main())
