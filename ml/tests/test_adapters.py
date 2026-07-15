"""Tests for the normalizer and the two adapters.

Uses small synthetic records (no dependency on the large dataset files) that
reproduce Twibot-20's trailing-space / ``"None"`` quirks and the extension's
compact-number / join-hint quirks.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from adapters import ExtensionAdapter, Twibot20Adapter
from adapters.normalizer import (
    clean_optional_str,
    clean_text,
    parse_compact_number,
    parse_joined_hint,
    parse_twitter_datetime,
    to_bool,
    to_optional_int,
)
from schemas.prediction import Label
from schemas.raw_profile import Platform


# --------------------------- normalizer ------------------------------------
def test_clean_text_strips_and_nullifies() -> None:
    assert clean_text("SHAQ ") == "SHAQ"
    assert clean_text("None ") == ""
    assert clean_text(None) == ""


def test_clean_optional_str_returns_none_for_missing() -> None:
    assert clean_optional_str("https://x/a ") == "https://x/a"
    assert clean_optional_str("None ") is None
    assert clean_optional_str("") is None


def test_to_bool_handles_string_encodings() -> None:
    assert to_bool("True ") is True
    assert to_bool("False ") is False
    assert to_bool(True) is True
    assert to_bool("None ") is False


def test_to_optional_int_parses_and_nullifies() -> None:
    assert to_optional_int("136 ") == 136
    assert to_optional_int("1,234 ") == 1234
    assert to_optional_int("None ") is None
    assert to_optional_int(59) == 59


def test_parse_compact_number() -> None:
    assert parse_compact_number("70.6M") == 70_600_000
    assert parse_compact_number("1.5k") == 1_500
    assert parse_compact_number("2,935") == 2_935
    assert parse_compact_number(59) == 59
    assert parse_compact_number("None") is None


def test_parse_twitter_datetime_is_locale_independent() -> None:
    parsed = parse_twitter_datetime("Tue Feb 04 12:13:10 +0000 2020 ")
    assert parsed == datetime(2020, 2, 4, 12, 13, 10, tzinfo=timezone.utc)
    assert parse_twitter_datetime("None ") is None
    assert parse_twitter_datetime("garbage") is None


def test_parse_joined_hint() -> None:
    parsed = parse_joined_hint("Joined September 2009")
    assert parsed == datetime(2009, 9, 1, tzinfo=timezone.utc)
    assert parse_joined_hint("May 2011") == datetime(2011, 5, 1, tzinfo=timezone.utc)
    assert parse_joined_hint("") is None


# --------------------------- Twibot-20 adapter -----------------------------
def _twibot_record() -> dict:
    """Return a synthetic Twibot-20 record mirroring the real field quirks."""
    return {
        "ID": "42",
        "profile": {
            "screen_name": "sunnyhowlader5 ",
            "name": "Sunny Howlader ",
            "description": "None ",
            "verified": "False ",
            "followers_count": "136 ",
            "friends_count": "928 ",
            "statuses_count": "99 ",
            "listed_count": "0 ",
            "created_at": "Tue Feb 04 12:13:10 +0000 2020 ",
            "profile_image_url_https": "https://pbs.twimg.com/x.jpg ",
            "default_profile": "True ",
            "default_profile_image": "False ",
        },
        "tweet": ["hello world\n", "  ", "second tweet\n"],
        "neighbor": {"following": ["1"], "follower": ["2"]},
        "domain": ["Politics"],
        "label": "0",
    }


def test_twibot_adapter_maps_fields_and_cleans() -> None:
    raw, label = Twibot20Adapter().adapt_with_label(_twibot_record())
    profile = raw.profile
    assert raw.platform is Platform.X
    assert profile.username == "sunnyhowlader5"  # trailing space stripped
    assert profile.bio == ""  # "None" -> empty
    assert profile.verified is False
    assert profile.followers == 136
    assert profile.following == 928
    assert profile.total_posts == 99
    assert profile.listed_count == 0
    assert profile.default_profile is True
    assert profile.account_created_at.year == 2020
    assert label is Label.HUMAN


def test_twibot_adapter_drops_empty_tweets() -> None:
    raw = Twibot20Adapter().adapt(_twibot_record())
    # The whitespace-only middle tweet is dropped; two remain, text only.
    assert [p.text for p in raw.posts] == ["hello world", "second tweet"]
    assert raw.posts[0].timestamp is None and raw.posts[0].hashtags == []


def test_twibot_adapter_snapshot_is_crawl_date() -> None:
    raw = Twibot20Adapter().adapt(_twibot_record())
    assert raw.extracted_at.year == 2020


def test_twibot_adapter_handles_null_tweets() -> None:
    record = _twibot_record()
    record["tweet"] = None
    assert Twibot20Adapter().adapt(record).posts == []


def test_twibot_adapter_rejects_missing_profile() -> None:
    with pytest.raises(ValueError):
        Twibot20Adapter().adapt({"label": "1"})


def test_twibot_adapter_rejects_bad_label() -> None:
    record = _twibot_record()
    record["label"] = "7"
    with pytest.raises(ValueError):
        Twibot20Adapter().extract_label(record)


# --------------------------- extension adapter -----------------------------
def test_extension_adapter_dom_only_capture() -> None:
    capture = {
        "platform": "x",
        "extractedAt": "2026-07-15T08:43:02.897Z",
        "profile": {
            "username": "imVkohli",
            "displayName": "Virat Kohli",
            "bio": "A proud husband and father",
            "verified": True,
            "followers": None,
            "following": 59,
            "avatarUrl": "https://pbs.twimg.com/x.jpg",
            "joinedHint": "Joined September 2009",
        },
        "posts": [{"text": "hi", "hasMedia": True}],
        "signals": {"postsCaptured": 1},
        "debug": {"title": "x"},
    }
    raw = ExtensionAdapter().adapt(capture)
    assert raw.profile.following == 59
    assert raw.profile.followers is None  # unresolved DOM value stays null
    assert raw.profile.account_created_at.year == 2009  # joinedHint fallback
    assert raw.extracted_at.year == 2026
    assert len(raw.posts) == 1 and raw.posts[0].has_media is True


def test_extension_adapter_api_wired_capture() -> None:
    capture = {
        "platform": "x",
        "extractedAt": "2026-07-15T08:43:02.897Z",
        "profile": {
            "username": "imVkohli",
            "followers": "70.6M",  # compact string from DOM
            "following": 59,
            "totalPosts": 2935,
            "listedCount": 4200,
            "defaultProfile": False,
            "defaultProfileImage": False,
            "accountCreatedAt": "2009-09-01T00:00:00Z",
        },
        "posts": [],
    }
    profile = ExtensionAdapter().adapt(capture).profile
    assert profile.followers == 70_600_000
    assert profile.total_posts == 2935
    assert profile.listed_count == 4200
    assert profile.account_created_at.year == 2009


def test_extension_adapter_rejects_missing_profile() -> None:
    with pytest.raises(ValueError):
        ExtensionAdapter().adapt({"platform": "x"})


def test_both_adapters_emit_same_schema() -> None:
    """A Twibot and an extension record must yield structurally identical types."""
    twibot = Twibot20Adapter().adapt(_twibot_record())
    extension = ExtensionAdapter().adapt(
        {"platform": "x", "extractedAt": "2026-07-15T00:00:00Z",
         "profile": {"username": "a"}, "posts": []}
    )
    assert type(twibot) is type(extension)
    assert type(twibot).model_fields.keys() == type(extension).model_fields.keys()
