"""The feature-stage interface.

Each stage computes exactly the subset of features the registry assigns to its
:class:`~registry.feature_registry.PipelineStage`, and nothing else. Stages are
pure functions of a ``RawProfile``: no I/O, no shared mutable state, no
knowledge of the data source. The :class:`~feature_pipeline.feature_builder.FeatureBuilder`
enforces that each stage returns precisely its assigned feature names.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from registry.feature_registry import PipelineStage, names_for_stage
from schemas.raw_profile import RawProfile

__all__ = ["FeatureStage", "collect_post_texts"]


def collect_post_texts(profile: RawProfile) -> list[str]:
    """Return the non-empty post texts of a profile, preserving order.

    Shared by the tweet, text, and similarity stages so they all operate on the
    same set of posts.

    Args:
        profile: The profile whose posts to read.

    Returns:
        List of post texts with empty/whitespace-only entries removed.
    """
    return [post.text for post in profile.posts if post.text and post.text.strip()]


class FeatureStage(ABC):
    """Abstract base for one stage of the feature pipeline."""

    @property
    @abstractmethod
    def stage(self) -> PipelineStage:
        """Return the pipeline stage this class implements."""
        raise NotImplementedError

    @abstractmethod
    def compute(self, profile: RawProfile) -> dict[str, float]:
        """Compute this stage's features for a single profile.

        Args:
            profile: The source-agnostic profile to featurize.

        Returns:
            Mapping of feature name to numeric value, containing exactly the
            names this stage is responsible for.
        """
        raise NotImplementedError

    def expected_names(self) -> tuple[str, ...]:
        """Return the feature names this stage must produce, per the registry.

        Returns:
            Ordered tuple of feature names assigned to this stage.
        """
        return names_for_stage(self.stage)
