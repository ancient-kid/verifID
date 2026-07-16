from datetime import datetime, timezone
from app.ml_bridge import analyze_profile_data, predictor
from app.explainer import explain_prediction, get_risk_tier
from app.schemas import AnalysisResponse, ProfileResponse, ReasonResponse

# Locate and add the 'ml/' directory to the Python path
import sys
from pathlib import Path
_ML_ROOT = Path(__file__).resolve().parent.parent.parent / "ml"
if str(_ML_ROOT) not in sys.path:
    sys.path.insert(0, str(_ML_ROOT))

# pyrefly: ignore [missing-import]
from inference.predictor import IncompleteProfileError
# pyrefly: ignore [missing-import]
from schemas.raw_profile import RawProfile

# Instagram imports
from app.instagram.model import predict_instagram, IncompleteInstagramProfileError
from app.instagram.explainer import explain_instagram_prediction, get_instagram_risk_tier
from app.instagram.schema import InstagramCapture

def run_analysis(raw_profile: RawProfile, source: str) -> AnalysisResponse:
    """
    Orchestrate profile data parsing, classification scoring, explanation generation,
    and output response compilation. Handles incomplete profiles gracefully.
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    is_demo = (source == "mock")
    
    prof = raw_profile.profile
    
    # Compile the base profile info response (mapping field names to aliases if needed)
    profile_resp = ProfileResponse(
        username=prof.username,
        displayName=prof.display_name,
        bio=prof.bio,
        followers=prof.followers,
        following=prof.following,
        totalPosts=prof.total_posts,
        listedCount=prof.listed_count,
        verified=prof.verified,
        accountCreatedAt=prof.account_created_at.isoformat() if prof.account_created_at else None,
        avatarUrl=prof.avatar_url,
        defaultProfile=prof.default_profile,
        defaultProfileImage=prof.default_profile_image
    )
    
    model_ver = predictor._metadata.created_at if hasattr(predictor, "_metadata") else "unknown"
    
    try:
        # Run live ML classifier prediction
        prediction, feature_values = analyze_profile_data(raw_profile)
        
        # Generate explanations and summary sentence
        reasons_list, summary = explain_prediction(
            features=feature_values,
            raw_profile=raw_profile,
            fake_probability=prediction.fake_probability,
            threshold=prediction.threshold
        )
        
        # Confidence calculation: |p - 0.5| * 2 (normalized to [0, 1])
        confidence = round(abs(prediction.fake_probability - 0.5) * 2.0, 3)
        
        reasons_resp = [
            ReasonResponse(
                code=r["code"],
                title=r["title"],
                detail=r["detail"],
                direction=r["direction"],
                severity=r["severity"],
                feature=r["feature"],
                value=r["value"]
            ) for r in reasons_list
        ]
        
        return AnalysisResponse(
            platform="x",
            username=prof.username,
            url=f"https://x.com/{prof.username}",
            verdict=prediction.label.value,  # "bot" | "human"
            fake_probability=round(prediction.fake_probability, 3),
            confidence=confidence,
            threshold=prediction.threshold,
            risk_tier=get_risk_tier(prediction.fake_probability),
            summary=summary,
            reasons=reasons_resp,
            profile=profile_resp,
            features=feature_values,
            source=source,
            is_demo=is_demo,
            model_version=model_ver,
            analyzed_at=now_iso
        )
        
    except IncompleteProfileError as exc:
        # Gracefully handle the completeness gate failure (e.g. missing critical fields)
        missing_fields = exc.missing
        summary = f"Can't classify — incomplete capture. Missing fields: {', '.join(missing_fields)}."
        
        reasons_resp = [
            ReasonResponse(
                code="incomplete_capture",
                title="Incomplete capture",
                detail=f"Profile is missing required fields: {', '.join(missing_fields)}.",
                direction="suspicious",
                severity=1.0,
                feature=None,
                value=None
            )
        ]
        
        return AnalysisResponse(
            platform="x",
            username=prof.username,
            url=f"https://x.com/{prof.username}",
            verdict="unknown",
            fake_probability=0.0,
            confidence=0.0,
            threshold=predictor._threshold,
            risk_tier="Insufficient Data",
            summary=summary,
            reasons=reasons_resp,
            profile=profile_resp,
            features={},
            source=source,
            is_demo=is_demo,
            model_version=model_ver,
            analyzed_at=now_iso
        )

def run_instagram_analysis(capture: InstagramCapture, source: str) -> AnalysisResponse:
    """
    Orchestrate Instagram profile data scoring and explanation.
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    is_demo = (source == "mock")
    
    prof = capture.profile
    
    profile_resp = ProfileResponse(
        username=prof.username,
        displayName=prof.full_name,
        bio=prof.biography,
        followers=prof.followers,
        following=prof.following,
        totalPosts=prof.posts,
        verified=prof.is_verified,
        fullName=prof.full_name,
        isPrivate=prof.is_private,
        hasProfilePic=prof.has_profile_pic,
        externalUrl=prof.external_url
    )
    
    model_ver = "instagram_rf_v1"
    
    try:
        # Run live model prediction
        fake_probability, feature_values = predict_instagram(capture)
        
        # Generate explanations and summary
        reasons_list, summary = explain_instagram_prediction(
            features=feature_values,
            capture=capture,
            fake_probability=fake_probability,
            threshold=0.50
        )
        
        confidence = round(abs(fake_probability - 0.5) * 2.0, 3)
        
        reasons_resp = [
            ReasonResponse(
                code=r["code"],
                title=r["title"],
                detail=r["detail"],
                direction=r["direction"],
                severity=r["severity"],
                feature=r["feature"],
                value=r["value"]
            ) for r in reasons_list
        ]
        
        return AnalysisResponse(
            platform="instagram",
            username=prof.username,
            url=f"https://instagram.com/{prof.username}",
            verdict="bot" if fake_probability >= 0.50 else "human",
            fake_probability=round(fake_probability, 3),
            confidence=confidence,
            threshold=0.50,
            risk_tier=get_instagram_risk_tier(fake_probability),
            summary=summary,
            reasons=reasons_resp,
            profile=profile_resp,
            features=feature_values,
            source=source,
            is_demo=is_demo,
            model_version=model_ver,
            analyzed_at=now_iso
        )
        
    except IncompleteInstagramProfileError as exc:
        missing_fields = exc.missing
        summary = f"Can't classify — incomplete capture. Missing fields: {', '.join(missing_fields)}."
        
        reasons_resp = [
            ReasonResponse(
                code="incomplete_capture",
                title="Incomplete capture",
                detail=f"Profile is missing required fields: {', '.join(missing_fields)}.",
                direction="suspicious",
                severity=1.0,
                feature=None,
                value=None
            )
        ]
        
        return AnalysisResponse(
            platform="instagram",
            username=prof.username,
            url=f"https://instagram.com/{prof.username}",
            verdict="unknown",
            fake_probability=0.0,
            confidence=0.0,
            threshold=0.50,
            risk_tier="Insufficient Data",
            summary=summary,
            reasons=reasons_resp,
            profile=profile_resp,
            features={},
            source=source,
            is_demo=is_demo,
            model_version=model_ver,
            analyzed_at=now_iso
        )
