"""Feature builder: run ordered stages and assemble a validated vector.

The builder is the guardian of the registry contract at runtime. At
construction it verifies the supplied stages collectively produce exactly the
registered feature set — no gaps, no overlaps. At build time it verifies each
stage returns precisely its assigned names before merging. Any drift between a
stage's output and the registry fails loudly rather than silently shipping a
mislabeled vector to the model.
"""

from __future__ import annotations

from collections.abc import Sequence

from feature_pipeline.base_stage import FeatureStage
from registry.feature_registry import feature_names
from schemas.feature_vector import FeatureVector
from schemas.raw_profile import RawProfile

__all__ = ["FeatureBuilder"]


class FeatureBuilder:
    """Assemble a :class:`FeatureVector` from a sequence of feature stages."""

    def __init__(self, stages: Sequence[FeatureStage]) -> None:
        """Initialize the builder and validate stage coverage.

        Args:
            stages: The feature stages to run, in execution order.

        Raises:
            ValueError: If the stages do not collectively and disjointly cover
                the registry's feature set.
        """
        self._stages = tuple(stages)
        self._validate_coverage()

    def build(self, profile: RawProfile) -> FeatureVector:
        """Featurize a single profile into a validated feature vector.

        Args:
            profile: The source-agnostic profile to featurize.

        Returns:
            A :class:`FeatureVector` whose keys exactly match the registry.

        Raises:
            ValueError: If any stage emits feature names other than the ones it
                is assigned.
        """
        values: dict[str, float] = {}
        for stage in self._stages:
            produced = stage.compute(profile)
            expected = set(stage.expected_names())
            if set(produced) != expected:
                raise ValueError(
                    f"Stage {stage.stage.value!r} produced unexpected feature "
                    f"names. missing={sorted(expected - set(produced))} "
                    f"unexpected={sorted(set(produced) - expected)}"
                )
            values.update(produced)
        return FeatureVector.from_mapping(values)

    def _validate_coverage(self) -> None:
        """Ensure the configured stages exactly cover the registry.

        Raises:
            ValueError: If assigned names are duplicated across stages or do not
                equal the full registry feature set.
        """
        assigned: list[str] = []
        for stage in self._stages:
            assigned.extend(stage.expected_names())

        if len(assigned) != len(set(assigned)):
            raise ValueError("Feature stages have overlapping feature assignments.")

        if set(assigned) != set(feature_names()):
            missing = set(feature_names()) - set(assigned)
            extra = set(assigned) - set(feature_names())
            raise ValueError(
                "Configured stages do not cover the registry. "
                f"missing={sorted(missing)} unexpected={sorted(extra)}"
            )
