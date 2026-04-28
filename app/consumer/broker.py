from faststream.rabbit import (
    ExchangeType,
    RabbitBroker,
    RabbitExchange,
    RabbitQueue,
)

from app.config import settings

broker = RabbitBroker(settings.rabbitmq_url)

payments_exchange = RabbitExchange("payments", type=ExchangeType.DIRECT, durable=True)
dlq_exchange = RabbitExchange("payments.dlq", type=ExchangeType.DIRECT, durable=True)

payments_queue = RabbitQueue(
    "payments.new",
    durable=True,
    arguments={
        "x-dead-letter-exchange": "payments.dlq",
        "x-dead-letter-routing-key": "payments.dlq",
    },
)
dlq_queue = RabbitQueue("payments.dlq", durable=True)
