from __future__ import annotations

from pydantic import BaseModel
from typing import Optional, List, Any


class Author(BaseModel):
    type: str
    userName: str
    url: str
    twitterUrl: str
    id: str
    name: str
    isVerified: bool
    isBlueVerified: bool
    verifiedType: Optional[str]
    profilePicture: str
    coverPicture: str
    description: str
    location: Optional[str]
    followers: int
    following: int
    status: str
    canDm: bool
    canMediaTag: bool
    createdAt: str
    entities: dict
    fastFollowersCount: int
    favouritesCount: int
    hasCustomTimelines: bool
    isTranslator: bool
    mediaCount: int
    statusesCount: int
    withheldInCountries: List[str]
    affiliatesHighlightedLabel: dict
    possiblySensitive: bool
    pinnedTweetIds: List[str]
    profile_bio: dict
    isAutomated: bool
    automatedBy: Optional[str]
    # Fields present for unavailable/suspended accounts
    unavailable: Optional[bool] = None
    unavailableReason: Optional[str] = None
    message: Optional[str] = None


class Tweet(BaseModel):
    type: str
    id: str
    url: str
    twitterUrl: str
    text: str
    source: str
    retweetCount: int
    replyCount: int
    likeCount: int
    quoteCount: int
    viewCount: int
    createdAt: str
    lang: Optional[str]
    bookmarkCount: int
    isReply: bool
    inReplyToId: Optional[str]
    conversationId: Optional[str]
    displayTextRange: List[int]
    inReplyToUserId: Optional[str]
    inReplyToUsername: Optional[str]
    author: Author
    extendedEntities: dict
    card: Optional[Any]
    place: dict
    entities: dict
    quoted_tweet: Optional[Tweet]
    retweeted_tweet: Optional[Tweet]
    isLimitedReply: bool = False
    communityInfo: Optional[Any] = None
    article: Optional[Any]


Tweet.model_rebuild()
