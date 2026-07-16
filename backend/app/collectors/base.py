import re
import urllib.parse
from abc import ABC, abstractmethod
from typing import Any

# Locate and add the 'ml/' directory to the Python path
import sys
from pathlib import Path
_ML_ROOT = Path(__file__).resolve().parent.parent.parent.parent / "ml"
if str(_ML_ROOT) not in sys.path:
    sys.path.insert(0, str(_ML_ROOT))

from schemas.raw_profile import RawProfile

class CollectorError(Exception):
    """Base exception for errors during profile collection."""
    pass

class ProfileNotFoundError(CollectorError):
    """Raised when the requested profile does not exist on the platform."""
    pass

class ScraperError(CollectorError):
    """Raised when the scraping API fails or returns invalid/blocked responses."""
    pass

class BaseCollector(ABC):
    """Abstract base class for X profile data collectors."""

    @abstractmethod
    async def collect(self, handle: str) -> RawProfile:
        """
        Fetch profile data and convert it into a RawProfile.
        
        Args:
            handle: The X.com handle (username) of the profile.
            
        Returns:
            A RawProfile object.
            
        Raises:
            CollectorError: If collection fails.
        """
        pass

    @staticmethod
    def parse_handle(url_or_handle: str) -> str:
        """
        Extract the X handle from a URL or handle string.
        Examples:
          - "https://x.com/jack" -> "jack"
          - "http://twitter.com/elonmusk?ref_src=..." -> "elonmusk"
          - "@naval" -> "naval"
          - "naval" -> "naval"
        """
        cleaned = url_or_handle.strip()
        if not cleaned:
            raise ValueError("Empty URL or handle provided.")

        # If it looks like a URL
        if cleaned.startswith(("http://", "https://", "www.", "x.com", "twitter.com")):
            # Ensure it has a scheme for urlparse to work correctly
            if not cleaned.startswith(("http://", "https://")):
                cleaned = "https://" + cleaned
                
            parsed = urllib.parse.urlparse(cleaned)
            path = parsed.path
            
            # Split path segments and filter empty
            segments = [seg for seg in path.split("/") if seg]
            if not segments:
                raise ValueError(f"Could not extract handle from URL: {url_or_handle}")
                
            # Usually the first segment is the handle
            handle = segments[0]
        else:
            # Strip leading '@' if present
            handle = cleaned.lstrip("@")

        # Validate handle characters (X handles are 1-15 chars, alphanumeric or underscores)
        handle = handle.split("?")[0].split("#")[0] # strip any remaining query params just in case
        if not re.match(r"^[a-zA-Z0-9_]{1,15}$", handle):
            raise ValueError(f"Invalid X username/handle: '{handle}'")
            
        return handle
