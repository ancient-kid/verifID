"""Schema package: the Pydantic contracts shared across the ML project.

    RawProfile    -- the single source-agnostic input to the feature pipeline
    FeatureVector -- the registry-aligned numeric output of the pipeline
    Prediction    -- the classifier's account-level verdict
"""

from schemas.feature_vector import FeatureVector
from schemas.prediction import Label, Prediction
from schemas.raw_profile import Platform, Post, Profile, RawProfile

__all__ = [
    "FeatureVector",
    "Label",
    "Platform",
    "Post",
    "Prediction",
    "Profile",
    "RawProfile",
]
