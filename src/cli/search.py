import asyncio
import os
import re
import shutil
import uuid
from argparse import ArgumentParser
from datetime import datetime, timedelta
from pathlib import Path

import httpx
from dotenv import load_dotenv
from tqdm.asyncio import tqdm_asyncio

from src.client import fetch_page
from src.runner import setup_new_run
from src.schema.api import TweetSearchParams
from src.writer import write_record

load_dotenv()

ENDPOINT = "/twitter/tweet/advanced_search"
TWEET_DATE_FORMAT = "%a %b %d %H:%M:%S %z %Y"


def parse_query_dates(query: str) -> tuple[int | None, int | None]:
    since = re.search(r"since:(\d+)", query)
    until = re.search(r"until:(\d+)", query)
    return (
        int(since.group(1)) if since else None,
        int(until.group(1)) if until else None,
    )


def make_date_shards(start_date: int, end_date: int):
    dates = []
    start_date = datetime.fromtimestamp(start_date)
    end_date = datetime.fromtimestamp(end_date)

    curr = start_date
    while curr < end_date:
        nxt = curr + timedelta(days=1)
        dates.append((int(curr.timestamp()), int(nxt.timestamp())))
        curr = nxt

    return dates


def replace_query_dates(query: str, since: int, until: int) -> str:
    query = re.sub(r"since:\d+", f"since:{since}", query)
    query = re.sub(r"until:\d+", f"until:{until}", query)
    return query


async def run_day(
    params: TweetSearchParams, api_key: str, args, semaphore: asyncio.Semaphore
):
    async with semaphore:
        run_id, tracker_path, tweets_path, start_page, file_mode, _ = setup_new_run(
            args
        )

        tweet_count = 0
        write_tasks = []
        with (
            tweets_path.open(file_mode, encoding="utf-8") as tw,
            tracker_path.open(file_mode, encoding="utf-8") as tr,
        ):
            async with httpx.AsyncClient(
                headers={"X-API-KEY": api_key},
                timeout=httpx.Timeout(30.0, connect=10.0),
            ) as client:
                page = start_page
                pages_fetched = 0
                while True:
                    cursor_used = params.cursor
                    response = await fetch_page(client, ENDPOINT, params)
                    if not response.tweets:
                        break

                    pages_fetched += 1
                    tweet_count += len(response.tweets)
                    last_tweet_date = datetime.strptime(
                        response.tweets[-1].createdAt, TWEET_DATE_FORMAT
                    ).date()

                    if args.verbose:
                        tqdm_asyncio.write(
                            f"Run ID {run_id}."
                            f" Page {page}: {len(response.tweets)} tweets."
                            f" Last date: {last_tweet_date}"
                        )

                    write_tasks.append(
                        asyncio.create_task(
                            write_record(
                                args,
                                response,
                                tw,
                                tr,
                                run_id=run_id,
                                page=page,
                                cursor=cursor_used,
                            )
                        )
                    )

                    if not response.has_next_page:
                        break

                    params = params.model_copy(update={"cursor": response.next_cursor})
                    page += 1

        await asyncio.gather(*write_tasks)
        return run_id, tracker_path, tweets_path


async def main(args):
    api_key = args.api_key or os.getenv("API_KEY")
    start_date, end_date = parse_query_dates(args.query)
    dates = []
    if start_date and end_date:
        dates = make_date_shards(start_date, end_date)

    if not dates:
        params = TweetSearchParams(query=args.query, queryType=args.query_type)
        await run_day(params, api_key, args, asyncio.Semaphore(1))
        return

    semaphore = asyncio.Semaphore(args.num_worker)
    tasks = []
    for s, u in dates:
        query = replace_query_dates(args.query, s, u)
        params = TweetSearchParams(query=query, queryType=args.query_type)
        tasks.append(asyncio.create_task(run_day(params, api_key, args, semaphore)))

    results = await tqdm_asyncio.gather(*tasks, desc="shards")

    merged_dir = Path("output") / f"run_{uuid.uuid4()}"
    merged_dir.mkdir(parents=True)
    merged_tweets_path = merged_dir / "tweets.jsonl"
    merged_tracker_path = merged_dir / "tracker.jsonl"

    with merged_tweets_path.open("w", encoding="utf-8") as out:
        for _, _, tweets_path in results:
            out.write(tweets_path.read_text(encoding="utf-8"))

    with merged_tracker_path.open("w", encoding="utf-8") as out:
        for _, tracker_path, _ in results:
            out.write(tracker_path.read_text(encoding="utf-8"))

    for _, tracker_path, _ in results:
        shutil.rmtree(tracker_path.parent)

    print(f"\nMerged {len(results)} shards → {merged_tweets_path}")


def build_params():
    parser = ArgumentParser()
    parser.add_argument("--query", default=None)
    parser.add_argument("--query-type", default="Latest", choices=["Latest", "Top"])
    parser.add_argument(
        "--api-key", default=None, help="API key (overrides API_KEY env var)"
    )
    parser.add_argument("--run-id", default=None, help="Resume previous run by its ID")
    parser.add_argument("--num-worker", type=int, default=5)
    parser.add_argument("--verbose", action="store_true", default=False)

    return parser


if __name__ == "__main__":
    parser = build_params()
    args = parser.parse_args()

    try:
        asyncio.run(main(args))
    except RuntimeError as e:
        print(f"Error: {e}")
    except KeyboardInterrupt:
        print("\nInterrupted.")
