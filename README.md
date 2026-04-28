# Async Payment Service

Микросервис для асинхронной обработки платежей на базе FastAPI, PostgreSQL и RabbitMQ.

## Стек

- **FastAPI** + Pydantic v2
- **SQLAlchemy 2.0** (async) + asyncpg
- **PostgreSQL 16**
- **RabbitMQ 3.13** + FastStream
- **Alembic** (миграции)
- **httpx** (webhook клиент)
- **pytest** + pytest-asyncio (TDD)

## Старт с Docker Compose

```bash
make build
make up
```

API доступно на `http://localhost:8000`.
RabbitMQ Management UI: `http://localhost:15672` (guest/guest).

### Локальная разработка

```bash
# Зависимости
pip install -e ".[dev]"

# Скопировать конфиг
cp .env.example .env

# Запустить PostgreSQL и RabbitMQ
docker compose up postgres rabbitmq -d

# Применить миграции
alembic upgrade head

# Запустить API
uvicorn app.main:app --reload

# Запустить Consumer (в отдельном терминале)
faststream run app.consumer.main:app
```

## API

### Аутентификация

Все запросы требуют заголовок `X-API-Key: secret`.
(по ТЗ так, но я бы сделал через Available authorizations, чтобы прописать ключ 1 раз и дёргать ручки)

### Создание платежа

```bash
curl -X POST http://localhost:8000/api/v1/payments \
  -H "X-API-Key: secret" \
  -H "Idempotency-Key: unique-key-001" \
  -H "Content-Type: application/json" \
  -d '{
    "amount": "100.00",
    "currency": "RUB",
    "description": "Оплата заказа #123",
    "webhook_url": "https://webhook.site/your-uuid"
  }'
```

Ответ `202 Accepted`:
```json
{
  "payment_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "pending",
  "created_at": "2026-04-27T10:00:00Z"
}
```

### Получение платежа

```bash
curl http://localhost:8000/api/v1/payments/550e8400-e29b-41d4-a716-446655440000 \
  -H "X-API-Key: secret"
```

Ответ `200 OK`:
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "amount": "100.00",
  "currency": "RUB",
  "description": "Оплата заказа #123",
  "metadata": null,
  "status": "succeeded",
  "idempotency_key": "unique-key-001",
  "webhook_url": "https://webhook.site/your-uuid",
  "created_at": "2026-04-27T10:00:00Z",
  "processed_at": "2026-04-27T10:00:03Z"
}
```

### Идемпотентность

Повторный запрос с тем же `Idempotency-Key` вернёт тот же `payment_id`:

```bash
# Оба запроса вернут одинаковый payment_id
curl -X POST http://localhost:8000/api/v1/payments \
  -H "X-API-Key: secret" \
  -H "Idempotency-Key: unique-key-001" \
  -H "Content-Type: application/json" \
  -d '{"amount": "100.00", "currency": "RUB"}'
```

### Webhook уведомление

После обработки сервис отправит POST на `webhook_url`:

```json
{
  "payment_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "succeeded"
}
```

При ошибке - 3 повторных попытки с экспоненциальной задержкой (1s, 2s).

## Тесты

```bash
# Полный прогон
make test
```

## Переменные окружения

| Переменная | По умолчанию | Описание |
|---|---|---|
| `API_KEY` | `secret` | Статический API ключ |
| `DATABASE_URL` | `postgresql+asyncpg://...` | URL PostgreSQL |
| `RABBITMQ_URL` | `amqp://...` | URL RabbitMQ |
| `OUTBOX_POLL_INTERVAL` | `1.0` | Интервал опроса outbox (сек) |
| `CONSUMER_SUCCESS_RATE` | `0.90` | Вероятность успеха (0.0–1.0) |
| `WEBHOOK_MAX_ATTEMPTS` | `3` | Попыток отправки webhook |

## DLQ

Сообщения, не обработанные после 3 попыток, попадают в очередь `payments.dlq`.  
Просмотр в RabbitMQ Management UI -> Queues -> `payments.dlq`.
