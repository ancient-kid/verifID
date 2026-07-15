"""Turn a Twibot-20 split into a model-ready feature matrix and labels.

This is the training-side glue between the adapter, the post-subsampling design
rule, and the feature pipeline. Keeping it as a tested module (rather than
notebook cells) means the exact same preparation logic is importable and
verifiable, and the notebook stays a thin orchestrator.

Post subsampling: each account is truncated to its most-recent ``max_posts``
tweets *before* featurization. Twibot-20 accounts carry ~100-200 tweets while a
live extension capture sees far fewer; matching the windows keeps the
count-sensitive tweet/text/similarity features comparable across the two
sources, and bounds the O(n^2) similarity cost.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from adapters.twibot20_adapter import Twibot20Adapter
from feature_pipeline.pipeline import FeaturePipeline, default_pipeline
from registry.feature_registry import feature_names
from schemas.prediction import Label
from schemas.raw_profile import RawProfile

__all__ = [
    "DEFAULT_MAX_POSTS",
    "LABEL_ENCODING",
    "PreparedSplit",
    "load_records",
    "subsample_posts",
    "build_labeled_split",
    "prepare_split_from_file",
]

# Most-recent tweets retained per account before featurization. Chosen to
# approximate a realistic live-capture window (see module docstring).
DEFAULT_MAX_POSTS = 20

# Canonical label encoding shared with the exported model metadata: bot/fake is
# the positive class (1), matching Twibot-20's own "1" = bot convention.
LABEL_ENCODING: dict[str, int] = {Label.HUMAN.value: 0, Label.BOT.value: 1}


@dataclass(frozen=True)
class PreparedSplit:
    """A featurized dataset split.

    Attributes:
        features: Feature matrix with one row per account and columns in the
            registry's canonical order.
        labels: Integer labels aligned to ``features`` (0 = human, 1 = bot).
        skipped: Number of source records dropped because they could not be
            adapted or featurized.
    """

    features: pd.DataFrame
    labels: np.ndarray
    skipped: int


def load_records(path: str | Path) -> list[dict[str, Any]]:
    """Load a Twibot-20 split file into a list of records.

    Args:
        path: Path to a Twibot-20 ``*.json`` split.

    Returns:
        The list of raw record dicts.

    Raises:
        ValueError: If the file does not contain a JSON array.
    """
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError(f"Expected a JSON array of records in {path!s}.")
    return data


def subsample_posts(profile: RawProfile, max_posts: int | None) -> RawProfile:
    """Truncate a profile to its most-recent ``max_posts`` posts, in place.

    Args:
        profile: The profile to truncate. Assumed to hold posts newest-first.
        max_posts: Maximum posts to retain, or ``None`` to keep all.

    Returns:
        The same profile instance, mutated for convenient chaining.
    """
    if max_posts is not None and len(profile.posts) > max_posts:
        profile.posts = profile.posts[:max_posts]
    return profile


def build_labeled_split(
    records: list[dict[str, Any]],
    adapter: Twibot20Adapter,
    pipeline: FeaturePipeline,
    max_posts: int | None = DEFAULT_MAX_POSTS,
) -> PreparedSplit:
    """Featurize labeled Twibot-20 records into a matrix and label vector.

    Records that fail to adapt or featurize are skipped and counted rather than
    aborting the whole split.

    Args:
        records: Raw Twibot-20 records.
        adapter: The Twibot-20 adapter (provides record + label).
        pipeline: The shared feature pipeline.
        max_posts: Post-subsampling window; ``None`` keeps all posts.

    Returns:
        A :class:`PreparedSplit` with features, labels, and skip count.
    """
    columns = list(feature_names())
    rows: list[list[float]] = []
    labels: list[int] = []
    skipped = 0

    for record in records:
        try:
            profile, label = adapter.adapt_with_label(record)
            subsample_posts(profile, max_posts)
            vector = pipeline.run(profile)
        except (ValueError, KeyError, TypeError):
            skipped += 1
            continue
        rows.append(vector.ordered_values())
        labels.append(LABEL_ENCODING[label.value])

    features = pd.DataFrame(rows, columns=columns)
    return PreparedSplit(
        features=features,
        labels=np.asarray(labels, dtype=int),
        skipped=skipped,
    )


def prepare_split_from_file(
    path: str | Path,
    adapter: Twibot20Adapter | None = None,
    pipeline: FeaturePipeline | None = None,
    max_posts: int | None = DEFAULT_MAX_POSTS,
) -> PreparedSplit:
    """Load and featurize a Twibot-20 split file end to end.

    Args:
        path: Path to a Twibot-20 ``*.json`` split.
        adapter: Adapter to use; a default is created if omitted.
        pipeline: Feature pipeline to use; the default is created if omitted.
        max_posts: Post-subsampling window; ``None`` keeps all posts.

    Returns:
        The featurized :class:`PreparedSplit`.
    """
    adapter = adapter or Twibot20Adapter()
    pipeline = pipeline or default_pipeline()
    return build_labeled_split(load_records(path), adapter, pipeline, max_posts)
