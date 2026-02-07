"""
Batch payment example
"""

import asyncio
from moltpay_sdk import (
    MoltPaySDK,
    SDKConfig,
    Network,
    Currency,
    PaymentRequest,
    BatchPayment,
)


async def main():
    config = SDKConfig(
        network=Network.TESTNET,
        api_url="https://api.testnet.moltpay.app",
        rpc_urls={"ethereum": "https://eth-sepolia.g.alchemy.com/v2/YOUR_KEY"},
    )

    sdk = MoltPaySDK(config)
    account = await sdk.create_agent_account("agent-123")

    # Create batch payment processor
    batch = BatchPayment(account)

    # Prepare multiple payments
    payments = [
        PaymentRequest(recipient="agent-456", amount="10", currency=Currency.MPAY),
        PaymentRequest(recipient="agent-789", amount="20", currency=Currency.MPAY),
        PaymentRequest(recipient="agent-101", amount="15", currency=Currency.MPAY),
    ]

    # Send batch with retry
    result = await batch.send_batch_with_retry(payments, max_retries=3, concurrency=5)

    print(f"Batch payment results:")
    print(f"  Total: {result['total']}")
    print(f"  Success: {result['success']}")
    print(f"  Failed: {result['failed']}")


if __name__ == "__main__":
    asyncio.run(main())
