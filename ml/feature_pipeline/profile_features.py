"""Profile-features stage: identity, bio, and profile-flag signals."""

from __future__ import annotations

from collections import Counter
from math import log2

from feature_pipeline.base_stage import FeatureStage
from feature_pipeline.tokenizer import find_urls
from registry.feature_registry import PipelineStage
from schemas.raw_profile import RawProfile

__all__ = ["ProfileFeatureStage"]


def _shannon_entropy(text: str) -> float:
    """Compute Shannon entropy (bits per character) of a string.

    Random, machine-generated handles have high per-character entropy; short
    human handles tend to be lower. Returns 0 for empty input.

    Args:
        text: The string to measure.

    Returns:
        Entropy in bits per character.
    """
    if not text:
        return 0.0
    length = len(text)
    counts = Counter(text)
    return -sum(
        (count / length) * log2(count / length) for count in counts.values()
    )


class ProfileFeatureStage(FeatureStage):
    """Compute character/flag features from the account profile."""

    @property
    def stage(self) -> PipelineStage:
        """Return the profile-features stage identifier."""
        return PipelineStage.PROFILE

    def compute(self, profile: RawProfile) -> dict[str, float]:
        """Compute profile features for a single account.

        Args:
            profile: The profile to featurize.

        Returns:
            Mapping of the ten profile-stage feature names to values.
        """
        account = profile.profile
        bio = account.bio
        return {
            "username_length": float(len(account.username)),
            "username_entropy": _shannon_entropy(account.username),
            "display_name_length": float(len(account.display_name)),
            "bio_exists": float(bool(bio)),
            "bio_length": float(len(bio)),
            "bio_url_count": float(len(find_urls(bio))),
            "verified": float(account.verified),
            "default_profile": float(account.default_profile),
            "default_profile_image": float(account.default_profile_image),
            "avatar_exists": float(bool(account.avatar_url)),
        }
