from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.services.webhook_service import WebhookService

URL = "https://example.com/webhook"
PAYLOAD = {"payment_id": "abc", "status": "succeeded"}


def _make_response(status_code: int) -> MagicMock:
    r = MagicMock(spec=httpx.Response)
    r.is_success = 200 <= status_code < 300
    r.status_code = status_code
    return r


@pytest.fixture
def client() -> AsyncMock:
    return AsyncMock(spec=httpx.AsyncClient)


@pytest.fixture
def service(client: AsyncMock) -> WebhookService:
    return WebhookService(client)


class TestSendWithRetry:
    async def test_returns_true_on_first_success(
        self, service: WebhookService, client: AsyncMock
    ) -> None:
        client.post.return_value = _make_response(200)

        result = await service.send_with_retry(URL, PAYLOAD)

        assert result is True
        client.post.assert_awaited_once()

    async def test_returns_true_on_second_attempt(
        self, service: WebhookService, client: AsyncMock
    ) -> None:
        client.post.side_effect = [
            _make_response(500),
            _make_response(200),
        ]

        with patch("asyncio.sleep", new_callable=AsyncMock):
            result = await service.send_with_retry(URL, PAYLOAD)

        assert result is True
        assert client.post.await_count == 2

    async def test_returns_false_after_all_attempts_fail(
        self, service: WebhookService, client: AsyncMock
    ) -> None:
        client.post.return_value = _make_response(500)

        with patch("asyncio.sleep", new_callable=AsyncMock):
            result = await service.send_with_retry(URL, PAYLOAD, max_attempts=3)

        assert result is False
        assert client.post.await_count == 3

    async def test_retries_on_request_error(
        self, service: WebhookService, client: AsyncMock
    ) -> None:
        client.post.side_effect = [
            httpx.RequestError("timeout"),
            _make_response(200),
        ]

        with patch("asyncio.sleep", new_callable=AsyncMock):
            result = await service.send_with_retry(URL, PAYLOAD)

        assert result is True
        assert client.post.await_count == 2

    async def test_exponential_backoff_delays(
        self, service: WebhookService, client: AsyncMock
    ) -> None:
        client.post.return_value = _make_response(500)

        with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            await service.send_with_retry(URL, PAYLOAD, max_attempts=3, base_delay=1.0)

        # Таймаут: после первой попытки 0 -> 1.0s
        # после второй попытки 1 -> 2.0s
        # после третей попытки таймаута нет
        delays = [c.args[0] for c in mock_sleep.call_args_list]
        assert delays == [1.0, 2.0]

    async def test_no_sleep_after_last_attempt(
        self, service: WebhookService, client: AsyncMock
    ) -> None:
        client.post.return_value = _make_response(500)

        with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            await service.send_with_retry(URL, PAYLOAD, max_attempts=1)

        mock_sleep.assert_not_awaited()
