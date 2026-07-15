"""Feature registry package: the single source of truth for the feature set."""

from registry.feature_registry import (
    FeatureCategory,
    FeatureSpec,
    PipelineStage,
    feature_count,
    feature_names,
    feature_specs,
    index_of,
    names_for_stage,
    spec_for,
)

__all__ = [
    "FeatureCategory",
    "FeatureSpec",
    "PipelineStage",
    "feature_count",
    "feature_names",
    "feature_specs",
    "index_of",
    "names_for_stage",
    "spec_for",
]
