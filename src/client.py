import asyncio
import os
from urllib.parse import urljoin

import httpx

from src.schema.api import MyInfo, TweetResponse, TweetTimelineParams

RETRY_MAX = 10
RETRY_BASE_DELAY = 3.0  # seconds
RETRY_MAX_DELAY = 60.0  # seconds


async def fetch_page(
    client: httpx.AsyncClient, endpoint: str, params: TweetTimelineParams
) -> TweetResponse:
    delay = RETRY_BASE_DELAY
    for attempt in range(1, RETRY_MAX + 1):
        try:
            res = await client.get(
                urljoin(os.getenv("BASE_URL"), endpoint),
                params=params.model_dump(exclude_none=True),
            )
        except httpx.TransportError as e:
            if attempt == RETRY_MAX:
                raise RuntimeError(
                    f"Request failed after {RETRY_MAX} retries: {e}"
                ) from e
            await asyncio.sleep(delay)
            delay = min(delay * 2, RETRY_MAX_DELAY)
            continue
        if res.status_code == 429:
            if attempt == RETRY_MAX:
                raise RuntimeError(f"Rate limited (429) after {RETRY_MAX} retries.")
            # print(
            #     f"Rate limited (429). Retrying in {delay:.0f}s... (attempt {attempt}/{RETRY_MAX})"
            # )
            await asyncio.sleep(delay)
            delay = min(delay * 2, RETRY_MAX_DELAY)
            continue
        res.raise_for_status()
        return TweetResponse.model_validate(res.json())


async def fetch_my_info(client: httpx.AsyncClient) -> MyInfo:
    res = await client.get(urljoin(os.getenv("BASE_URL"), "/oapi/my/info"))
    res.raise_for_status()
    return MyInfo.model_validate(res.json())


async def get_available_credits(api_key: str) -> int:
    async with httpx.AsyncClient(headers={"X-API-KEY": api_key}) as client:
        my_info = await fetch_my_info(client)
    return my_info.recharge_credits
