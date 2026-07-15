"""The ``Prediction`` schema: the output of the live predictor.

This is what the native-messaging host returns to the Chrome extension popup.
It carries the discrete label plus the underlying probability so the UI can
show a confidence, and the model/feature versions so a prediction is traceable
to the artifacts that produced it.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["Label", "Prediction"]


class Label(str, Enum):
    """Discrete account classification.

    The Twibot-20 numeric labels ("1" = bot, "0" = human) are mapped to this
    enum inside the training/adapter layer, never here — this schema stays
    source- and encoding-agnostic.
    """

    HUMAN = "human"
    BOT = "bot"


class Prediction(BaseModel):
    """A single account-level classification result.

    Attributes:
        label: The discrete verdict.
        fake_probability: Model probability that the account is a bot/fake, in
            [0, 1].
        threshold: Decision threshold applied to ``fake_probability`` to obtain
            ``label``.
        model_version: Identifier of the model artifact that produced this
            result (e.g. a hash or timestamped tag), if known.
        feature_count: Number of features fed to the model, for traceability
            against the registry contract.
    """

    model_config = ConfigDict(frozen=True)

    label: Label
    fake_probability: float = Field(ge=0.0, le=1.0)
    threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    model_version: str | None = Field(default=None)
    feature_count: int | None = Field(default=None, ge=0)

    @property
    def human_probability(self) -> float:
        """Return the complementary probability that the account is human.

        Returns:
            ``1 - fake_probability``.
        """
        return 1.0 - self.fake_probability
