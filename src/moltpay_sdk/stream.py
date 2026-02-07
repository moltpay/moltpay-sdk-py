"""
Payment streaming functionality
"""

import asyncio
from typing import Optional, Dict, List, Any, TYPE_CHECKING
from datetime import datetime, timezone
from decimal import Decimal

from .types import Currency, Chain
from .errors import PaymentError, NetworkError

if TYPE_CHECKING:
    from .sdk import MoltPaySDK


class PaymentStream:
    """Represents a payment stream"""

    def __init__(
        self,
        stream_id: str,
        from_agent: str,
        to_agent: str,
        amount: str,
        currency: Currency,
        duration: int,
        interval: int,
        sdk: "MoltPaySDK",
    ):
        self.stream_id = stream_id
        self.from_agent = from_agent
        self.to_agent = to_agent
        self.amount = amount
        self.currency = currency
        self.duration = duration
        self.interval = interval
        self.sdk = sdk
        self.status = "pending"
        self.created_at = datetime.now(timezone.utc)
        self._task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """Start the payment stream"""
        if self.status != "pending":
            raise PaymentError(f"Stream {self.stream_id} is not in pending state")

        self.status = "active"
        self._task = asyncio.create_task(self._run_stream())

    async def cancel(self) -> None:
        """Cancel the payment stream"""
        if self.status == "cancelled":
            return

        self.status = "cancelled"
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _run_stream(self) -> None:
        """Internal stream execution using Decimal for precision"""
        total_amount = Decimal(self.amount)
        num_intervals = Decimal(str(self.duration)) / Decimal(str(self.interval))
        per_interval = total_amount / num_intervals if num_intervals > 0 else total_amount
        num_payments = int(num_intervals) if num_intervals > 0 else 1

        try:
            for i in range(num_payments):
                if self.status == "cancelled":
                    break

                # Get account and send payment
                from .types import PaymentRequest
                account = await self.sdk.get_agent_account(self.from_agent)
                await account.send_payment(
                    PaymentRequest(
                        recipient=self.to_agent,
                        amount=str(per_interval),
                        currency=self.currency,
                        memo=f"Stream payment {i+1}/{num_payments}",
                    )
                )

                await asyncio.sleep(self.interval)

            self.status = "completed"
        except Exception as e:
            self.status = "failed"
            raise PaymentError(f"Stream failed: {str(e)}") from e

    def get_status(self) -> Dict[str, Any]:
        """Get stream status"""
        return {
            "stream_id": self.stream_id,
            "status": self.status,
            "from": self.from_agent,
            "to": self.to_agent,
            "amount": self.amount,
            "currency": self.currency.value,
            "duration": self.duration,
            "interval": self.interval,
            "created_at": self.created_at.isoformat(),
        }


class StreamManager:
    """Manages payment streams"""

    def __init__(self, sdk: "MoltPaySDK"):
        self.sdk = sdk
        self._streams: Dict[str, PaymentStream] = {}

    async def create_stream(
        self,
        from_agent: str,
        to_agent: str,
        amount: str,
        currency: Currency,
        duration: int,
        interval: int = 1,
    ) -> PaymentStream:
        """Create a new payment stream"""
        import uuid

        stream_id = f"stream_{uuid.uuid4().hex[:8]}"
        stream = PaymentStream(
            stream_id=stream_id,
            from_agent=from_agent,
            to_agent=to_agent,
            amount=amount,
            currency=currency,
            duration=duration,
            interval=interval,
            sdk=self.sdk,
        )

        self._streams[stream_id] = stream
        await stream.start()
        return stream

    async def get_stream(self, stream_id: str) -> Optional[PaymentStream]:
        """Get a stream by ID"""
        return self._streams.get(stream_id)

    async def list_streams(self, agent_id: Optional[str] = None) -> List[PaymentStream]:
        """List all streams, optionally filtered by agent"""
        if agent_id:
            return [
                s
                for s in self._streams.values()
                if s.from_agent == agent_id or s.to_agent == agent_id
            ]
        return list(self._streams.values())

    async def cancel_stream(self, stream_id: str) -> None:
        """Cancel a stream"""
        stream = self._streams.get(stream_id)
        if stream:
            await stream.cancel()
