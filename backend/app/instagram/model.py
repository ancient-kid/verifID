import pickle
from pathlib import Path
from typing import Dict, Tuple
from app.config import settings
from app.instagram.schema import InstagramCapture
from app.instagram.features import calculate_features, check_completeness

class IncompleteInstagramProfileError(ValueError):
    """Raised when an Instagram profile capture lacks required features."""
    def __init__(self, missing: list[str]) -> None:
        self.missing = missing
        super().__init__(f"Instagram capture is missing required fields: {missing}")

# Lazy-loaded model & scaler instances
_model = None
_scaler = None

def _load_model_and_scaler():
    global _model, _scaler
    if _model is not None and _scaler is not None:
        return _model, _scaler

    # Try resolving model directory from configuration settings
    model_dir = Path(settings.instagram_model_dir)
    
    # If using relative path from main.py running location
    if not model_dir.is_absolute():
        # Search starting from current directory
        resolved = Path.cwd() / model_dir
        if not resolved.exists():
            # Search relative to this script directory (backend/app/instagram)
            resolved = Path(__file__).resolve().parent.parent.parent / model_dir
        model_dir = resolved

    model_path = model_dir / "rf_model.pkl"
    scaler_path = model_dir / "rf_scaler.pkl"

    if not model_path.exists() or not scaler_path.exists():
        raise FileNotFoundError(
            f"Instagram model/scaler files not found at: {model_dir.resolve()}. "
            "Please configure INSTAGRAM_MODEL_DIR env variable correctly."
        )

    with open(model_path, "rb") as f:
        _model = pickle.load(f)
    with open(scaler_path, "rb") as f:
        _scaler = pickle.load(f)

    return _model, _scaler

def predict_instagram(capture: InstagramCapture) -> Tuple[float, Dict[str, float]]:
    """
    Score an Instagram capture.
    
    Returns:
        A tuple of (fake_probability, features_dict)
    
    Raises:
        IncompleteInstagramProfileError: If required fields are missing.
    """
    profile = capture.profile
    
    # Check completeness gate
    missing = check_completeness(profile)
    if missing:
        raise IncompleteInstagramProfileError(missing)

    # Ensure model and scaler are loaded
    model, scaler = _load_model_and_scaler()

    # Calculate features
    features_df = calculate_features(profile)

    # Scale features using the saved Standard Scaler
    scaled = scaler.transform(features_df)

    # Index 1 is the positive class "fake"
    fake_probability = float(model.predict_proba(scaled)[0][1])

    # Format features as dict for explanation/table details
    features_dict = {col: float(val) for col, val in zip(features_df.columns, features_df.values[0])}

    return fake_probability, features_dict
