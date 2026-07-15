"""Single source of truth for the model's feature contract.

Every feature the model consumes is declared here exactly once, in a fixed
canonical order. Nothing else in the project is allowed to hardcode feature
names or their ordering: the feature pipeline, the training CSV columns, the
model input vector, and the live predictor all derive their ordering from this
module. If a feature is added, removed, or reordered, it happens here and
propagates everywhere automatically.

Design rules honored:
    * The registry never imports from the feature pipeline, the schemas, or the
      adapters. It is a leaf dependency so anything may depend on it.
    * Feature order is defined by the order of ``_FEATURES`` below, not by any
      dict iteration order elsewhere.
    * Duplicate or empty feature names fail loudly at import time.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

__all__ = [
    "FeatureCategory",
    "PipelineStage",
    "FeatureSpec",
    "feature_names",
    "feature_count",
    "feature_specs",
    "names_for_stage",
    "spec_for",
    "index_of",
]


class FeatureCategory(str, Enum):
    """Coarse grouping of a feature by what it describes."""

    PROFILE = "profile"
    TWEET = "tweet"


class PipelineStage(str, Enum):
    """The feature-pipeline stage responsible for producing a feature.

    Stages run in this declared order. Each stage is a small, single-purpose
    unit (see ``feature_pipeline/``) and is only permitted to emit the features
    the registry assigns to it.
    """

    PROFILE = "profile_features"
    ACCOUNT = "account_features"
    TWEET = "tweet_features"
    TEXT = "text_features"
    SIMILARITY = "similarity_features"


@dataclass(frozen=True, slots=True)
class FeatureSpec:
    """Declarative description of a single model feature.

    Attributes:
        name: Canonical feature name. Used as the CSV column header, the
            ``FeatureVector`` key, and the model input name.
        stage: The pipeline stage that computes this feature.
        category: What the feature describes (profile vs tweet behavior).
        description: Human-readable explanation, for docs and notebooks.
        minimum: Inclusive lower bound on valid values, or ``None`` if
            unbounded. Used only for validation/diagnostics, never to clip
            silently.
        maximum: Inclusive upper bound on valid values, or ``None`` if
            unbounded.
    """

    name: str
    stage: PipelineStage
    category: FeatureCategory
    description: str
    minimum: float | None = None
    maximum: float | None = None


# ---------------------------------------------------------------------------
# Canonical, ordered feature declaration. ORDER IS SIGNIFICANT.
# ---------------------------------------------------------------------------
_FEATURES: tuple[FeatureSpec, ...] = (
    # -- profile_features: identity, bio, and profile-flag signals -----------
    FeatureSpec(
        "username_length",
        PipelineStage.PROFILE,
        FeatureCategory.PROFILE,
        "Number of characters in the account handle.",
        minimum=0,
    ),
    FeatureSpec(
        "username_entropy",
        PipelineStage.PROFILE,
        FeatureCategory.PROFILE,
        "Shannon entropy (bits/char) of the handle; random handles score high.",
        minimum=0,
    ),
    FeatureSpec(
        "display_name_length",
        PipelineStage.PROFILE,
        FeatureCategory.PROFILE,
        "Number of characters in the display name.",
        minimum=0,
    ),
    FeatureSpec(
        "bio_exists",
        PipelineStage.PROFILE,
        FeatureCategory.PROFILE,
        "1 if the bio/description is non-empty, else 0.",
        minimum=0,
        maximum=1,
    ),
    FeatureSpec(
        "bio_length",
        PipelineStage.PROFILE,
        FeatureCategory.PROFILE,
        "Number of characters in the bio/description.",
        minimum=0,
    ),
    FeatureSpec(
        "bio_url_count",
        PipelineStage.PROFILE,
        FeatureCategory.PROFILE,
        "Count of URLs found in the bio text.",
        minimum=0,
    ),
    FeatureSpec(
        "verified",
        PipelineStage.PROFILE,
        FeatureCategory.PROFILE,
        "1 if the account is verified, else 0.",
        minimum=0,
        maximum=1,
    ),
    FeatureSpec(
        "default_profile",
        PipelineStage.PROFILE,
        FeatureCategory.PROFILE,
        "1 if the account still uses the default profile theme, else 0.",
        minimum=0,
        maximum=1,
    ),
    FeatureSpec(
        "default_profile_image",
        PipelineStage.PROFILE,
        FeatureCategory.PROFILE,
        "1 if the account still uses the default avatar (egg), else 0.",
        minimum=0,
        maximum=1,
    ),
    FeatureSpec(
        "avatar_exists",
        PipelineStage.PROFILE,
        FeatureCategory.PROFILE,
        "1 if a custom avatar URL is present, else 0.",
        minimum=0,
        maximum=1,
    ),
    # -- account_features: numeric account statistics ------------------------
    FeatureSpec(
        "followers",
        PipelineStage.ACCOUNT,
        FeatureCategory.PROFILE,
        "Follower count.",
        minimum=0,
    ),
    FeatureSpec(
        "following",
        PipelineStage.ACCOUNT,
        FeatureCategory.PROFILE,
        "Following (friends) count.",
        minimum=0,
    ),
    FeatureSpec(
        "followers_following_ratio",
        PipelineStage.ACCOUNT,
        FeatureCategory.PROFILE,
        "followers / (following + 1); low for follow-spam bots.",
        minimum=0,
    ),
    FeatureSpec(
        "listed_count",
        PipelineStage.ACCOUNT,
        FeatureCategory.PROFILE,
        "Number of public lists the account appears on.",
        minimum=0,
    ),
    FeatureSpec(
        "total_posts",
        PipelineStage.ACCOUNT,
        FeatureCategory.PROFILE,
        "Lifetime status/post count (statuses_count).",
        minimum=0,
    ),
    FeatureSpec(
        "account_age_days",
        PipelineStage.ACCOUNT,
        FeatureCategory.PROFILE,
        "Age in days at snapshot time (snapshot date minus creation date).",
        minimum=0,
    ),
    # -- tweet_features: structural statistics over recent posts -------------
    FeatureSpec(
        "average_tweet_length",
        PipelineStage.TWEET,
        FeatureCategory.TWEET,
        "Mean character length across captured tweets.",
        minimum=0,
    ),
    FeatureSpec(
        "url_ratio",
        PipelineStage.TWEET,
        FeatureCategory.TWEET,
        "Fraction of captured tweets containing at least one URL.",
        minimum=0,
        maximum=1,
    ),
    FeatureSpec(
        "mention_ratio",
        PipelineStage.TWEET,
        FeatureCategory.TWEET,
        "Fraction of captured tweets containing at least one @mention.",
        minimum=0,
        maximum=1,
    ),
    FeatureSpec(
        "hashtag_ratio",
        PipelineStage.TWEET,
        FeatureCategory.TWEET,
        "Fraction of captured tweets containing at least one #hashtag.",
        minimum=0,
        maximum=1,
    ),
    FeatureSpec(
        "duplicate_tweet_ratio",
        PipelineStage.TWEET,
        FeatureCategory.TWEET,
        "Fraction of captured tweets that are exact duplicates of another.",
        minimum=0,
        maximum=1,
    ),
    # -- text_features: lexical statistics over tweet text -------------------
    FeatureSpec(
        "vocabulary_diversity",
        PipelineStage.TEXT,
        FeatureCategory.TWEET,
        "Unique tokens divided by total tokens across all tweets (type/token).",
        minimum=0,
        maximum=1,
    ),
    FeatureSpec(
        "emoji_ratio",
        PipelineStage.TEXT,
        FeatureCategory.TWEET,
        "Emoji characters divided by total characters across all tweets.",
        minimum=0,
        maximum=1,
    ),
    FeatureSpec(
        "average_word_length",
        PipelineStage.TEXT,
        FeatureCategory.TWEET,
        "Mean token length across all tweet text.",
        minimum=0,
    ),
    # -- similarity_features: cross-tweet repetition -------------------------
    FeatureSpec(
        "tweet_similarity",
        PipelineStage.SIMILARITY,
        FeatureCategory.TWEET,
        "Mean pairwise textual similarity between captured tweets; high for "
        "template/spam accounts.",
        minimum=0,
        maximum=1,
    ),
)


def _validate_registry(features: tuple[FeatureSpec, ...]) -> None:
    """Fail fast at import time if the declaration is internally inconsistent.

    Args:
        features: The declared feature specs, in canonical order.

    Raises:
        ValueError: If a feature name is empty or duplicated.
    """
    seen: set[str] = set()
    for spec in features:
        if not spec.name:
            raise ValueError("Feature name must be a non-empty string.")
        if spec.name in seen:
            raise ValueError(f"Duplicate feature name in registry: {spec.name!r}")
        seen.add(spec.name)


_validate_registry(_FEATURES)

# Precomputed lookups. Built once from the single ordered declaration so that
# no other module needs to reconstruct ordering or name->index mapping.
_NAMES: tuple[str, ...] = tuple(spec.name for spec in _FEATURES)
_SPEC_BY_NAME: dict[str, FeatureSpec] = {spec.name: spec for spec in _FEATURES}
_INDEX_BY_NAME: dict[str, int] = {name: i for i, name in enumerate(_NAMES)}


def feature_names() -> tuple[str, ...]:
    """Return all feature names in canonical order.

    Returns:
        The ordered tuple of feature names. This tuple defines CSV column
        order and model input order everywhere in the project.
    """
    return _NAMES


def feature_count() -> int:
    """Return the number of features in the contract.

    Returns:
        Total count of declared features.
    """
    return len(_FEATURES)


def feature_specs() -> tuple[FeatureSpec, ...]:
    """Return all feature specifications in canonical order.

    Returns:
        The ordered tuple of :class:`FeatureSpec` objects.
    """
    return _FEATURES


def names_for_stage(stage: PipelineStage) -> tuple[str, ...]:
    """Return the feature names a given pipeline stage is responsible for.

    Used by the feature pipeline to assert each stage emits exactly the
    features assigned to it — no more, no fewer.

    Args:
        stage: The pipeline stage to query.

    Returns:
        Ordered tuple of feature names belonging to ``stage``.
    """
    return tuple(spec.name for spec in _FEATURES if spec.stage is stage)


def spec_for(name: str) -> FeatureSpec:
    """Look up the specification for a single feature.

    Args:
        name: The feature name to resolve.

    Returns:
        The matching :class:`FeatureSpec`.

    Raises:
        KeyError: If ``name`` is not a registered feature.
    """
    try:
        return _SPEC_BY_NAME[name]
    except KeyError as exc:
        raise KeyError(f"Unknown feature: {name!r}") from exc


def index_of(name: str) -> int:
    """Return the canonical column index of a feature.

    Args:
        name: The feature name to resolve.

    Returns:
        Zero-based position of the feature in the canonical order.

    Raises:
        KeyError: If ``name`` is not a registered feature.
    """
    try:
        return _INDEX_BY_NAME[name]
    except KeyError as exc:
        raise KeyError(f"Unknown feature: {name!r}") from exc
