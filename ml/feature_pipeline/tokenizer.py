"""Shared, deterministic text tokenizer for tweet-derived features.

This module is the single place entities and word tokens are extracted from
post text. Both the Twibot-20 side (raw tweet strings) and the extension side
run this exact code, so hashtag/mention/url/word counts are identical
regardless of source — the extension's own JS-parsed entity lists are never
used for features.

Emoji detection uses a fixed Unicode-range regex rather than an external emoji
package on purpose: a pinned regex yields byte-identical counts on every host,
whereas a library's counts can drift with its bundled data version and quietly
introduce train/serve skew.
"""

from __future__ import annotations

import re
import string

__all__ = [
    "find_urls",
    "find_external_urls",
    "find_mentions",
    "find_hashtags",
    "word_tokens",
    "count_emoji",
    "normalize_for_dedup",
]

_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_TCO_RE = re.compile(r"https?://t\.co/\S+", re.IGNORECASE)
_MENTION_RE = re.compile(r"@(\w+)")
_HASHTAG_RE = re.compile(r"#(\w+)")
_WHITESPACE_RE = re.compile(r"\s+")

# Punctuation stripped from token edges. Whitespace tokenization plus edge
# stripping is used instead of a ``\w+`` regex because ``\w`` excludes Unicode
# combining marks (category Mn), which shatters Indic-script words (e.g.
# Bengali) — common in Twibot-20 — into meaningless fragments. Includes ASCII
# punctuation plus frequent Unicode punctuation (Bengali danda, quotes, dashes).
_EDGE_PUNCTUATION = string.punctuation + "।॥…“”‘’—–·•«»¿¡"

# Fixed emoji ranges: emoticons, misc symbols & pictographs, dingbats, transport,
# regional-indicator flags, and variation selectors. Pinned for reproducibility.
_EMOJI_RE = re.compile(
    "["
    "\U0001f300-\U0001faff"
    "\U0001f000-\U0001f0ff"
    "\U00002600-\U000027bf"
    "\U00002b00-\U00002bff"
    "\U00002300-\U000023ff"
    "\U0001f1e6-\U0001f1ff"
    "\U0000fe00-\U0000fe0f"
    "]"
)


def find_urls(text: str) -> list[str]:
    """Return all HTTP(S) URLs in the text.

    Args:
        text: Raw post text.

    Returns:
        List of matched URL substrings, in order of appearance.
    """
    return _URL_RE.findall(text)


def find_external_urls(text: str) -> list[str]:
    """Return HTTP(S) URLs excluding Twitter's own ``t.co`` shortlinks.

    Twitter wraps every media attachment and link in a ``t.co`` redirect, so
    raw ``find_urls`` conflates "user posted a spam link" with "user attached
    an image".  This variant filters those out, leaving only non-Twitter URLs
    that indicate deliberate external linking.

    Args:
        text: Raw post text.

    Returns:
        List of non-``t.co`` URL substrings, in order of appearance.
    """
    return [url for url in _URL_RE.findall(text) if not _TCO_RE.match(url)]

def find_mentions(text: str) -> list[str]:
    """Return all @mention handles in the text (without the ``@``).

    Args:
        text: Raw post text.

    Returns:
        List of mention handles, in order of appearance.
    """
    return _MENTION_RE.findall(text)


def find_hashtags(text: str) -> list[str]:
    """Return all #hashtags in the text (without the ``#``).

    Args:
        text: Raw post text.

    Returns:
        List of hashtag terms, in order of appearance.
    """
    return _HASHTAG_RE.findall(text)


def word_tokens(text: str) -> list[str]:
    """Tokenize text into lowercased word tokens, excluding URLs.

    URLs are stripped first so their random path segments do not pollute
    vocabulary and word-length statistics. Tokenization splits on whitespace
    and strips edge punctuation, keeping words intact across scripts — including
    Indic scripts whose combining marks a ``\\w`` regex would break apart.

    Args:
        text: Raw post text.

    Returns:
        List of lowercased word tokens, in order of appearance.
    """
    without_urls = _URL_RE.sub(" ", text)
    tokens: list[str] = []
    for chunk in without_urls.split():
        token = chunk.strip(_EDGE_PUNCTUATION).lower()
        if token:
            tokens.append(token)
    return tokens


def count_emoji(text: str) -> int:
    """Count emoji characters in the text.

    Args:
        text: Raw post text.

    Returns:
        Number of characters matching the pinned emoji ranges.
    """
    return len(_EMOJI_RE.findall(text))


def normalize_for_dedup(text: str) -> str:
    """Normalize text for exact-duplicate detection.

    Lowercases, removes URLs (which vary per post even in templated spam), and
    collapses whitespace so that near-identical reposts hash together.

    Args:
        text: Raw post text.

    Returns:
        A normalized key suitable for grouping duplicate posts.
    """
    without_urls = _URL_RE.sub(" ", text).lower()
    return _WHITESPACE_RE.sub(" ", without_urls).strip()
