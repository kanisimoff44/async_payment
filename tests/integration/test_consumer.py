from unittest.mock import AsyncMock, patch

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.outbox import OutboxEventORM
from app.db.models.payment import PaymentORM
from app.domain.payment import PaymentStatus
from app.schemas.events import PaymentCreatedEvent


async def _insert_payment(session: AsyncSession, idempotency_key: str) -> PaymentORM:
    payment = PaymentORM(
        amount="100.00",
        currency="RUB",
        idempotency_key=idempotency_key,
    )
    session.add(payment)
    await session.flush()  # заполняет payment.id через SA default
    outbox = OutboxEventORM(
        aggregate_id=payment.id,
        event_type="payment.created",
        payload={"payment_id": str(payment.id)},
    )
    session.add(outbox)
    await session.flush()
    return payment


class TestConsumerHandler:
    async def test_updates_status_to_succeeded(self, session: AsyncSession) -> None:
        payment = await _insert_payment(session, "consumer-ok-01")
        event = PaymentCreatedEvent(
            payment_id=str(payment.id),
            amount="100.00",
            currency="RUB",
            description=None,
            webhook_url=None,
        )

        with patch("random.random", return_value=0.0), \
             patch("random.uniform", return_value=0.01), \
             patch("app.consumer.handlers.async_session_factory") as mock_factory:

            mock_factory.return_value.__aenter__ = AsyncMock(return_value=session)
            mock_factory.return_value.__aexit__ = AsyncMock(return_value=False)

            from app.consumer.handlers import handle_payment
            await handle_payment(event)

        result = await session.execute(
            select(PaymentORM).where(PaymentORM.id == payment.id)
        )
        updated = result.scalar_one()
        assert updated.status == PaymentStatus.SUCCEEDED.value
        assert updated.processed_at is not None

    async def test_updates_status_to_failed(self, session: AsyncSession) -> None:
        payment = await _insert_payment(session, "consumer-fail-01")
        event = PaymentCreatedEvent(
            payment_id=str(payment.id),
            amount="100.00",
            currency="RUB",
            description=None,
            webhook_url=None,
        )

        with patch("random.random", return_value=1.0), \
             patch("random.uniform", return_value=0.01), \
             patch("app.consumer.handlers.async_session_factory") as mock_factory:

            mock_factory.return_value.__aenter__ = AsyncMock(return_value=session)
            mock_factory.return_value.__aexit__ = AsyncMock(return_value=False)

            from app.consumer.handlers import handle_payment
            await handle_payment(event)

        result = await session.execute(
            select(PaymentORM).where(PaymentORM.id == payment.id)
        )
        updated = result.scalar_one()
        assert updated.status == PaymentStatus.FAILED.value

    async def test_calls_webhook_when_url_provided(self, session: AsyncSession) -> None:
        payment = await _insert_payment(session, "consumer-webhook-01")
        event = PaymentCreatedEvent(
            payment_id=str(payment.id),
            amount="100.00",
            currency="RUB",
            description=None,
            webhook_url="https://example.com/hook",
        )

        with patch("random.random", return_value=0.0), \
             patch("random.uniform", return_value=0.01), \
             patch("app.consumer.handlers.async_session_factory") as mock_factory, \
             patch("app.consumer.handlers.WebhookService") as MockWebhook:

            mock_factory.return_value.__aenter__ = AsyncMock(return_value=session)
            mock_factory.return_value.__aexit__ = AsyncMock(return_value=False)
            mock_webhook_instance = AsyncMock()
            MockWebhook.return_value = mock_webhook_instance

            from app.consumer.handlers import handle_payment
            await handle_payment(event)

        mock_webhook_instance.send_with_retry.assert_awaited_once()
