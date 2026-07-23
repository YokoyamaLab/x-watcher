from datetime import date, datetime, timezone
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from src.schema.tweet import Tweet


class TweetTimelineParams(BaseModel):
    userId: Optional[str] = None
    includeReplies: Optional[bool] = False
    includeParentTweet: Optional[bool] = False
    cursor: Optional[str] = None


class TweetSearchParams(BaseModel):
    query: str
    queryType: Literal["Latest", "Top"] = "Latest"
    cursor: Optional[str] = None


class TweetTimelineData(BaseModel):
    tweets: List[Tweet]


class TweetResponse(BaseModel):
    tweets: List[Tweet]
    has_next_page: bool
    next_cursor: Optional[str]
    status: Optional[str] = None
    code: Optional[int] = None
    msg: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def normalize_tweets(cls, v):
        if "data" in v and "tweets" not in v:
            v["tweets"] = v["data"]["tweets"]
        return v


class TweetSearchResponse(BaseModel):
    tweets: List[Tweet]
    has_next_page: bool
    next_cursor: str


class MyInfo(BaseModel):
    recharge_credits: int


class PageRecord(BaseModel):
    run_id: str
    page: int
    cursor: Optional[str]
    next_cursor: Optional[str]
    has_next_page: bool
    tweet_count: int
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    status: Optional[str] = None
    code: Optional[int] = None
    msg: Optional[str] = None
    user_id: Optional[str] = None
    include_replies: bool = False
    max_pages: Optional[int] = None
    until_date: Optional[date] = None
    ignore_credit_check: bool = False
