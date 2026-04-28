from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest

from app.domain.payment import Currency, Payment, PaymentStatus
from app.services.payment_service import PaymentService


def _make_payment_orm(payment_id: UUID | None = None) -> MagicMock:
    orm = MagicMock()
    orm.id = payment_id or uuid4()
    orm.amount = Decimal("100.00")
    orm.currency = "RUB"
    orm.description = "Test"
    orm.metadata_ = None
    orm.status = "pending"
    orm.idempotency_key = "key-001"
    orm.webhook_url = None
    orm.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    orm.processed_at = None
    orm.to_domain.return_value = Payment(
        id=orm.id,
        amount=orm.amount,
        currency=Currency.RUB,
        description=orm.description,
        metadata=orm.metadata_,
        status=PaymentStatus.PENDING,
        idempotency_key=orm.idempotency_key,
        webhook_url=orm.webhook_url,
        created_at=orm.created_at,
        processed_at=orm.processed_at,
    )
    return orm


@pytest.fixture
def session() -> AsyncMock:
    s = AsyncMock()
    s.add = MagicMock()  # add() синхронная в SQLAlchemy
    s.flush = AsyncMock()
    s.commit = AsyncMock()
    s.execute = AsyncMock()
    return s


@pytest.fixture
def service(session: AsyncMock) -> PaymentService:
    return PaymentService(session)


class TestCreatePayment:
    async def test_returns_domain_payment(self, service: PaymentService, session: AsyncMock) -> None:
        payment_orm = _make_payment_orm()

        with patch("app.services.payment_service.PaymentORM", return_value=payment_orm), \
             patch("app.services.payment_service.OutboxEventORM"):
            result = await service.create_payment(
                amount=Decimal("100.00"),
                currency=Currency.RUB,
                description="Test",
                metadata=None,
                webhook_url=None,
                idempotency_key="key-001",
            )

        assert isinstance(result, Payment)
        assert result.status == PaymentStatus.PENDING
        assert result.idempotency_key == "key-001"

    async def test_flush_called_before_outbox_creation(
        self, service: PaymentService, session: AsyncMock
    ) -> None:
        payment_orm = _make_payment_orm()
        outbox_orm = MagicMock()
        call_order: list[str] = []

        session.flush.side_effect = lambda: call_order.append("flush")

        with patch("app.services.payment_service.PaymentORM", return_value=payment_orm), \
             patch("app.services.payment_service.OutboxEventORM", side_effect=lambda **_: (
                 call_order.append("outbox"), outbox_orm)[1]):
            await service.create_payment(
                amount=Decimal("50.00"),
                currency=Currency.USD,
                description=None,
                metadata=None,
                webhook_url=None,
                idempotency_key="key-002",
            )

        assert call_order.index("flush") < call_order.index("outbox")

    async def test_both_payment_and_outbox_added_to_session(
        self, service: PaymentService, session: AsyncMock
    ) -> None:
        payment_orm = _make_payment_orm()
        outbox_orm = MagicMock()

        with patch("app.services.payment_service.PaymentORM", return_value=payment_orm), \
             patch("app.services.payment_service.OutboxEventORM", return_value=outbox_orm):
            await service.create_payment(
                amount=Decimal("200.00"),
                currency=Currency.EUR,
                description=None,
                metadata=None,
                webhook_url=None,
                idempotency_key="key-003",
            )

        added = [c.args[0] for c in session.add.call_args_list]
        assert payment_orm in added
        assert outbox_orm in added

    async def test_commit_called_once(self, service: PaymentService, session: AsyncMock) -> None:
        payment_orm = _make_payment_orm()

        with patch("app.services.payment_service.PaymentORM", return_value=payment_orm), \
             patch("app.services.payment_service.OutboxEventORM"):
            await service.create_payment(
                amount=Decimal("1.00"),
                currency=Currency.RUB,
                description=None,
                metadata=None,
                webhook_url=None,
                idempotency_key="key-004",
            )

        session.commit.assert_awaited_once()


class TestGetByIdempotencyKey:
    async def test_returns_payment_when_found(
        self, service: PaymentService, session: AsyncMock
    ) -> None:
        payment_orm = _make_payment_orm()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = payment_orm
        session.execute.return_value = result_mock

        result = await service.get_by_idempotency_key("key-001")

        assert result is not None
        assert result.idempotency_key == "key-001"

    async def test_returns_none_when_not_found(
        self, service: PaymentService, session: AsyncMock
    ) -> None:
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None
        session.execute.return_value = result_mock

        result = await service.get_by_idempotency_key("nonexistent")

        assert result is None


class TestGetPayment:
    async def test_returns_payment_when_found(
        self, service: PaymentService, session: AsyncMock
    ) -> None:
        payment_id = uuid4()
        payment_orm = _make_payment_orm(payment_id)
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = payment_orm
        session.execute.return_value = result_mock

        result = await service.get_payment(payment_id)

        assert result is not None
        assert result.id == payment_id

    async def test_returns_none_when_not_found(
        self, service: PaymentService, session: AsyncMock
    ) -> None:
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None
        session.execute.return_value = result_mock

        result = await service.get_payment(uuid4())

        assert result is None


class TestUpdateStatus:
    async def test_executes_update_and_commits(
        self, service: PaymentService, session: AsyncMock
    ) -> None:
        payment_id = uuid4()
        processed_at = datetime(2026, 1, 2, tzinfo=timezone.utc)

        await service.update_status(payment_id, PaymentStatus.SUCCEEDED, processed_at)

        session.execute.assert_awaited_once()
        session.commit.assert_awaited_once()
