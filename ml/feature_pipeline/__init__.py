"""Feature pipeline package: RawProfile -> FeatureVector.

The public entry point is :class:`FeaturePipeline` (or :func:`default_pipeline`).
Individual stages are exported for testing and custom configurations, but most
callers only need the assembled pipeline. This exact pipeline is shared by both
training and live inference.
"""

from feature_pipeline.account_features import AccountFeatureStage
from feature_pipeline.base_stage import FeatureStage, collect_post_texts
from feature_pipeline.feature_builder import FeatureBuilder
from feature_pipeline.pipeline import (
    FeaturePipeline,
    default_pipeline,
    default_stages,
)
from feature_pipeline.profile_features import ProfileFeatureStage
from feature_pipeline.similarity_features import SimilarityFeatureStage
from feature_pipeline.text_features import TextFeatureStage
from feature_pipeline.tweet_features import TweetFeatureStage

__all__ = [
    "FeaturePipeline",
    "FeatureBuilder",
    "FeatureStage",
    "collect_post_texts",
    "default_pipeline",
    "default_stages",
    "ProfileFeatureStage",
    "AccountFeatureStage",
    "TweetFeatureStage",
    "TextFeatureStage",
    "SimilarityFeatureStage",
]
