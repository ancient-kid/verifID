"""Text-features stage: lexical statistics over combined tweet text."""

from __future__ import annotations

from feature_pipeline.base_stage import FeatureStage, collect_post_texts
from feature_pipeline.tokenizer import count_emoji, word_tokens
from registry.feature_registry import PipelineStage
from schemas.raw_profile import RawProfile

__all__ = ["TextFeatureStage"]

_EMPTY: dict[str, float] = {
    "vocabulary_diversity": 0.0,
    "emoji_ratio": 0.0,
    "average_word_length": 0.0,
}


class TextFeatureStage(FeatureStage):
    """Compute vocabulary diversity, emoji density, and mean word length."""

    @property
    def stage(self) -> PipelineStage:
        """Return the text-features stage identifier."""
        return PipelineStage.TEXT

    def compute(self, profile: RawProfile) -> dict[str, float]:
        """Compute text features for a single account.

        Args:
            profile: The profile to featurize.

        Returns:
            Mapping of the three text-stage feature names to values. All zero
            when the account has no captured posts.
        """
        texts = collect_post_texts(profile)
        if not texts:
            return dict(_EMPTY)

        tokens = [token for text in texts for token in word_tokens(text)]
        total_characters = sum(len(text) for text in texts)
        emoji_characters = sum(count_emoji(text) for text in texts)
        return {
            "vocabulary_diversity": self._type_token_ratio(tokens),
            "emoji_ratio": self._safe_ratio(emoji_characters, total_characters),
            "average_word_length": self._mean_token_length(tokens),
        }

    @staticmethod
    def _type_token_ratio(tokens: list[str]) -> float:
        """Unique tokens divided by total tokens.

        Args:
            tokens: All word tokens across the account's posts.

        Returns:
            Type/token ratio in (0, 1], or 0 when there are no tokens.
        """
        if not tokens:
            return 0.0
        return len(set(tokens)) / len(tokens)

    @staticmethod
    def _mean_token_length(tokens: list[str]) -> float:
        """Mean character length of the word tokens.

        Args:
            tokens: All word tokens across the account's posts.

        Returns:
            Mean token length, or 0 when there are no tokens.
        """
        if not tokens:
            return 0.0
        return sum(len(token) for token in tokens) / len(tokens)

    @staticmethod
    def _safe_ratio(numerator: int, denominator: int) -> float:
        """Return ``numerator / denominator``, or 0 when the denominator is 0.

        Args:
            numerator: The dividend.
            denominator: The divisor.

        Returns:
            The ratio, or 0.0 when undefined.
        """
        if denominator == 0:
            return 0.0
        return numerator / denominator
