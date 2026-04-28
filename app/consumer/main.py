from faststream import FastStream

from app.consumer.broker import broker, dlq_exchange, dlq_queue
from app.consumer import handlers  # noqa: F401

app = FastStream(broker)


@app.after_startup
async def declare_dlq() -> None:
    await broker.declare_exchange(dlq_exchange)
    await broker.declare_queue(dlq_queue)
