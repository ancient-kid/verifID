"""Training package: dataset preparation and model persistence.

The heavy orchestration (fitting, evaluation, plots) lives in the
``train_and_evaluate.ipynb`` notebook; this package holds the reusable, tested
logic the notebook and the inference layer both depend on:

    prepare_dataset -- Twibot-20 split -> (feature matrix, labels)
    export_model    -- persist/load the model with a registry-aligned contract
"""

from training.export_model import (
    ModelMetadata,
    load_model,
    save_model,
    validate_metadata,
)
from training.prepare_dataset import (
    DEFAULT_MAX_POSTS,
    LABEL_ENCODING,
    PreparedSplit,
    build_labeled_split,
    load_records,
    prepare_split_from_file,
    subsample_posts,
)

__all__ = [
    "ModelMetadata",
    "load_model",
    "save_model",
    "validate_metadata",
    "DEFAULT_MAX_POSTS",
    "LABEL_ENCODING",
    "PreparedSplit",
    "build_labeled_split",
    "load_records",
    "prepare_split_from_file",
    "subsample_posts",
]
