import asyncio
import os
import uuid
from argparse import ArgumentParser
from datetime import date, datetime
from pathlib import Path
from typing import AsyncGenerator, Optional
from urllib.parse import urljoin

import httpx
import pandas as pd
from dotenv import load_dotenv

from src.schema.api import MyInfo, PageRecord, Response, TweetTimelineParams

load_dotenv()

ENDPOINT = "/twitter/user/tweet_timeline"
MY_INFO_ENDPOINT = "/oapi/my/info"
MAX_QPS = 200
CREDITS_PER_TWEET = 15
TWEETS_PER_PAGE = 20
MIN_CREDITS_PER_REQUEST = CREDITS_PER_TWEET * TWEETS_PER_PAGE  # 300 credits

TWEET_DATE_FORMAT = "%a %b %d %H:%M:%S %z %Y"

RETRY_MAX = 5
RETRY_BASE_DELAY = 3.0  # seconds
RETRY_MAX_DELAY = 60.0  # seconds


async def fetch_my_info(client: httpx.AsyncClient) -> MyInfo:
    res = await client.get(urljoin(os.getenv("BASE_URL"), MY_INFO_ENDPOINT))
    res.raise_for_status()
    return MyInfo.model_validate(res.json())


async def get_available_credits(api_key: str) -> int:
    async with httpx.AsyncClient(headers={"X-API-KEY": api_key}) as client:
        my_info = await fetch_my_info(client)
    return my_info.recharge_credits


async def fetch_page(
    client: httpx.AsyncClient, params: TweetTimelineParams
) -> Response:
    delay = RETRY_BASE_DELAY
    for attempt in range(1, RETRY_MAX + 1):
        res = await client.get(
            urljoin(os.getenv("BASE_URL"), ENDPOINT),
            params=params.model_dump(exclude_none=True),
        )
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
        return Response.model_validate(res.json())


async def paginate(
    params: TweetTimelineParams,
    api_key: str,
    start_page: int = 1,
    max_pages: Optional[int] = None,
    ignore_credit_check: bool = False,
) -> AsyncGenerator[tuple[int, Optional[str], Response], None]:

    async with httpx.AsyncClient(headers={"X-API-KEY": api_key}) as client:
        my_info = await fetch_my_info(client)
        remaining_credits = my_info.recharge_credits
        await asyncio.sleep(1)

        page = start_page
        pages_fetched = 0
        while True:
            if not ignore_credit_check and remaining_credits < MIN_CREDITS_PER_REQUEST:
                print(
                    f"Insufficient credits: {remaining_credits} remaining, "
                    f"minimum {MIN_CREDITS_PER_REQUEST} required per request."
                )
                return

            cursor_used = params.cursor
            response = await fetch_page(client, params)

            page_cost = len(response.data.tweets) * CREDITS_PER_TWEET
            remaining_credits -= page_cost
            pages_fetched += 1

            yield page, cursor_used, response

            if not response.has_next_page:
                break

            if max_pages is not None and pages_fetched >= max_pages:
                break

            params = params.model_copy(update={"cursor": response.next_cursor})
            page += 1
            # await asyncio.sleep(delay)


def get_last_page_record(tracker_path: Path) -> Optional[PageRecord]:
    last_record = None
    with tracker_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                last_record = PageRecord.model_validate_json(line)
    return last_record


