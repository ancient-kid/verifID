import sys
from pathlib import Path
from typing import Any, Dict, Tuple

# Locate and add the 'ml/' directory to the Python path
_ML_ROOT = Path(__file__).resolve().parent.parent.parent / "ml"
if str(_ML_ROOT) not in sys.path:
    sys.path.insert(0, str(_ML_ROOT))

# pyrefly: ignore [missing-import]
from inference.predictor import Predictor, IncompleteProfileError, missing_required_fields
# pyrefly: ignore [missing-import]
from schemas.raw_profile import RawProfile
# pyrefly: ignore [missing-import]
from registry.feature_registry import feature_specs

MODEL_PATH = _ML_ROOT / "models" / "random_forest.pkl"

# Initialize the predictor
predictor = Predictor(model_path=MODEL_PATH)

def analyze_profile_data(raw_profile: RawProfile) -> Tuple[Any, Dict[str, float]]:
    """
    Predict a profile's fake probability and return both the prediction and the features.
    
    Args:
        raw_profile: The validated RawProfile object.
        
    Returns:
        A tuple of (Prediction, Dict[str, float] of feature values).
    
    Raises:
        IncompleteProfileError: If the profile is missing required fields.
    """
    # 1. Check completeness gate
    missing = missing_required_fields(raw_profile)
    if missing:
        raise IncompleteProfileError(missing)
        
    # 2. Extract features using the pipeline
    vector = predictor._pipeline.run(raw_profile)
    
    # 3. Predict probability using the model
    prediction = predictor.predict_raw_profile(raw_profile)
    
    return prediction, vector.values

def get_feature_importances() -> Dict[str, float]:
    """
    Get the feature importances from the trained RandomForest model.
    """
    importances = predictor._model.feature_importances_
    names = predictor._feature_names
    return {name: float(imp) for name, imp in zip(names, importances)}
