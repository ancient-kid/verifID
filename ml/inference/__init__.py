"""Inference package: live prediction and the Chrome native-messaging host.

    Predictor       -- RawProfile/capture -> Prediction, reusing training code
    native_host     -- Chrome stdio bridge around the predictor
    register_host   -- install/uninstall the native host for Chrome
"""

from inference.predictor import (
    IncompleteProfileError,
    Predictor,
    missing_required_fields,
)

__all__ = ["Predictor", "IncompleteProfileError", "missing_required_fields"]
