from typing import Optional, Literal
from pydantic import BaseModel, ConfigDict, Field

class InstagramProfile(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    username: str
    full_name: str = Field(default="", alias="fullName")
    biography: str = Field(default="")
    followers: Optional[int] = None
    following: Optional[int] = None
    posts: Optional[int] = None
    is_private: bool = Field(default=False, alias="isPrivate")
    is_verified: bool = Field(default=False, alias="isVerified")
    has_profile_pic: bool = Field(default=False, alias="hasProfilePic")
    external_url: Optional[str] = Field(default=None, alias="externalUrl")

class InstagramCapture(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    platform: Literal["instagram"]
    extracted_at: str = Field(alias="extractedAt")
    profile: InstagramProfile
