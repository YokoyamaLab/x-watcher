from datetime import date, datetime, timezone
from pydantic import BaseModel, Field
from typing import List, Optional

from src.schema.tweet import Tweet


class TweetTimelineParams(BaseModel):
    userId: Optional[str] = None
    includeReplies: Optional[bool] = False
    includeParentTweet: Optional[bool] = False
    cursor: Optional[str] = None


class TweetTimelineData(BaseModel):
    tweets: List[Tweet]


class Response(BaseModel):
    status: str
    code: int
    msg: str
    data: TweetTimelineData
    has_next_page: bool
    next_cursor: str


class MyInfo(BaseModel):
    recharge_credits: int


class PageRecord(BaseModel):
    run_id: str
    page: int
    cursor: Optional[str]
    next_cursor: str
    has_next_page: bool
    status: str
    code: int
    msg: str
    tweet_count: int
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    user_id: Optional[str] = None
    include_replies: bool = False
    max_pages: Optional[int] = None
    until_date: Optional[date] = None
    ignore_credit_check: bool = False
