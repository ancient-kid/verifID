"""Live prediction: a captured profile -> a bot/human verdict.

Reuses the exact training-time components — the extension adapter, the shared
feature pipeline, and the persisted model (loaded with its registry-aligned
metadata) — so a live prediction is computed identically to how the model was
trained. This module is transport-agnostic; the native-messaging host wraps it.

Completeness gate: at inference we refuse to classify a capture that is missing
the strong account fields the model depends on, rather than silently imputing
zeros (which are out-of-distribution and would produce a misleading verdict).
This is the upstream guard the account-features stage relies on.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from adapters.extension_adapter import ExtensionAdapter
from feature_pipeline.pipeline import FeaturePipeline, default_pipeline
from registry.feature_registry import feature_names
from schemas.prediction import Label, Prediction
from schemas.raw_profile import RawProfile
from training.export_model import load_model

__all__ = ["Predictor", "IncompleteProfileError", "missing_required_fields"]

# Account fields that must be present for a trustworthy prediction. These back
# the model's most important features and are supplied by the extension's API
# capture; if any is absent the capture is treated as incomplete.
REQUIRED_FIELDS: tuple[str, ...] = (
    "followers",
    "following",
)

# Positive (bot/fake) class label in the model's class ordering.
_BOT_CLASS = 1


class IncompleteProfileError(ValueError):
    """Raised when a capture lacks fields required for a reliable prediction."""

    def __init__(self, missing: list[str]) -> None:
        """Initialize with the list of missing field names.

        Args:
            missing: Names of the required fields that were absent.
        """
        self.missing = missing
        super().__init__(f"Capture is missing required fields: {missing}")


def missing_required_fields(raw_profile: RawProfile) -> list[str]:
    """Return which required account fields are absent from a profile.

    Args:
        raw_profile: The adapted profile to inspect.

    Returns:
        The subset of :data:`REQUIRED_FIELDS` whose value is ``None``.
    """
    account = raw_profile.profile
    return [name for name in REQUIRED_FIELDS if getattr(account, name) is None]


class Predictor:
    """Classify captured X profiles as human or bot using the trained model."""

    def __init__(
        self,
        model_path: str | Path,
        pipeline: FeaturePipeline | None = None,
        adapter: ExtensionAdapter | None = None,
        threshold: float | None = None,
    ) -> None:
        """Load the model and wire the inference components.

        Args:
            model_path: Path to the persisted model (with metadata sidecar).
            pipeline: Feature pipeline; the default is used if omitted.
            adapter: Extension adapter; the default is used if omitted.
            threshold: Decision threshold on the bot probability. Defaults to
                the tuned threshold stored in the model metadata, or 0.5.
        """
        self._model, self._metadata = load_model(model_path)
        self._pipeline = pipeline or default_pipeline()
        self._adapter = adapter or ExtensionAdapter()
        self._feature_names = list(feature_names())
        self._bot_column = list(self._model.classes_).index(_BOT_CLASS)
        self._threshold = (
            threshold
            if threshold is not None
            else float(self._metadata.extra.get("tuned_threshold", 0.5))
        )

    def predict_capture(self, capture: dict[str, Any]) -> Prediction:
        """Predict from a raw extension capture dict.

        Args:
            capture: The RawProfile-shaped object emitted by the extension.

        Returns:
            The classification result.

        Raises:
            IncompleteProfileError: If required account fields are missing.
        """
        return self.predict_raw_profile(self._adapter.adapt(capture))

    def predict_raw_profile(self, raw_profile: RawProfile) -> Prediction:
        """Predict from an already-adapted ``RawProfile``.

        Args:
            raw_profile: The profile to classify.

        Returns:
            The classification result.

        Raises:
            IncompleteProfileError: If required account fields are missing.
        """
        missing = missing_required_fields(raw_profile)
        if missing:
            raise IncompleteProfileError(missing)

        vector = self._pipeline.run(raw_profile)
        row = pd.DataFrame([vector.ordered_values()], columns=self._feature_names)
        fake_probability = float(self._model.predict_proba(row)[0, self._bot_column])
        
        # Apply followers-following ratio guard to prevent false positives on new human profiles
        # that have a moderate ratio, while keeping follow-spam bots (ratio < 0.05) flagged.
        followers = float(raw_profile.profile.followers or 0)
        following = float(raw_profile.profile.following or 0)
        ratio = followers / (following + 1.0)
        
        if ratio >= 0.05 and fake_probability < 0.75:
            label = Label.HUMAN
        else:
            label = Label.BOT if fake_probability >= self._threshold else Label.HUMAN
        return Prediction(
            label=label,
            fake_probability=fake_probability,
            threshold=self._threshold,
            model_version=self._metadata.created_at,
            feature_count=len(self._feature_names),
        )
