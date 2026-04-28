from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.outbox.publisher import OutboxPublisher


def _make_outbox_orm(published: bool = False) -> MagicMock:
    orm = MagicMock()
    orm.id = uuid4()
    orm.payload = {"payment_id": str(uuid4())}
    orm.published = published
    orm.published_at = None
    return orm


@pytest.fixture
def broker() -> AsyncMock:
    b = AsyncMock()
    b.publish = AsyncMock()
    return b


@pytest.fixture
def session() -> AsyncMock:
    s = AsyncMock()
    s.__aenter__ = AsyncMock(return_value=s)
    s.__aexit__ = AsyncMock(return_value=False)
    s.begin = MagicMock(return_value=s)
    s.execute = AsyncMock()
    s.commit = AsyncMock()
    return s


@pytest.fixture
def session_factory(session: AsyncMock) -> MagicMock:
    factory = MagicMock()
    factory.return_value.__aenter__ = AsyncMock(return_value=session)
    factory.return_value.__aexit__ = AsyncMock(return_value=False)
    return factory


@pytest.fixture
def publisher(session_factory: MagicMock, broker: AsyncMock) -> OutboxPublisher:
    return OutboxPublisher(session_factory=session_factory, broker=broker)


class TestPollAndPublish:
    async def test_publishes_unpublished_events(
        self, publisher: OutboxPublisher, session: AsyncMock, broker: AsyncMock
    ) -> None:
        event1 = _make_outbox_orm()
        event2 = _make_outbox_orm()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [event1, event2]
        result_mock = MagicMock()
        result_mock.scalars.return_value = scalars_mock
        session.execute.return_value = result_mock

        await publisher._poll_and_publish()

        assert broker.publish.await_count == 2
        broker.publish.assert_any_await(
            message=event1.payload, queue="payments.new", exchange="payments"
        )
        broker.publish.assert_any_await(
            message=event2.payload, queue="payments.new", exchange="payments"
        )

    async def test_marks_events_published_after_send(
        self, publisher: OutboxPublisher, session: AsyncMock, broker: AsyncMock
    ) -> None:
        event = _make_outbox_orm()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [event]
        result_mock = MagicMock()
        result_mock.scalars.return_value = scalars_mock
        session.execute.return_value = result_mock

        with patch("app.outbox.publisher.datetime") as mock_dt:
            mock_dt.now.return_value = datetime(2026, 1, 1, tzinfo=timezone.utc)
            await publisher._poll_and_publish()

        assert event.published is True
        assert event.published_at == datetime(2026, 1, 1, tzinfo=timezone.utc)

    async def test_does_nothing_when_no_events(
        self, publisher: OutboxPublisher, session: AsyncMock, broker: AsyncMock
    ) -> None:
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = []
        result_mock = MagicMock()
        result_mock.scalars.return_value = scalars_mock
        session.execute.return_value = result_mock

        await publisher._poll_and_publish()

        broker.publish.assert_not_awaited()

    async def test_start_stops_on_flag(
        self, publisher: OutboxPublisher, session: AsyncMock, broker: AsyncMock
    ) -> None:
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = []
        result_mock = MagicMock()
        result_mock.scalars.return_value = scalars_mock
        session.execute.return_value = result_mock

        call_count = 0

        async def fake_sleep(_: float) -> None:
            nonlocal call_count
            call_count += 1
            if call_count >= 2:
                publisher.stop()

        with patch("asyncio.sleep", side_effect=fake_sleep):
            await publisher.start()

        assert call_count == 2
