"""Contract tests for the step-1 schema and registry layer.

These lock the invariants the rest of the project relies on: a stable,
deduplicated feature set; a total partition of features across pipeline stages;
strict registry-alignment of ``FeatureVector``; and that ``RawProfile`` accepts
the exact JSON the Chrome extension emits.
"""

from __future__ import annotations

import pytest

from registry.feature_registry import (
    PipelineStage,
    feature_count,
    feature_names,
    index_of,
    names_for_stage,
)
from schemas import FeatureVector, Label, Platform, Prediction, RawProfile


def test_feature_names_are_unique_and_ordered() -> None:
    names = feature_names()
    assert len(names) == feature_count()
    assert len(set(names)) == len(names)
    # index_of agrees with positional order.
    assert all(index_of(name) == i for i, name in enumerate(names))


def test_stages_partition_the_feature_set() -> None:
    covered: list[str] = []
    for stage in PipelineStage:
        covered.extend(names_for_stage(stage))
    # Every feature is claimed by exactly one stage, preserving global order.
    assert covered == list(feature_names())


def test_feature_vector_requires_exact_registry_keys() -> None:
    complete = {name: 0.0 for name in feature_names()}
    vector = FeatureVector.from_mapping(complete)
    assert len(vector.ordered_values()) == feature_count()

    with pytest.raises(ValueError):
        FeatureVector.from_mapping({"username_length": 1.0})  # missing keys

    with pytest.raises(ValueError):
        FeatureVector.from_mapping({**complete, "not_a_feature": 1.0})  # extra key


def test_feature_vector_ordered_values_follow_registry() -> None:
    mapping = {name: float(i) for i, name in enumerate(feature_names())}
    vector = FeatureVector.from_mapping(mapping)
    assert vector.ordered_values() == [float(i) for i in range(feature_count())]


def test_out_of_range_flags_bound_violations() -> None:
    mapping = {name: 0.0 for name in feature_names()}
    mapping["url_ratio"] = 1.5  # ratio bounded to [0, 1]
    mapping["bio_length"] = -3.0  # count bounded to >= 0
    offenders = FeatureVector.from_mapping(mapping).out_of_range()
    assert set(offenders) == {"url_ratio", "bio_length"}


def test_raw_profile_parses_extension_json() -> None:
    payload = {
        "platform": "x",
        "extractedAt": "2026-07-15T08:43:02.897Z",
        "profile": {
            "username": "imVkohli",
            "displayName": "Virat Kohli",
            "bio": "A proud husband and father",
            "verified": True,
            "followers": None,
            "following": 59,
            "avatarUrl": "https://pbs.twimg.com/x.jpg",
        },
        "posts": [
            {
                "text": "hello @a #b http://t.co/x",
                "hashtags": ["b"],
                "mentions": ["a"],
                "urls": ["http://t.co/x"],
                "hasMedia": True,
                "timestamp": "2026-06-30T07:08:46.000Z",
            }
        ],
    }
    profile = RawProfile.model_validate(payload)
    assert profile.platform is Platform.X
    assert profile.profile.following == 59
    assert profile.profile.followers is None  # optional per nullability policy
    assert profile.posts[0].has_media is True


def test_prediction_probabilities_are_complementary() -> None:
    prediction = Prediction(label=Label.BOT, fake_probability=0.8)
    assert prediction.human_probability == pytest.approx(0.2)
    with pytest.raises(ValueError):
        Prediction(label=Label.HUMAN, fake_probability=1.5)  # out of [0, 1]
