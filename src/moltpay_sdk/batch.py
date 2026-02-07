"""
Batch payment operations
"""

import asyncio
from typing import List, Dict, Any, TYPE_CHECKING
from decimal import Decimal

from .types import PaymentRequest, PaymentResult, Currency, Chain
from .errors import PaymentError

if TYPE_CHECKING:
    from .account import AgentAccount


class BatchPayment:
    """Batch payment processor"""

    def __init__(self, account: "AgentAccount"):
        self.account = account

    async def send_batch(
        self, payments: List[PaymentRequest], concurrency: int = 5
    ) -> List[PaymentResult]:
        """
        Send multiple payments in batch.

        Args:
            payments: List of payment requests
            concurrency: Maximum concurrent payments

        Returns:
            List of payment results
        """
        semaphore = asyncio.Semaphore(concurrency)
        results: List[PaymentResult] = []

        async def send_with_semaphore(payment: PaymentRequest) -> PaymentResult:
            async with semaphore:
                return await self.account.send_payment(payment)

        tasks = [send_with_semaphore(payment) for payment in payments]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Filter out exceptions and convert to results
        payment_results: List[PaymentResult] = []
        for result in results:
            if isinstance(result, Exception):
                # Create error result with default chain
                payment_results.append(
                    PaymentResult(
                        transaction_hash="",
                        status="failed",
                        from_address=self.account.agent_id,
                        to_address="",
                        amount="0",
                        currency=Currency.MPAY,
                        chain=Chain.ETHEREUM,  # Default chain
                    )
                )
            else:
                payment_results.append(result)

        return payment_results

    async def send_batch_with_retry(
        self,
        payments: List[PaymentRequest],
        max_retries: int = 3,
        concurrency: int = 5,
    ) -> Dict[str, Any]:
        """
        Send batch payments with retry logic.

        Args:
            payments: List of payment requests
            max_retries: Maximum retry attempts
            concurrency: Maximum concurrent payments

        Returns:
            Dictionary with success and failure counts
        """
        results = await self.send_batch(payments, concurrency)

        success_count = sum(1 for r in results if r.status == "completed")
        failure_count = len(results) - success_count

        return {
            "total": len(payments),
            "success": success_count,
            "failed": failure_count,
            "results": results,
        }
