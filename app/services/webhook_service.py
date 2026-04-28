import asyncio

import httpx


class WebhookService:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def send_with_retry(
        self,
        url: str,
        payload: dict,
        max_attempts: int = 3,
        base_delay: float = 1.0,
    ) -> bool:
        for attempt in range(max_attempts):
            try:
                response = await self._client.post(url, json=payload, timeout=10.0)
                if response.is_success:
                    return True
            except httpx.RequestError:
                pass

            if attempt < max_attempts - 1:
                await asyncio.sleep(base_delay * (2**attempt))

        return False
