from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    api_key: str = "secret"

    database_url: str = "postgresql+asyncpg://payments:payments@localhost:5432/payments"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout: float = 30.0

    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"

    outbox_poll_interval: float = 1.0
    outbox_batch_size: int = 100

    webhook_max_attempts: int = 3
    webhook_base_delay: float = 1.0
    webhook_timeout: float = 10.0

    consumer_processing_min_delay: float = 2.0
    consumer_processing_max_delay: float = 5.0
    consumer_success_rate: float = 0.90


settings = Settings()
