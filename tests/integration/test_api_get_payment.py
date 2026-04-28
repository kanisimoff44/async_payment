from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.outbox import OutboxEventORM
from app.db.models.payment import PaymentORM


async def _create_payment_row(session: AsyncSession, idempotency_key: str) -> PaymentORM:
    payment = PaymentORM(
        amount="120.00",
        currency="RUB",
        description="Direct row",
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


class TestGetPayment:
    async def test_returns_200_with_full_detail(
        self, client: AsyncClient, session: AsyncSession
    ) -> None:
        payment = await _create_payment_row(session, "idem-get-01")

        response = await client.get(
            f"/api/v1/payments/{payment.id}",
            headers={"X-API-Key": "secret"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(payment.id)
        assert data["currency"] == "RUB"
        assert data["status"] == "pending"
        assert data["idempotency_key"] == "idem-get-01"

    async def test_returns_404_for_unknown_id(self, client: AsyncClient) -> None:
        response = await client.get(
            f"/api/v1/payments/{uuid4()}",
            headers={"X-API-Key": "secret"},
        )
        assert response.status_code == 404
