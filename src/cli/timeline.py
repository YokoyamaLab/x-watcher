import asyncio
import os
from argparse import ArgumentParser
from datetime import date, datetime

import httpx
import pandas as pd
from dotenv import load_dotenv

from src.client import fetch_page
from src.runner import setup_run
from src.schema.api import TweetTimelineParams
from src.writer import write_record

load_dotenv()

ENDPOINT = "/twitter/user/tweet_timeline"
TWEET_DATE_FORMAT = "%a %b %d %H:%M:%S %z %Y"


async def main(args):
    api_key = args.api_key or os.getenv("API_KEY")
    params = TweetTimelineParams(
        userId=args.user_id,
        includeReplies=args.include_replies,
    )

    run_id, tracker_path, tweets_path, start_page, file_mode, cursor = setup_run(args)
    if cursor:
        params = params.model_copy(update={"cursor": cursor})

    tweet_count = 0
    write_tasks = []
    with (
        tweets_path.open(file_mode, encoding="utf-8") as tw,
        tracker_path.open(file_mode, encoding="utf-8") as tr,
    ):
        async with httpx.AsyncClient(headers={"X-API-KEY": api_key}) as client:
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

                if args.max_pages is not None and pages_fetched >= args.max_pages:
                    break

                if args.until_date is not None:
                    if last_tweet_date < args.until_date:
                        break

                params = params.model_copy(update={"cursor": response.next_cursor})
                page += 1

    await asyncio.gather(*write_tasks)
    print(f"\nDone. {tweet_count} tweets → {tweets_path}")

    # display total tweets, maxdate, mindate
    df = pd.read_json(tweets_path, lines=True)
    df["createdAt"] = pd.to_datetime(df["createdAt"], format="%a %b %d %H:%M:%S %z %Y")

    total_tweets = len(df)
    maxdate = df["createdAt"].max().strftime("%Y-%m-%d")
    mindate = df["createdAt"].min().strftime("%Y-%m-%d")

    print(
        f"\nTotal tweets {run_id}: {total_tweets} tweets, Maxdate:  {maxdate}, Mindate: {mindate}"
    )


def build_params():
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

    return parser


if __name__ == "__main__":
    parser = build_params()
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
