import os
from collections.abc import AsyncGenerator

import pytest_asyncio
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://payments:payments@localhost:5432/payments_test",
)


@pytest_asyncio.fixture(autouse=True)
async def clean_tables(setup_db) -> AsyncGenerator[None, None]:
    """Очищает таблицы после каждого интеграционного теста."""
    yield
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.execute(sa.text("TRUNCATE TABLE outbox_events, payments CASCADE"))
    await engine.dispose()
