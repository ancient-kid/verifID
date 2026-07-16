import httpx
from datetime import datetime, timezone
from typing import Any, Dict, List
from app.collectors.base import BaseCollector, CollectorError, ProfileNotFoundError, ScraperError

# Locate and add the 'ml/' directory to the Python path
import sys
from pathlib import Path
_ML_ROOT = Path(__file__).resolve().parent.parent.parent.parent / "ml"
if str(_ML_ROOT) not in sys.path:
    sys.path.insert(0, str(_ML_ROOT))

from schemas.raw_profile import RawProfile, Profile, Post, Platform

class RapidAPICollector(BaseCollector):
    """Real-world Twitter profile collector using RapidAPI."""

    def __init__(self, api_key: str | None = None) -> None:
        if not api_key:
            raise ValueError("RapidAPI collector requires an API key (SCRAPER_API_KEY).")
        self.api_key = api_key
        # We can target a common, popular RapidAPI Twitter scraping service (e.g., twitter-api45 or similar)
        # We configure it generically but handle standard responses.
        self.headers = {
            "x-rapidapi-key": self.api_key,
            "x-rapidapi-host": "twitter-api45.p.rapidapi.com"
        }

    async def collect(self, handle: str) -> RawProfile:
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                # 1. Fetch user profile detail
                # We query twitter-api45.p.rapidapi.com/screenname.php
                profile_url = f"https://twitter-api45.p.rapidapi.com/screenname.php?screenname={handle}"
                res_profile = await client.get(profile_url, headers=self.headers)
                
                if res_profile.status_code == 404:
                    raise ProfileNotFoundError(f"Account @{handle} was not found on X.")
                if res_profile.status_code == 401 or res_profile.status_code == 403:
                    raise ScraperError("Invalid RapidAPI key or unauthorized access.")
                res_profile.raise_for_status()
                
                profile_data = res_profile.json()
                if not profile_data or "id" not in profile_data:
                    # Some endpoints return {"error": "..."} instead of 404
                    if "error" in profile_data:
                        raise ProfileNotFoundError(f"Account @{handle} error: {profile_data['error']}")
                    raise ScraperError("Empty or malformed user profile data returned.")

                # 2. Fetch user timeline (latest tweets)
                timeline_url = f"https://twitter-api45.p.rapidapi.com/timeline.php?screenname={handle}"
                res_timeline = await client.get(timeline_url, headers=self.headers)
                res_timeline.raise_for_status()
                timeline_data = res_timeline.json()
                
            except httpx.HTTPStatusError as exc:
                raise ScraperError(f"API request failed with status: {exc.response.status_code}")
            except httpx.RequestError as exc:
                raise ScraperError(f"Network error trying to scrape profile: {exc}")

        # Parse profile details
        # The schema expected by ML model requires: followers, following, listed_count, default_profile, default_profile_image, account_created_at
        # Try to parse different variants of key names depending on the exact schema returned by the scraper.
        followers = profile_data.get("followers_count", profile_data.get("followers"))
        following = profile_data.get("friends_count", profile_data.get("following"))
        total_posts = profile_data.get("statuses_count", profile_data.get("totalPosts", profile_data.get("statuses")))
        listed_count = profile_data.get("listed_count", profile_data.get("listedCount"))
        
        # account_created_at parsing
        created_at_raw = profile_data.get("created_at")
        account_created_at = None
        if created_at_raw:
            try:
                # X API format: "Wed Aug 29 17:12:58 +0000 2012"
                account_created_at = datetime.strptime(created_at_raw, "%a %b %d %H:%M:%S %z %Y")
            except ValueError:
                try:
                    account_created_at = datetime.fromisoformat(created_at_raw.replace("Z", "+00:00"))
                except ValueError:
                    pass

        profile_obj = Profile(
            username=profile_data.get("screen_name", profile_data.get("username", handle)),
            displayName=profile_data.get("name", profile_data.get("displayName", handle)),
            bio=profile_data.get("description", profile_data.get("bio", "")),
            verified=bool(profile_data.get("verified", False)),
            followers=int(followers) if followers is not None else None,
            following=int(following) if following is not None else None,
            totalPosts=int(total_posts) if total_posts is not None else None,
            listedCount=int(listed_count) if listed_count is not None else None,
            accountCreatedAt=account_created_at,
            avatarUrl=profile_data.get("profile_image_url_https", profile_data.get("avatarUrl")),
            defaultProfile=bool(profile_data.get("default_profile", False)),
            defaultProfileImage=bool(profile_data.get("default_profile_image", False))
        )

        # Parse posts list
        raw_posts = timeline_data.get("timeline", timeline_data.get("tweets", []))
        posts = []
        for tweet in raw_posts:
            # Skip retweets to assess the user's actual original writing style
            if tweet.get("retweeted") or tweet.get("text", "").startswith("RT @"):
                continue
                
            text = tweet.get("text", "")
            created_at_tweet = None
            if tweet.get("created_at"):
                try:
                    created_at_tweet = datetime.fromisoformat(tweet["created_at"].replace("Z", "+00:00"))
                except ValueError:
                    pass

            urls = [u.get("expanded_url", "") for u in tweet.get("entities", {}).get("urls", []) if u.get("expanded_url")]
            
            posts.append(Post(
                text=text,
                timestamp=created_at_tweet,
                urls=urls
            ))

        return RawProfile(
            platform=Platform.X,
            extractedAt=datetime.now(timezone.utc),
            profile=profile_obj,
            posts=posts
        )
