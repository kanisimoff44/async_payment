from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.payment import PaymentORM


class TestIdempotency:
    async def test_duplicate_key_returns_same_payment_id(self, client: AsyncClient) -> None:
        payload = {"amount": "99.00", "currency": "RUB", "description": "Idempotent"}
        headers = {"Idempotency-Key": "idem-dup-01", "X-API-Key": "secret"}

        r1 = await client.post("/api/v1/payments", json=payload, headers=headers)
        r2 = await client.post("/api/v1/payments", json=payload, headers=headers)

        assert r1.status_code == 202
        assert r2.status_code == 202
        assert r1.json()["payment_id"] == r2.json()["payment_id"]

    async def test_duplicate_key_creates_only_one_db_row(
        self, client: AsyncClient, session: AsyncSession
    ) -> None:
        payload = {"amount": "55.00", "currency": "USD"}
        headers = {"Idempotency-Key": "idem-dup-02", "X-API-Key": "secret"}

        await client.post("/api/v1/payments", json=payload, headers=headers)
        await client.post("/api/v1/payments", json=payload, headers=headers)

        count_result = await session.execute(
            select(func.count()).where(PaymentORM.idempotency_key == "idem-dup-02")
        )
        count = count_result.scalar_one()
        assert count == 1
