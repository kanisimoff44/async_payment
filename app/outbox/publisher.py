import asyncio
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models.outbox import OutboxEventORM


class OutboxPublisher:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        broker,
        poll_interval: float = 1.0,
        batch_size: int = 100,
    ) -> None:
        self._session_factory = session_factory
        self._broker = broker
        self._poll_interval = poll_interval
        self._batch_size = batch_size
        self._running = False

    async def start(self) -> None:
        self._running = True
        while self._running:
            await self._poll_and_publish()
            await asyncio.sleep(self._poll_interval)

    def stop(self) -> None:
        self._running = False

    async def _poll_and_publish(self) -> None:
        async with self._session_factory() as session:
            result = await session.execute(
                select(OutboxEventORM)
                .where(OutboxEventORM.published.is_(False))
                .order_by(OutboxEventORM.created_at)
                .limit(self._batch_size)
                .with_for_update(skip_locked=True)
            )
            events = result.scalars().all()

            for event in events:
                await self._broker.publish(
                    message=event.payload,
                    queue="payments.new",
                    exchange="payments",
                )
                event.published = True
                event.published_at = datetime.now(tz=timezone.utc)

            await session.commit()
