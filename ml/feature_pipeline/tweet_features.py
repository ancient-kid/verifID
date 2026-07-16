"""Tweet-features stage: structural statistics over the captured posts.

These are ratios and means, which stay comparable across the two sources'
different capture sizes (Twibot is subsampled to the extension's window during
dataset preparation). ``tweets_captured`` is intentionally *not* a feature: it
reflects the collection method, not the account.
"""

from __future__ import annotations

from collections import Counter

from feature_pipeline.base_stage import FeatureStage, collect_post_texts
from feature_pipeline.tokenizer import (
    find_external_urls,
    find_hashtags,
    find_mentions,
    normalize_for_dedup,
)
from registry.feature_registry import PipelineStage
from schemas.raw_profile import RawProfile

__all__ = ["TweetFeatureStage"]

_EMPTY: dict[str, float] = {
    "average_tweet_length": 0.0,
    "url_ratio": 0.0,
    "mention_ratio": 0.0,
    "hashtag_ratio": 0.0,
    "duplicate_tweet_ratio": 0.0,
}


class TweetFeatureStage(FeatureStage):
    """Compute per-tweet structural ratios and mean length."""

    @property
    def stage(self) -> PipelineStage:
        """Return the tweet-features stage identifier."""
        return PipelineStage.TWEET

    def compute(self, profile: RawProfile) -> dict[str, float]:
        """Compute tweet features for a single account.

        Args:
            profile: The profile to featurize.

        Returns:
            Mapping of the five tweet-stage feature names to values. All zero
            when the account has no captured posts.
        """
        texts = collect_post_texts(profile)
        count = len(texts)
        if count == 0:
            return dict(_EMPTY)

        total_length = sum(len(text) for text in texts)
        with_url = sum(1 for text in texts if find_external_urls(text))
        with_mention = sum(1 for text in texts if find_mentions(text))
        with_hashtag = sum(1 for text in texts if find_hashtags(text))
        return {
            "average_tweet_length": total_length / count,
            "url_ratio": with_url / count,
            "mention_ratio": with_mention / count,
            "hashtag_ratio": with_hashtag / count,
            "duplicate_tweet_ratio": self._duplicate_ratio(texts),
        }

    @staticmethod
    def _duplicate_ratio(texts: list[str]) -> float:
        """Fraction of posts that are exact duplicates of an earlier post.

        A group of ``k`` identical posts contributes ``k - 1`` duplicates.

        Args:
            texts: Non-empty post texts.

        Returns:
            Duplicate count divided by total post count, in [0, 1).
        """
        groups = Counter(normalize_for_dedup(text) for text in texts)
        duplicates = sum(size - 1 for size in groups.values() if size > 1)
        return duplicates / len(texts)
