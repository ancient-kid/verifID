"""Persist and load the trained model together with a registry-aligned contract.

A model is only meaningful alongside the exact feature ordering it was trained
on. This module saves the estimator and a sidecar metadata file recording that
ordering (plus the label encoding and versions), and reloads them with a check
that the stored feature order still matches the current registry. That check is
the tripwire that catches a registry edit made after training but before
inference — which would otherwise feed the model silently misaligned columns.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import sklearn

from registry.feature_registry import feature_names
from training.prepare_dataset import LABEL_ENCODING

__all__ = ["ModelMetadata", "save_model", "load_model", "validate_metadata"]

_METADATA_SUFFIX = ".metadata.json"


@dataclass(frozen=True)
class ModelMetadata:
    """Traceability record stored beside a serialized model.

    Attributes:
        feature_names: Feature order the model was trained on (registry order at
            training time).
        n_features: Number of features.
        model_class: Fully qualified estimator class name.
        sklearn_version: scikit-learn version used to fit the model.
        label_encoding: Mapping of label name to integer class, e.g.
            ``{"human": 0, "bot": 1}``.
        created_at: UTC ISO-8601 timestamp of export.
        extra: Optional free-form metadata (e.g. metrics, hyperparameters).
    """

    feature_names: list[str]
    n_features: int
    model_class: str
    sklearn_version: str
    label_encoding: dict[str, int]
    created_at: str
    extra: dict[str, Any]


def _metadata_path(model_path: Path) -> Path:
    """Return the sidecar metadata path for a given model path.

    Args:
        model_path: Path to the serialized model file.

    Returns:
        Path to the companion ``*.metadata.json`` file.
    """
    return model_path.with_suffix(model_path.suffix + _METADATA_SUFFIX)


def _build_metadata(model: Any, extra: dict[str, Any] | None) -> ModelMetadata:
    """Construct metadata describing a fitted model against the registry.

    Args:
        model: The fitted estimator.
        extra: Optional free-form metadata to attach.

    Returns:
        The populated :class:`ModelMetadata`.
    """
    names = list(feature_names())
    return ModelMetadata(
        feature_names=names,
        n_features=len(names),
        model_class=f"{type(model).__module__}.{type(model).__qualname__}",
        sklearn_version=sklearn.__version__,
        label_encoding=dict(LABEL_ENCODING),
        created_at=datetime.now(timezone.utc).isoformat(),
        extra=extra or {},
    )


def save_model(
    model: Any,
    model_path: str | Path,
    extra: dict[str, Any] | None = None,
) -> ModelMetadata:
    """Serialize a fitted model and write its registry-aligned metadata sidecar.

    Args:
        model: The fitted estimator to persist.
        model_path: Destination path for the model (e.g. ``models/rf.pkl``).
            Parent directories are created if needed.
        extra: Optional free-form metadata to record (metrics, params).

    Returns:
        The metadata that was written.
    """
    model_path = Path(model_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_path)

    metadata = _build_metadata(model, extra)
    _metadata_path(model_path).write_text(
        json.dumps(asdict(metadata), indent=2), encoding="utf-8"
    )
    return metadata


def load_model(model_path: str | Path) -> tuple[Any, ModelMetadata]:
    """Load a model and its metadata, validating feature order against the registry.

    Args:
        model_path: Path to the serialized model file.

    Returns:
        A ``(model, metadata)`` pair.

    Raises:
        FileNotFoundError: If the model or its metadata sidecar is missing.
        ValueError: If the stored feature order no longer matches the registry.
    """
    model_path = Path(model_path)
    metadata_file = _metadata_path(model_path)
    if not model_path.exists():
        raise FileNotFoundError(f"Model file not found: {model_path!s}")
    if not metadata_file.exists():
        raise FileNotFoundError(f"Model metadata not found: {metadata_file!s}")

    metadata = ModelMetadata(**json.loads(metadata_file.read_text(encoding="utf-8")))
    validate_metadata(metadata)
    return joblib.load(model_path), metadata


def validate_metadata(metadata: ModelMetadata) -> None:
    """Assert the model's feature contract still matches the current registry.

    Args:
        metadata: The metadata to validate.

    Raises:
        ValueError: If the stored feature names differ from the registry's, in
            content or order.
    """
    current = list(feature_names())
    if metadata.feature_names != current:
        raise ValueError(
            "Model feature order no longer matches the registry. The model must "
            "be retrained after any registry change.\n"
            f"  model:    {metadata.feature_names}\n"
            f"  registry: {current}"
        )
