"""Tests for the feature pipeline: tokenizer, stages, builder, and assembly."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from feature_pipeline import (
    AccountFeatureStage,
    FeatureBuilder,
    ProfileFeatureStage,
    SimilarityFeatureStage,
    TextFeatureStage,
    TweetFeatureStage,
    default_pipeline,
    default_stages,
)
from feature_pipeline.base_stage import FeatureStage
from feature_pipeline.tokenizer import (
    count_emoji,
    find_hashtags,
    find_mentions,
    find_urls,
    normalize_for_dedup,
    word_tokens,
)
from registry.feature_registry import PipelineStage, feature_names, names_for_stage
from schemas.raw_profile import Platform, Post, Profile, RawProfile


def _profile(posts: list[str], **profile_kwargs) -> RawProfile:
    """Build a RawProfile with the given post texts and profile overrides."""
    defaults = dict(
        username="user",
        followers=100,
        following=50,
        total_posts=10,
        listed_count=2,
        account_created_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(profile_kwargs)
    return RawProfile(
        platform=Platform.X,
        extracted_at=datetime(2021, 1, 1, tzinfo=timezone.utc),
        profile=Profile(**defaults),
        posts=[Post(text=text) for text in posts],
    )


# ------------------------------- tokenizer ---------------------------------
def test_tokenizer_entity_extraction() -> None:
    text = "hey @alice and @bob check #news #ai http://t.co/x http://t.co/y"
    assert find_mentions(text) == ["alice", "bob"]
    assert find_hashtags(text) == ["news", "ai"]
    assert len(find_urls(text)) == 2


def test_word_tokens_strip_urls_and_lowercase() -> None:
    tokens = word_tokens("Hello WORLD http://t.co/x foo")
    assert tokens == ["hello", "world", "foo"]  # URL removed


def test_word_tokens_handle_unicode() -> None:
    assert word_tokens("পুরোনো এইদিনের") == ["পুরোনো", "এইদিনের"]


def test_count_emoji() -> None:
    assert count_emoji("no emoji here") == 0
    assert count_emoji("hi 🙏 there 🎉") == 2


def test_normalize_for_dedup_ignores_urls_and_case() -> None:
    a = normalize_for_dedup("Buy now http://a.co/1")
    b = normalize_for_dedup("buy   now http://a.co/2")
    assert a == b  # same template, different short links -> duplicate


# ------------------------------- stages ------------------------------------
@pytest.mark.parametrize(
    "stage",
    [
        ProfileFeatureStage(),
        AccountFeatureStage(),
        TweetFeatureStage(),
        TextFeatureStage(),
        SimilarityFeatureStage(),
    ],
)
def test_each_stage_produces_exactly_its_registry_names(stage: FeatureStage) -> None:
    produced = stage.compute(_profile(["hello world", "second"]))
    assert set(produced) == set(names_for_stage(stage.stage))


def test_profile_features_known_values() -> None:
    values = ProfileFeatureStage().compute(
        _profile([], username="abc", bio="see http://x.co/1", verified=True)
    )
    assert values["username_length"] == 3.0
    assert values["bio_exists"] == 1.0
    assert values["bio_url_count"] == 1.0
    assert values["verified"] == 1.0


def test_account_ratio_and_age() -> None:
    values = AccountFeatureStage().compute(_profile([], followers=99, following=0))
    assert values["followers_following_ratio"] == pytest.approx(99.0)  # /(0+1)
    assert values["account_age_days"] == pytest.approx(366.0)  # 2020 leap year


def test_tweet_duplicate_ratio() -> None:
    values = TweetFeatureStage().compute(_profile(["buy now", "buy now", "hello"]))
    assert values["duplicate_tweet_ratio"] == pytest.approx(1 / 3)
    assert values["url_ratio"] == 0.0


def test_similarity_high_for_identical_posts() -> None:
    identical = SimilarityFeatureStage().compute(_profile(["same text", "same text"]))
    varied = SimilarityFeatureStage().compute(_profile(["alpha beta", "gamma delta"]))
    assert identical["tweet_similarity"] == pytest.approx(1.0)
    assert varied["tweet_similarity"] == 0.0


def test_empty_posts_zero_tweet_features() -> None:
    profile = _profile([])
    assert TweetFeatureStage().compute(profile)["average_tweet_length"] == 0.0
    assert TextFeatureStage().compute(profile)["vocabulary_diversity"] == 0.0
    assert SimilarityFeatureStage().compute(profile)["tweet_similarity"] == 0.0


# ------------------------------- builder -----------------------------------
def test_pipeline_produces_full_registry_vector() -> None:
    vector = default_pipeline().run(_profile(["one two", "three four"]))
    assert set(vector.values) == set(feature_names())
    assert vector.out_of_range() == {}


def test_builder_rejects_incomplete_stage_set() -> None:
    with pytest.raises(ValueError):
        FeatureBuilder([ProfileFeatureStage()])  # missing the other stages


class _RogueStage(FeatureStage):
    """A stage that emits a name outside its registry assignment."""

    @property
    def stage(self) -> PipelineStage:
        return PipelineStage.SIMILARITY

    def compute(self, profile: RawProfile) -> dict[str, float]:
        return {"not_a_real_feature": 1.0}


def test_builder_rejects_stage_with_wrong_output() -> None:
    stages = default_stages()[:-1] + [_RogueStage()]
    builder = FeatureBuilder(stages)  # coverage check passes (same stage key)
    with pytest.raises(ValueError):
        builder.build(_profile(["a", "b"]))
