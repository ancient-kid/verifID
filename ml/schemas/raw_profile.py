"""The ``RawProfile`` schema: the single input contract for the ML pipeline.

Both data sources converge on this object before any feature engineering runs:

    Twibot-20 JSON --(twibot20_adapter)--\\
                                          >-- RawProfile -- feature pipeline
    Chrome extension --(extension_adapter)/

The feature pipeline is forbidden from knowing which source produced a given
``RawProfile``. Therefore this schema must be expressible identically from both
the dataset and the live extension. Field names intentionally mirror the JSON
keys the extension emits (camelCase for profile/post fields), exposed to Python
code as snake_case via aliases so the extension's JSON can be validated with no
remapping.

Nullability policy: the numeric account fields and the creation date are typed
as optional here so the schema is a faithful, always-constructible container
and validation stays at the edge. The project's design contract is that a valid
capture *does* populate them (the extension sources them from X's API object,
and Twibot always has them); enforcing "must be present" is the job of the
adapters/collectors, not this schema. The feature pipeline still handles a
missing value defensively per the registry bounds.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt

__all__ = ["Platform", "Post", "Profile", "RawProfile"]


class Platform(str, Enum):
    """Social platform a profile was captured from.

    Phase 1 supports X only. ``REDDIT`` is declared now so the Phase 2 seam
    (add ``redditCollector.js`` + ``reddit_adapter.py``) requires no schema
    change.
    """

    X = "x"
    REDDIT = "reddit"


class Post(BaseModel):
    """A single captured post/tweet.

    The structured ``hashtags``/``mentions``/``urls`` lists are carried for
    convenience and debugging only. The feature pipeline re-derives these from
    ``text`` using one shared tokenizer so that the dataset (whose tweets are
    raw strings) and the extension produce identical values. Never treat these
    lists as the authoritative feature source.

    ``timestamp`` and ``has_media`` are unavailable for Twibot-20 tweets and so
    must never back a model feature; they exist for the extension side and for
    future phases.
    """

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    text: str = Field(default="", description="Raw post text.")
    timestamp: datetime | None = Field(
        default=None, description="Post time; None when the source lacks it."
    )
    hashtags: list[str] = Field(
        default_factory=list, description="Convenience only; not authoritative."
    )
    mentions: list[str] = Field(
        default_factory=list, description="Convenience only; not authoritative."
    )
    urls: list[str] = Field(
        default_factory=list, description="Convenience only; not authoritative."
    )
    has_media: bool | None = Field(
        default=None,
        alias="hasMedia",
        description="Whether the post embeds media; None when unknown.",
    )


class Profile(BaseModel):
    """Account-level fields shared by every source.

    The three flags/counts sourced from X's API object (``listed_count``,
    ``default_profile``, ``default_profile_image``) are required by the feature
    contract; see the module docstring for the nullability policy on the
    optional numeric fields.
    """

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    username: str = Field(default="", description="Account handle (screen name).")
    display_name: str = Field(
        default="", alias="displayName", description="Human-readable display name."
    )
    bio: str = Field(default="", description="Profile description/bio text.")
    verified: bool = Field(default=False, description="Verified badge present.")

    followers: NonNegativeInt | None = Field(
        default=None, description="Follower count; populated by a valid capture."
    )
    following: NonNegativeInt | None = Field(
        default=None, description="Following/friends count."
    )
    total_posts: NonNegativeInt | None = Field(
        default=None,
        alias="totalPosts",
        description="Lifetime post count (statuses_count).",
    )
    listed_count: NonNegativeInt | None = Field(
        default=None,
        alias="listedCount",
        description="Number of public lists the account is on.",
    )
    account_created_at: datetime | None = Field(
        default=None,
        alias="accountCreatedAt",
        description="Account creation time; drives account_age_days.",
    )
    avatar_url: str | None = Field(
        default=None, alias="avatarUrl", description="Custom avatar URL if any."
    )
    default_profile: bool = Field(
        default=False,
        alias="defaultProfile",
        description="Still using the default profile theme.",
    )
    default_profile_image: bool = Field(
        default=False,
        alias="defaultProfileImage",
        description="Still using the default avatar.",
    )


class RawProfile(BaseModel):
    """The complete, source-agnostic input to the feature pipeline.

    ``extracted_at`` is the snapshot date at which the account was observed. It
    is required because ``account_age_days`` is computed relative to it: the
    extension supplies its live capture time, the Twibot-20 adapter supplies the
    dataset crawl date. Using a per-record snapshot keeps the age distributions
    of the two sources aligned.
    """

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    platform: Platform = Field(description="Source platform.")
    extracted_at: datetime = Field(
        alias="extractedAt",
        description="Snapshot time; the reference date for account_age_days.",
    )
    profile: Profile = Field(description="Account-level fields.")
    posts: list[Post] = Field(
        default_factory=list, description="Recent captured posts, newest first."
    )
