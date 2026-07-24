import asyncio
import os
from argparse import ArgumentParser
from datetime import datetime

import httpx
from dotenv import load_dotenv

from src.client import fetch_page
from src.runner import setup_run
from src.schema.api import TweetSearchParams
from src.writer import write_record

load_dotenv()

ENDPOINT = "/twitter/tweet/advanced_search"
TWEET_DATE_FORMAT = "%a %b %d %H:%M:%S %z %Y"


async def main(args):
    api_key = args.api_key or os.getenv("API_KEY")
    params = TweetSearchParams(query=args.query, queryType=args.query_type)

    run_id, tracker_path, tweets_path, start_page, file_mode, cursor = setup_run(args)
    if cursor:
        params = params.model_copy(update={"cursor": cursor})

    tweet_count = 0
    write_tasks = []
    with (
        tweets_path.open(file_mode, encoding="utf-8") as tw,
        tracker_path.open(file_mode, encoding="utf-8") as tr,
    ):
        async with httpx.AsyncClient(
            headers={"X-API-KEY": api_key}, timeout=httpx.Timeout(30.0, connect=10.0)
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

                print(
                    f"Page {page}: {len(response.tweets)} tweets."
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

                # if args.max_pages and pages_fetched >= args.max_pages:
                #     break

                # if args.until_date:
                #     if last_tweet_date < args.until_date:
                #         break

                params = params.model_copy(update={"cursor": response.next_cursor})
                page += 1


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--query", default=None)
    parser.add_argument("--query-type", default="Latest", choices=["Latest", "Top"])
    parser.add_argument(
        "--api-key", default=None, help="API key (overrides API_KEY env var)"
    )
    parser.add_argument("--run-id", default=None, help="Resume previous run by its ID")

    args = parser.parse_args()

    try:
        asyncio.run(main(args))
    except RuntimeError as e:
        print(f"Error: {e}")
    except KeyboardInterrupt:
        print("\nInterrupted.")
