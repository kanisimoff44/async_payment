from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.outbox import OutboxEventORM
from app.db.models.payment import PaymentORM


class TestCreatePayment:
    async def test_returns_202_with_payment_id(self, client: AsyncClient) -> None:
        response = await client.post(
            "/api/v1/payments",
            json={"amount": "100.00", "currency": "RUB", "description": "Test"},
            headers={"Idempotency-Key": "idem-create-01", "X-API-Key": "secret"},
        )

        assert response.status_code == 202
        data = response.json()
        assert "payment_id" in data
        assert data["status"] == "pending"
        assert "created_at" in data

    async def test_creates_payment_row_in_db(
        self, client: AsyncClient, session: AsyncSession
    ) -> None:
        await client.post(
            "/api/v1/payments",
            json={"amount": "50.00", "currency": "USD"},
            headers={"Idempotency-Key": "idem-create-02", "X-API-Key": "secret"},
        )

        result = await session.execute(
            select(PaymentORM).where(PaymentORM.idempotency_key == "idem-create-02")
        )
        payment = result.scalar_one_or_none()
        assert payment is not None
        assert str(payment.amount) == "50.00"
        assert payment.currency == "USD"
        assert payment.status == "pending"

    async def test_creates_outbox_event_in_same_transaction(
        self, client: AsyncClient, session: AsyncSession
    ) -> None:
        response = await client.post(
            "/api/v1/payments",
            json={"amount": "75.00", "currency": "EUR"},
            headers={"Idempotency-Key": "idem-create-03", "X-API-Key": "secret"},
        )
        payment_id = response.json()["payment_id"]

        result = await session.execute(
            select(OutboxEventORM).where(
                OutboxEventORM.aggregate_id == payment_id
            )
        )
        event = result.scalar_one_or_none()
        assert event is not None
        assert event.event_type == "payment.created"
        assert event.published is False

    async def test_missing_idempotency_key_returns_422(self, client: AsyncClient) -> None:
        response = await client.post(
            "/api/v1/payments",
            json={"amount": "100.00", "currency": "RUB"},
            headers={"X-API-Key": "secret"},
        )
        assert response.status_code == 422

    async def test_wrong_api_key_returns_401(self, unauthed_client: AsyncClient) -> None:
        response = await unauthed_client.post(
            "/api/v1/payments",
            json={"amount": "100.00", "currency": "RUB"},
            headers={"Idempotency-Key": "idem-auth-01", "X-API-Key": "wrong-key"},
        )
        assert response.status_code == 401

    async def test_negative_amount_returns_422(self, client: AsyncClient) -> None:
        response = await client.post(
            "/api/v1/payments",
            json={"amount": "-10.00", "currency": "RUB"},
            headers={"Idempotency-Key": "idem-neg-01", "X-API-Key": "secret"},
        )
        assert response.status_code == 422

    async def test_invalid_currency_returns_422(self, client: AsyncClient) -> None:
        response = await client.post(
            "/api/v1/payments",
            json={"amount": "10.00", "currency": "GBP"},
            headers={"Idempotency-Key": "idem-curr-01", "X-API-Key": "secret"},
        )
        assert response.status_code == 422
