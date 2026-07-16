import sys
from pathlib import Path
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

# Locate and add the 'ml/' directory to the Python path
_ML_ROOT = Path(__file__).resolve().parent / "ml"
if str(_ML_ROOT) not in sys.path:
    sys.path.insert(0, str(_ML_ROOT))

from app.config import settings
from app.ml_bridge import predictor
from app.schemas import AnalysisResponse, AnalyzeUrlRequest
from app.collectors.base import BaseCollector, ProfileNotFoundError, ScraperError
from app.collectors.factory import get_collector
from app.analysis import run_analysis, run_instagram_analysis
# pyrefly: ignore [missing-import]
from schemas.raw_profile import RawProfile
from app.instagram.schema import InstagramCapture

app = FastAPI(
    title="VerifID Backend API",
    description="ML-powered fake and bot account detector",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
async def health():
    """
    Health check endpoint returning server status, model metadata, and configured collector.
    """
    model_version = predictor._metadata.created_at if hasattr(predictor, "_metadata") else "unknown"
    return {
        "status": "ok",
        "model_version": model_version,
        "collector": settings.collector_provider
    }

@app.post("/analyze", response_model=AnalysisResponse)
async def analyze(payload: dict):
    """
    Analyze a pre-captured RawProfile or InstagramCapture JSON payload (used by extension hand-off).
    Accepts either a wrapped object {"capture": ...} or a direct capture.
    """
    if "capture" in payload:
        capture_data = payload["capture"]
    else:
        capture_data = payload

    platform = capture_data.get("platform", "x")

    if platform == "instagram":
        try:
            ig_capture = InstagramCapture.model_validate(capture_data)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid InstagramCapture payload format: {str(exc)}"
            )
        return run_instagram_analysis(ig_capture, source="extension")
    else:
        try:
            raw_profile = RawProfile.model_validate(capture_data)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid RawProfile capture payload format: {str(exc)}"
            )
        return run_analysis(raw_profile, source="extension")

@app.post("/analyze-url", response_model=AnalysisResponse)
async def analyze_url(payload: AnalyzeUrlRequest):
    """
    Parse a profile handle/URL, fetch data via the configured collector, and analyze it.
    """
    try:
        handle = BaseCollector.parse_handle(payload.url)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc)
        )

    collector = get_collector()
    try:
        raw_profile = await collector.collect(handle)
    except ProfileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc)
        )
    except ScraperError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc)
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Collection failed: {str(exc)}"
        )

    source = settings.collector_provider
    return run_analysis(raw_profile, source=source)
