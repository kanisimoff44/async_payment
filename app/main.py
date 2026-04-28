import asyncio
import contextlib

from fastapi import FastAPI
from faststream.rabbit import RabbitBroker

from app.api.v1.router import router
from app.config import settings
from app.db.session import async_session_factory
from app.outbox.publisher import OutboxPublisher

broker = RabbitBroker(settings.rabbitmq_url)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    await broker.connect()
    publisher = OutboxPublisher(
        session_factory=async_session_factory,
        broker=broker,
        poll_interval=settings.outbox_poll_interval,
        batch_size=settings.outbox_batch_size,
    )
    task = asyncio.create_task(publisher.start())
    try:
        yield
    finally:
        publisher.stop()
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        await broker.close()


app = FastAPI(title="Async Payment Service", lifespan=lifespan)
app.include_router(router)
