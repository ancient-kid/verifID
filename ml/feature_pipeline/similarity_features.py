"""Similarity-features stage: cross-tweet repetition.

Templated/spam accounts post many near-identical tweets, giving high mean
pairwise similarity. Human timelines are more varied. Similarity is a bag-of-
words cosine averaged over all unique post pairs.
"""

from __future__ import annotations

from collections import Counter
from itertools import combinations
from math import sqrt

from feature_pipeline.base_stage import FeatureStage, collect_post_texts
from feature_pipeline.tokenizer import word_tokens
from registry.feature_registry import PipelineStage
from schemas.raw_profile import RawProfile

__all__ = ["SimilarityFeatureStage"]


class SimilarityFeatureStage(FeatureStage):
    """Compute mean pairwise textual similarity across captured posts."""

    @property
    def stage(self) -> PipelineStage:
        """Return the similarity-features stage identifier."""
        return PipelineStage.SIMILARITY

    def compute(self, profile: RawProfile) -> dict[str, float]:
        """Compute the similarity feature for a single account.

        Args:
            profile: The profile to featurize.

        Returns:
            Mapping with ``tweet_similarity``. Zero when fewer than two posts
            are available (no pair to compare).
        """
        texts = collect_post_texts(profile)
        return {"tweet_similarity": self._mean_pairwise_similarity(texts)}

    @classmethod
    def _mean_pairwise_similarity(cls, texts: list[str]) -> float:
        """Average bag-of-words cosine similarity over all post pairs.

        Args:
            texts: Non-empty post texts.

        Returns:
            Mean cosine similarity in [0, 1]; 0 when there are fewer than two
            posts.
        """
        if len(texts) < 2:
            return 0.0
        vectors = [Counter(word_tokens(text)) for text in texts]
        similarities = [
            cls._cosine(left, right) for left, right in combinations(vectors, 2)
        ]
        return sum(similarities) / len(similarities)

    @staticmethod
    def _cosine(left: Counter, right: Counter) -> float:
        """Cosine similarity between two token-count vectors.

        Args:
            left: Token counts for the first post.
            right: Token counts for the second post.

        Returns:
            Cosine similarity in [0, 1]; 0 if either vector is empty.
        """
        if not left or not right:
            return 0.0
        shared = set(left) & set(right)
        dot = sum(left[token] * right[token] for token in shared)
        if dot == 0:
            return 0.0
        left_norm = sqrt(sum(value * value for value in left.values()))
        right_norm = sqrt(sum(value * value for value in right.values()))
        return dot / (left_norm * right_norm)
