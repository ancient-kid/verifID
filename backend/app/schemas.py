import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

# Locate and add the 'ml/' directory to the Python path
_ML_ROOT = Path(__file__).resolve().parent.parent.parent / "ml"
if str(_ML_ROOT) not in sys.path:
    sys.path.insert(0, str(_ML_ROOT))

# pyrefly: ignore [missing-import]
from schemas.raw_profile import RawProfile

class AnalyzeRequest(BaseModel):
    capture: RawProfile

class AnalyzeUrlRequest(BaseModel):
    url: str

class ProfileResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    username: str
    displayName: str = Field(default="", alias="displayName")
    bio: str = Field(default="")
    followers: Optional[int] = None
    following: Optional[int] = None
    totalPosts: Optional[int] = Field(None, alias="totalPosts")
    listedCount: Optional[int] = Field(None, alias="listedCount")
    verified: bool = False
    accountCreatedAt: Optional[str] = Field(None, alias="accountCreatedAt")
    avatarUrl: Optional[str] = Field(None, alias="avatarUrl")
    defaultProfile: bool = Field(default=False, alias="defaultProfile")
    defaultProfileImage: bool = Field(default=False, alias="defaultProfileImage")
    
    # Instagram fields (optional, null for X)
    fullName: Optional[str] = Field(None, alias="fullName")
    isPrivate: Optional[bool] = Field(None, alias="isPrivate")
    hasProfilePic: Optional[bool] = Field(None, alias="hasProfilePic")
    externalUrl: Optional[str] = Field(None, alias="externalUrl")

class ReasonResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    code: str
    title: str
    detail: str
    direction: str
    severity: float
    feature: Optional[str] = None
    value: Optional[float] = None

class AnalysisResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    platform: str = "x"
    username: str
    url: str
    verdict: str
    fake_probability: float
    confidence: float
    threshold: float
    risk_tier: str
    summary: str
    reasons: List[ReasonResponse]
    profile: ProfileResponse
    features: Dict[str, float]
    source: str
    is_demo: bool
    model_version: str
    analyzed_at: str
