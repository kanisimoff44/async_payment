from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.outbox import OutboxEventORM
from app.db.models.payment import PaymentORM
from app.domain.payment import Currency, Payment, PaymentStatus


class PaymentService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_payment(
        self,
        amount: Decimal,
        currency: Currency,
        description: str | None,
        metadata: dict | None,
        webhook_url: str | None,
        idempotency_key: str,
    ) -> Payment:
        payment_orm = PaymentORM(
            amount=amount,
            currency=currency.value,
            description=description,
            metadata_=metadata,
            webhook_url=webhook_url,
            idempotency_key=idempotency_key,
        )
        self._session.add(payment_orm)
        await self._session.flush()

        outbox_event = OutboxEventORM(
            aggregate_id=payment_orm.id,
            event_type="payment.created",
            payload={
                "payment_id": str(payment_orm.id),
                "amount": str(amount),
                "currency": currency.value,
                "description": description,
                "webhook_url": webhook_url,
            },
        )
        self._session.add(outbox_event)
        await self._session.commit()

        return payment_orm.to_domain()

    async def get_by_idempotency_key(self, idempotency_key: str) -> Payment | None:
        result = await self._session.execute(
            select(PaymentORM).where(PaymentORM.idempotency_key == idempotency_key)
        )
        orm = result.scalar_one_or_none()
        return orm.to_domain() if orm else None

    async def get_payment(self, payment_id: UUID) -> Payment | None:
        result = await self._session.execute(
            select(PaymentORM).where(PaymentORM.id == payment_id)
        )
        orm = result.scalar_one_or_none()
        return orm.to_domain() if orm else None

    async def update_status(
        self, payment_id: UUID, status: PaymentStatus, processed_at: datetime
    ) -> None:
        await self._session.execute(
            update(PaymentORM)
            .where(PaymentORM.id == payment_id)
            .values(status=status.value, processed_at=processed_at)
        )
        await self._session.commit()
