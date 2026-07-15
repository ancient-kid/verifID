"""Tests for dataset preparation and model persistence."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone

import numpy as np
import pytest
from sklearn.ensemble import RandomForestClassifier

from adapters.twibot20_adapter import Twibot20Adapter
from feature_pipeline.pipeline import default_pipeline
from registry.feature_registry import feature_count, feature_names
from schemas.raw_profile import Platform, Post, Profile, RawProfile
from training.export_model import load_model, save_model, validate_metadata
from training.prepare_dataset import (
    LABEL_ENCODING,
    build_labeled_split,
    subsample_posts,
)


def _twibot_record(screen_name: str, label: str, n_tweets: int = 3) -> dict:
    """Build a minimal valid Twibot-20 record."""
    return {
        "profile": {
            "screen_name": f"{screen_name} ",
            "followers_count": "100 ",
            "friends_count": "50 ",
            "statuses_count": "10 ",
            "listed_count": "1 ",
            "created_at": "Tue Feb 04 12:13:10 +0000 2020 ",
            "verified": "False ",
            "default_profile": "True ",
            "default_profile_image": "False ",
        },
        "tweet": [f"tweet number {i}" for i in range(n_tweets)],
        "label": label,
    }


# --------------------------- prepare_dataset -------------------------------
def test_subsample_posts_truncates_in_place() -> None:
    profile = RawProfile(
        platform=Platform.X,
        extracted_at=datetime(2020, 9, 1, tzinfo=timezone.utc),
        profile=Profile(username="u"),
        posts=[Post(text=f"t{i}") for i in range(50)],
    )
    subsample_posts(profile, 20)
    assert len(profile.posts) == 20
    assert profile.posts[0].text == "t0"  # newest-first order preserved


def test_build_labeled_split_shapes_and_labels() -> None:
    records = [
        _twibot_record("human_a", "0"),
        _twibot_record("bot_b", "1"),
        _twibot_record("human_c", "0"),
    ]
    split = build_labeled_split(records, Twibot20Adapter(), default_pipeline())
    assert split.features.shape == (3, feature_count())
    assert list(split.features.columns) == list(feature_names())
    assert list(split.labels) == [0, 1, 0]
    assert split.skipped == 0


def test_build_labeled_split_skips_malformed() -> None:
    records = [
        _twibot_record("ok", "0"),
        {"label": "1"},  # no profile -> adapt raises -> skipped
        {"profile": {"screen_name": "x "}, "label": "9"},  # bad label -> skipped
    ]
    split = build_labeled_split(records, Twibot20Adapter(), default_pipeline())
    assert split.features.shape[0] == 1
    assert split.skipped == 2


def test_label_encoding_positive_class_is_bot() -> None:
    assert LABEL_ENCODING == {"human": 0, "bot": 1}


# ----------------------------- export_model --------------------------------
def _tiny_fitted_model() -> RandomForestClassifier:
    """Fit a trivial RF over registry-shaped rows for persistence tests."""
    n = feature_count()
    features = np.array([[0.0] * n, [1.0] * n, [0.0] * n, [1.0] * n])
    labels = np.array([0, 1, 0, 1])
    model = RandomForestClassifier(n_estimators=5, random_state=0)
    model.fit(features, labels)
    return model


def test_save_and_load_round_trip(tmp_path) -> None:
    model_path = tmp_path / "rf.pkl"
    saved = save_model(_tiny_fitted_model(), model_path, extra={"accuracy": 0.99})

    assert model_path.exists()
    assert model_path.with_suffix(".pkl.metadata.json").exists()
    assert saved.feature_names == list(feature_names())
    assert saved.label_encoding == LABEL_ENCODING
    assert saved.extra["accuracy"] == 0.99

    model, metadata = load_model(model_path)
    assert metadata.n_features == feature_count()
    # Reloaded model still predicts.
    assert model.predict(np.array([[1.0] * feature_count()])).shape == (1,)


def test_load_rejects_registry_drift(tmp_path) -> None:
    model_path = tmp_path / "rf.pkl"
    metadata = save_model(_tiny_fitted_model(), model_path)

    # Simulate a registry change after training by validating stale metadata.
    drifted = replace(metadata, feature_names=metadata.feature_names[:-1])
    with pytest.raises(ValueError, match="no longer matches the registry"):
        validate_metadata(drifted)


def test_load_missing_metadata_raises(tmp_path) -> None:
    model_path = tmp_path / "rf.pkl"
    save_model(_tiny_fitted_model(), model_path)
    model_path.with_suffix(".pkl.metadata.json").unlink()
    with pytest.raises(FileNotFoundError):
        load_model(model_path)