async def main(args):
    api_key = args.api_key or os.getenv("API_KEY")
    params = TweetTimelineParams(
        userId=args.user_id,
        includeReplies=args.include_replies,
    )

    if args.run_id:
        run_id = args.run_id
        run_dir = Path("output") / f"run_{run_id}"
        if not run_dir.exists():
            raise FileNotFoundError(f"No existing run found for ID: {run_id}")

        tweets_path = run_dir / "tweets.jsonl"
        tracker_path = run_dir / "tracker.jsonl"

        last_record = get_last_page_record(tracker_path)
        if last_record is None or not last_record.has_next_page:
            print("Run already completed, nothing to resume.")
            return

        params = params.model_copy(update={"cursor": last_record.next_cursor})
        start_page = last_record.page + 1
        file_mode = "a"
        print(f"Resuming run {run_id} from page {start_page}")
    else:
        run_id = str(uuid.uuid4())
        run_dir = Path("output") / f"run_{run_id}"
        run_dir.mkdir(parents=True, exist_ok=True)
        tweets_path = run_dir / "tweets.jsonl"
        tracker_path = run_dir / "tracker.jsonl"
        start_page = 1
        file_mode = "w"

    if args.max_pages is not None:
        estimated_cost = args.max_pages * MIN_CREDITS_PER_REQUEST
        print(
            f"Estimated cost: {estimated_cost} credits ({args.max_pages} pages"
            "* {CREDITS_PER_TWEET} credits/tweet * {TWEETS_PER_PAGE} tweets/page)"
        )

    tweet_count = 0
    with (
        tweets_path.open(file_mode, encoding="utf-8") as tf,
        tracker_path.open(file_mode, encoding="utf-8") as pf,
    ):
        async for page, cursor_used, response in paginate(
            params,
            api_key,
            start_page,
            args.max_pages,
            args.ignore_credit_check,
        ):
            print(
                f"Page {page}: {len(response.data.tweets)} tweets (has_next={response.has_next_page})"
            )

            reached_until = False
            for tweet in response.data.tweets:
                if args.until_date and not reached_until:
                    tweet_date = datetime.strptime(
                        tweet.createdAt, TWEET_DATE_FORMAT
                    ).date()
                    if tweet_date < args.until_date:
                        reached_until = True

                tf.write(tweet.model_dump_json() + "\n")
                tweet_count += 1

            record = PageRecord(
                run_id=run_id,
                page=page,
                cursor=cursor_used,
                next_cursor=response.next_cursor,
                has_next_page=response.has_next_page,
                status=response.status,
                code=response.code,
                msg=response.msg,
                tweet_count=len(response.data.tweets),
                user_id=args.user_id,
                include_replies=args.include_replies,
                max_pages=args.max_pages,
                until_date=args.until_date,
                ignore_credit_check=args.ignore_credit_check,
            )
            pf.write(record.model_dump_json() + "\n")
            tf.flush()
            pf.flush()

            if reached_until:
                break

    print(f"\nDone. {tweet_count} tweets → {tweets_path}")

    # display total tweets, maxdate, mindate
    df = pd.read_json(tweets_path, lines=True)
    df["createdAt"] = pd.to_datetime(df["createdAt"], format="%a %b %d %H:%M:%S %z %Y")

    total_tweets = len(df)
    maxdate = df["createdAt"].max().strftime("%Y-%m-%d")
    mindate = df["createdAt"].min().strftime("%Y-%m-%d")
    total_tweets, maxdate, mindate

    print(
        f"\nTotal tweets {run_id}: {total_tweets} tweets, Maxdate:  {maxdate}, Mindate: {mindate}"
    )


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--user-id", required=True, help="Twitter user ID")
    parser.add_argument(
        "--include-replies", action="store_true", default=False, help="Include replies"
    )
    parser.add_argument(
        "--api-key", default=None, help="API key (overrides API_KEY env var)"
    )
    parser.add_argument(
        "--run-id", default=None, help="Resume a previous run by its ID"
    )
    parser.add_argument(
        "--max-pages", type=int, default=None, help="Stop after N pages"
    )
    parser.add_argument(
        "--until-date",
        type=date.fromisoformat,
        default=None,
        metavar="YYYY-MM-DD",
        help="Stop when tweets older than this date are reached",
    )
    parser.add_argument(
        "--ignore-credit-check",
        action="store_true",
        default=False,
        help="Skip credit checks (useful when using bonus or trial credits)",
    )
    args = parser.parse_args()
    try:
        asyncio.run(main(args))
    except httpx.HTTPStatusError as e:
        print(
            f"HTTP error {e.response.status_code}: {e.response.reason_phrase} — {e.request.url}"
        )
    except FileNotFoundError as e:
        print(f"Error: {e}")
    except RuntimeError as e:
        print(f"Error: {e}")
    except KeyboardInterrupt:
        print("\nInterrupted.")
