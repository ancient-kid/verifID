"""Adapter for Twibot-20 records.

A Twibot-20 record looks like::

    {
      "ID": "...",
      "profile": { "screen_name": "SHAQ ", "followers_count": "136 ", ... },
      "tweet": ["raw tweet text\\n", ...] | null,
      "neighbor": {...}, "domain": [...],
      "label": "1"   # "1" = bot/fake, "0" = human
    }

Every profile value is a trailing-spaced string using ``"None"`` for missing;
the shared :mod:`adapters.normalizer` handles that. Tweets are raw strings with
no timestamps or structured entities, so the resulting ``Post`` objects carry
text only — hashtags/mentions/urls are re-derived later by the feature
pipeline's shared tokenizer, keeping dataset and extension identical.

``neighbor`` and ``domain`` are intentionally ignored: the extension cannot
reproduce follower/following ID lists live, so any feature built on them would
create train/serve skew.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from adapters.base_adapter import BaseAdapter
from adapters.normalizer import (
    clean_optional_str,
    clean_text,
    parse_twitter_datetime,
    to_bool,
    to_optional_int,
)
from schemas.prediction import Label
from schemas.raw_profile import Platform, Post, Profile, RawProfile

__all__ = ["Twibot20Adapter", "DEFAULT_CRAWL_DATE"]

# Twibot-20 (Feng et al., CIKM 2021) was collected in 2020. account_age_days is
# computed relative to this snapshot so dataset ages align with live captures,
# which use their own extraction time. Overridable per adapter instance.
DEFAULT_CRAWL_DATE: datetime = datetime(2020, 9, 1, tzinfo=timezone.utc)

# Twibot-20 label encoding.
_BOT_LABEL = "1"
_HUMAN_LABEL = "0"


class Twibot20Adapter(BaseAdapter):
    """Convert Twibot-20 JSON records into ``RawProfile`` objects (and labels)."""

    def __init__(self, crawl_date: datetime = DEFAULT_CRAWL_DATE) -> None:
        """Initialize the adapter.

        Args:
            crawl_date: Snapshot timestamp used as the reference for
                ``account_age_days``. Defaults to the dataset's collection date.
        """
        self._crawl_date = crawl_date

    @property
    def platform(self) -> Platform:
        """Return the platform for Twibot-20 records (always X)."""
        return Platform.X

    def adapt(self, record: Mapping[str, Any]) -> RawProfile:
        """Convert one Twibot-20 record into a ``RawProfile``.

        Args:
            record: A single Twibot-20 entry.

        Returns:
            The equivalent ``RawProfile``.

        Raises:
            ValueError: If the record lacks a ``profile`` object.
        """
        profile_source = record.get("profile")
        if not isinstance(profile_source, Mapping):
            raise ValueError("Twibot-20 record is missing its 'profile' object.")

        return RawProfile(
            platform=self.platform,
            extracted_at=self._crawl_date,
            profile=self._build_profile(profile_source),
            posts=self._build_posts(record.get("tweet")),
        )

    def extract_label(self, record: Mapping[str, Any]) -> Label:
        """Read the ground-truth label from a Twibot-20 record.

        Args:
            record: A single Twibot-20 entry.

        Returns:
            :attr:`Label.BOT` for label "1", :attr:`Label.HUMAN` for "0".

        Raises:
            ValueError: If the label is absent or unrecognized.
        """
        raw_label = clean_text(record.get("label"))
        if raw_label == _BOT_LABEL:
            return Label.BOT
        if raw_label == _HUMAN_LABEL:
            return Label.HUMAN
        raise ValueError(f"Unrecognized Twibot-20 label: {raw_label!r}")

    def adapt_with_label(
        self, record: Mapping[str, Any]
    ) -> tuple[RawProfile, Label]:
        """Convert a record and read its label in one call.

        Args:
            record: A single Twibot-20 entry.

        Returns:
            A ``(RawProfile, Label)`` pair for supervised training.
        """
        return self.adapt(record), self.extract_label(record)

    def _build_profile(self, source: Mapping[str, Any]) -> Profile:
        """Map a Twibot-20 ``profile`` object onto the shared ``Profile`` schema.

        Args:
            source: The record's ``profile`` sub-object.

        Returns:
            The populated ``Profile``.
        """
        return Profile(
            username=clean_text(source.get("screen_name")),
            display_name=clean_text(source.get("name")),
            bio=clean_text(source.get("description")),
            verified=to_bool(source.get("verified")),
            followers=to_optional_int(source.get("followers_count")),
            following=to_optional_int(source.get("friends_count")),
            total_posts=to_optional_int(source.get("statuses_count")),
            listed_count=to_optional_int(source.get("listed_count")),
            account_created_at=parse_twitter_datetime(source.get("created_at")),
            avatar_url=clean_optional_str(source.get("profile_image_url_https")),
            default_profile=to_bool(source.get("default_profile")),
            default_profile_image=to_bool(source.get("default_profile_image")),
        )

    @staticmethod
    def _build_posts(tweets: Any) -> list[Post]:
        """Convert Twibot-20's raw tweet strings into text-only ``Post`` objects.

        Args:
            tweets: The record's ``tweet`` value: a list of raw strings, or
                ``None`` for accounts with no captured tweets.

        Returns:
            One ``Post`` per non-empty tweet string, text only.
        """
        if not isinstance(tweets, list):
            return []
        posts: list[Post] = []
        for tweet in tweets:
            text = clean_text(tweet)
            if text:
                posts.append(Post(text=text))
        return posts
