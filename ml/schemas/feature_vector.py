"""The ``FeatureVector`` schema: the output of the feature pipeline.

A ``FeatureVector`` is the numerical representation of one ``RawProfile`` and
the sole thing the model ever sees — the model never reads tweets, bios, or any
raw text. Its keys are validated against :mod:`registry.feature_registry`, the
single source of truth, so the vector can never silently drift out of sync with
the model's expected inputs. Ordering for CSV rows and model input is always
taken from the registry, never from dict insertion order.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, model_validator

from registry.feature_registry import feature_names, spec_for

__all__ = ["FeatureVector"]


class FeatureVector(BaseModel):
    """Validated, registry-aligned feature values for a single account.

    Attributes:
        values: Mapping of feature name to numeric value. Must contain exactly
            the feature set declared by the registry — no missing keys, no
            extra keys.
    """

    model_config = ConfigDict(frozen=True)

    values: dict[str, float]

    @model_validator(mode="after")
    def _check_against_registry(self) -> "FeatureVector":
        """Ensure the key set exactly matches the registry contract.

        Returns:
            The validated instance.

        Raises:
            ValueError: If any registered feature is missing or any unknown
                feature is present.
        """
        expected = set(feature_names())
        actual = set(self.values)
        missing = expected - actual
        unexpected = actual - expected
        if missing or unexpected:
            raise ValueError(
                "FeatureVector keys do not match the registry. "
                f"missing={sorted(missing)} unexpected={sorted(unexpected)}"
            )
        return self

    @classmethod
    def from_mapping(cls, mapping: dict[str, float]) -> "FeatureVector":
        """Build a vector from a name->value mapping, coercing values to float.

        Args:
            mapping: Feature name to value. Booleans are accepted and coerced to
                0.0/1.0.

        Returns:
            A validated :class:`FeatureVector`.
        """
        return cls(values={name: float(value) for name, value in mapping.items()})

    def ordered_values(self) -> list[float]:
        """Return values ordered by the registry's canonical feature order.

        Returns:
            List of floats aligned to :func:`feature_names`. This is the exact
            row layout used for the training CSV and for model input.
        """
        return [self.values[name] for name in feature_names()]

    def out_of_range(self) -> dict[str, float]:
        """Return features whose value falls outside their declared bounds.

        Bounds come from the registry and are advisory: this method surfaces
        anomalies for diagnostics and tests rather than clipping values.

        Returns:
            Mapping of offending feature name to its value. Empty if all values
            are within bounds.
        """
        offenders: dict[str, float] = {}
        for name, value in self.values.items():
            spec = spec_for(name)
            if spec.minimum is not None and value < spec.minimum:
                offenders[name] = value
            elif spec.maximum is not None and value > spec.maximum:
                offenders[name] = value
        return offenders
