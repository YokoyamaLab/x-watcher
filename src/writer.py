import asyncio
from pathlib import Path

from src.schema.api import PageRecord, TweetResponse

WRITE_LOCK = asyncio.Lock()


async def write_record(
    args, response: TweetResponse, tw_writer: Path, tr_writer: Path, **kwargs
):
    async with WRITE_LOCK:
        for tweet in response.tweets:
            tw_writer.write(tweet.model_dump_json() + "\n")

        record = PageRecord(
            run_id=kwargs.get("run_id"),
            page=kwargs.get("page"),
            cursor=kwargs.get("cursor"),
            next_cursor=response.next_cursor,
            has_next_page=response.has_next_page,
            tweet_count=len(response.tweets),
            # status=response.status,
            # code=response.code,
            # msg=response.msg,
            # user_id=args.user_id,
            # include_replies=args.include_replies,
            # max_pages=args.max_pages,
            # until_date=args.until_date,
            # ignore_credit_check=args.ignore_credit_check,
        )
        tr_writer.write(record.model_dump_json() + "\n")

        tw_writer.flush()
        tr_writer.flush()
