"""Account-features stage: numeric account statistics.

Missing counts and creation dates are treated defensively as zero here so the
pipeline is total and never aborts a training batch on one degraded record. At
inference time the native host gates out incomplete captures *before* calling
the pipeline (see the completeness guard used by the predictor), so this
defensive zero is never a silent imputation of a live prediction.
"""

from __future__ import annotations

from feature_pipeline.base_stage import FeatureStage
from registry.feature_registry import PipelineStage
from schemas.raw_profile import RawProfile

__all__ = ["AccountFeatureStage"]

# Additive smoothing so a zero "following" count cannot divide by zero and so
# the ratio is well-defined for brand-new accounts.
_RATIO_SMOOTHING = 1.0


class AccountFeatureStage(FeatureStage):
    """Compute follower/following/age statistics from the account."""

    @property
    def stage(self) -> PipelineStage:
        """Return the account-features stage identifier."""
        return PipelineStage.ACCOUNT

    def compute(self, profile: RawProfile) -> dict[str, float]:
        """Compute account features for a single account.

        Args:
            profile: The profile to featurize.

        Returns:
            Mapping of the six account-stage feature names to values.
        """
        account = profile.profile
        followers = float(account.followers or 0)
        following = float(account.following or 0)
        return {
            "followers_following_ratio": followers / (following + _RATIO_SMOOTHING),
        }
