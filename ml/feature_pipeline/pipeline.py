"""The feature pipeline: the single ``RawProfile`` -> ``FeatureVector`` path.

This is the one component shared verbatim between offline training and live
inference. Training featurizes every dataset profile through it; the native
host featurizes each live capture through it. Because both call the identical
code on the identical ``RawProfile`` schema, the model always sees consistently
computed features.

The default pipeline wires the five stages in registry-stage order:

    profile -> account -> tweet -> text -> similarity
"""

from __future__ import annotations

from feature_pipeline.account_features import AccountFeatureStage
from feature_pipeline.base_stage import FeatureStage
from feature_pipeline.feature_builder import FeatureBuilder
from feature_pipeline.profile_features import ProfileFeatureStage
from feature_pipeline.similarity_features import SimilarityFeatureStage
from feature_pipeline.text_features import TextFeatureStage
from feature_pipeline.tweet_features import TweetFeatureStage
from schemas.feature_vector import FeatureVector
from schemas.raw_profile import RawProfile

__all__ = ["FeaturePipeline", "default_stages", "default_pipeline"]


def default_stages() -> list[FeatureStage]:
    """Return the default feature stages in canonical execution order.

    Returns:
        A fresh list of stage instances: profile, account, tweet, text,
        similarity.
    """
    return [
        ProfileFeatureStage(),
        AccountFeatureStage(),
        TweetFeatureStage(),
        TextFeatureStage(),
        SimilarityFeatureStage(),
    ]


class FeaturePipeline:
    """Convert ``RawProfile`` objects into validated ``FeatureVector`` objects."""

    def __init__(self, builder: FeatureBuilder | None = None) -> None:
        """Initialize the pipeline.

        Args:
            builder: A preconfigured builder. Defaults to a builder over the
                standard five-stage configuration.
        """
        self._builder = builder or FeatureBuilder(default_stages())

    def run(self, profile: RawProfile) -> FeatureVector:
        """Featurize a single profile.

        Args:
            profile: The profile to featurize.

        Returns:
            The corresponding validated feature vector.
        """
        return self._builder.build(profile)

    def run_many(self, profiles: list[RawProfile]) -> list[FeatureVector]:
        """Featurize a batch of profiles, preserving order.

        Args:
            profiles: The profiles to featurize.

        Returns:
            One feature vector per input profile.
        """
        return [self._builder.build(profile) for profile in profiles]


def default_pipeline() -> FeaturePipeline:
    """Construct the standard feature pipeline.

    Returns:
        A :class:`FeaturePipeline` over the default five-stage configuration.
    """
    return FeaturePipeline()
