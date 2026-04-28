import asyncio
import random
from datetime import datetime, timezone
from uuid import UUID

import httpx

from app.config import settings
from app.consumer.broker import broker, payments_exchange, payments_queue
from app.db.session import async_session_factory
from app.domain.payment import PaymentStatus
from app.schemas.events import PaymentCreatedEvent
from app.services.payment_service import PaymentService
from app.services.webhook_service import WebhookService
from faststream.middlewares.acknowledgement.config import AckPolicy

_MAX_ATTEMPTS = 3


@broker.subscriber(payments_queue, payments_exchange, ack_policy=AckPolicy.REJECT_ON_ERROR)
async def handle_payment(event: PaymentCreatedEvent) -> None:
    delay = random.uniform(settings.consumer_processing_min_delay, settings.consumer_processing_max_delay)
    await asyncio.sleep(delay)

    success = random.random() < settings.consumer_success_rate
    status = PaymentStatus.SUCCEEDED if success else PaymentStatus.FAILED
    processed_at = datetime.now(tz=timezone.utc)

    await _update_status_with_retry(event.payment_id, status, processed_at)

    if event.webhook_url:
        async with httpx.AsyncClient() as client:
            await WebhookService(client).send_with_retry(
                url=event.webhook_url,
                payload={"payment_id": event.payment_id, "status": status.value},
                max_attempts=settings.webhook_max_attempts,
                base_delay=settings.webhook_base_delay,
            )


async def _update_status_with_retry(
    payment_id: str,
    status: PaymentStatus,
    processed_at: datetime,
) -> None:
    for attempt in range(_MAX_ATTEMPTS):
        try:
            async with async_session_factory() as session:
                await PaymentService(session).update_status(
                    UUID(payment_id), status, processed_at
                )
            return
        except Exception:
            if attempt == _MAX_ATTEMPTS - 1:
                raise  # исчерпаны попытки -> REJECT_ON_ERROR -> DLQ
            await asyncio.sleep(2**attempt)
