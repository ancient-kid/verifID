"""Adapter for live captures from the Chrome extension.

The extension emits JSON whose keys already mirror ``RawProfile`` (camelCase
profile/post fields). This adapter still exists rather than a bare
``model_validate`` because live data needs light normalization the dataset does
not:

    * counts may arrive as compact strings (``"70.6M"``) instead of integers;
    * the account creation date may be a precise ISO timestamp (from the
      captured X API object) *or* only a coarse ``"Joined September 2009"``
      header hint — the former is preferred, the latter is a fallback;
    * the raw capture carries extra fields (``signals``, ``debug``,
      ``profileLinks``) that must be ignored.

The account-flag/count fields sourced from X's API object (``totalPosts``,
``listedCount``/``listed_count``, ``defaultProfile``, ``defaultProfileImage``)
are read when present so a fully wired capture matches the Twibot feature set.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from adapters.base_adapter import BaseAdapter
from adapters.normalizer import (
    clean_optional_str,
    clean_text,
    parse_compact_number,
    parse_joined_hint,
    to_bool,
)
from schemas.raw_profile import Platform, Post, Profile, RawProfile

__all__ = ["ExtensionAdapter"]


class ExtensionAdapter(BaseAdapter):
    """Convert a live extension capture into a ``RawProfile``."""

    @property
    def platform(self) -> Platform:
        """Return the platform for extension captures (Phase 1: always X)."""
        return Platform.X

    def adapt(self, record: Mapping[str, Any]) -> RawProfile:
        """Convert one extension capture into a ``RawProfile``.

        Args:
            record: The capture object produced by the extension.

        Returns:
            The equivalent ``RawProfile``.

        Raises:
            ValueError: If the capture lacks a ``profile`` object.
        """
        profile_source = record.get("profile")
        if not isinstance(profile_source, Mapping):
            raise ValueError("Extension capture is missing its 'profile' object.")

        return RawProfile(
            platform=self._resolve_platform(record.get("platform")),
            extracted_at=self._resolve_extracted_at(record.get("extractedAt")),
            profile=self._build_profile(profile_source),
            posts=self._build_posts(record.get("posts")),
        )

    @staticmethod
    def _resolve_platform(value: Any) -> Platform:
        """Resolve the capture's platform, defaulting to X.

        Args:
            value: The raw ``platform`` field.

        Returns:
            The parsed :class:`Platform`; X if missing/unknown.
        """
        token = clean_text(value).lower()
        try:
            return Platform(token)
        except ValueError:
            return Platform.X

    @staticmethod
    def _resolve_extracted_at(value: Any) -> datetime:
        """Resolve the snapshot time, defaulting to now if absent.

        ``extracted_at`` anchors ``account_age_days``; a real capture always
        includes it, but we tolerate its absence rather than reject the record.

        Args:
            value: The raw ``extractedAt`` field.

        Returns:
            A timezone-aware snapshot datetime.
        """
        if isinstance(value, datetime):
            return value
        text = clean_text(value)
        if text:
            try:
                return datetime.fromisoformat(text.replace("Z", "+00:00"))
            except ValueError:
                pass
        return datetime.now(timezone.utc)

    def _build_profile(self, source: Mapping[str, Any]) -> Profile:
        """Map an extension ``profile`` object onto the shared ``Profile`` schema.

        Args:
            source: The capture's ``profile`` sub-object.

        Returns:
            The populated ``Profile``.
        """
        return Profile(
            username=clean_text(source.get("username")),
            display_name=clean_text(source.get("displayName")),
            bio=clean_text(source.get("bio")),
            verified=to_bool(source.get("verified")),
            followers=parse_compact_number(source.get("followers")),
            following=parse_compact_number(source.get("following")),
            total_posts=parse_compact_number(source.get("totalPosts")),
            listed_count=parse_compact_number(
                source.get("listed_count", source.get("listedCount"))
            ),
            account_created_at=self._resolve_created_at(source),
            avatar_url=clean_optional_str(source.get("avatarUrl")),
            default_profile=to_bool(
                source.get("default_profile", source.get("defaultProfile"))
            ),
            default_profile_image=to_bool(
                source.get(
                    "default_profile_image", source.get("defaultProfileImage")
                )
            ),
        )

    @staticmethod
    def _resolve_created_at(source: Mapping[str, Any]) -> datetime | None:
        """Resolve account creation time, preferring the precise API timestamp.

        Args:
            source: The capture's ``profile`` sub-object.

        Returns:
            The creation datetime from ``accountCreatedAt`` if present and
            parseable, otherwise parsed from the ``joinedHint`` header, else
            ``None``.
        """
        iso_value = clean_text(source.get("accountCreatedAt"))
        if iso_value:
            try:
                return datetime.fromisoformat(iso_value.replace("Z", "+00:00"))
            except ValueError:
                pass
        return parse_joined_hint(source.get("joinedHint"))

    @staticmethod
    def _build_posts(posts: Any) -> list[Post]:
        """Convert extension post objects into ``Post`` models.

        The structured hashtag/mention/url lists are carried through but remain
        non-authoritative; the feature pipeline re-derives them from ``text``.

        Args:
            posts: The capture's ``posts`` list.

        Returns:
            One ``Post`` per capture entry.
        """
        if not isinstance(posts, list):
            return []
        return [
            Post.model_validate(entry)
            for entry in posts
            if isinstance(entry, Mapping)
        ]
