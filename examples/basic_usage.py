"""
Basic usage example for MoltPay SDK
"""

import asyncio
from moltpay_sdk import (
    MoltPaySDK,
    SDKConfig,
    Network,
    Currency,
    PaymentRequest,
)


async def main():
    # Initialize SDK
    config = SDKConfig(
        network=Network.TESTNET,
        rpc_urls={
            "ethereum": "https://eth-sepolia.g.alchemy.com/v2/YOUR_KEY",
            "solana": "https://api.testnet.solana.com",
        },
    )

    sdk = MoltPaySDK(config)

    # Create agent account
    account = await sdk.create_agent_account(
        agent_id="agent-123",
        policy_config={
            "per_transaction_limit": "100",
            "allowed_recipients": ["agent-456"],
        },
    )

    print(f"Created account: {account.get_agent_id()}")

    # Get balance
    balance = await account.get_balance(Currency.MPAY)
    print(f"Balance: {balance.amount} {balance.currency.value}")

    # Send payment
    try:
        payment = await account.send_payment(
            PaymentRequest(
                recipient="agent-456",
                amount="50",
                currency=Currency.MPAY,
                memo="Test payment",
            )
        )
        print(f"Payment sent: {payment.transaction_hash}")
    except Exception as e:
        print(f"Payment failed: {e}")


if __name__ == "__main__":
    asyncio.run(main())
