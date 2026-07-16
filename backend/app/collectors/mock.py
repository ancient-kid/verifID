from datetime import datetime, timezone, timedelta
from app.collectors.base import BaseCollector

# Locate and add the 'ml/' directory to the Python path
import sys
from pathlib import Path
_ML_ROOT = Path(__file__).resolve().parent.parent.parent.parent / "ml"
if str(_ML_ROOT) not in sys.path:
    sys.path.insert(0, str(_ML_ROOT))

from schemas.raw_profile import RawProfile, Profile, Post, Platform

class MockCollector(BaseCollector):
    """Deterministic synthetic profile generator for demo purposes."""

    async def collect(self, handle: str) -> RawProfile:
        # Determine profile type based on username features
        handle_lower = handle.lower()
        seed = sum(ord(c) for c in handle)
        
        if any(keyword in handle_lower for keyword in ["bot", "crypto", "spam", "deal", "free", "airdrop"]):
            profile_type = "bot"
        elif any(keyword in handle_lower for keyword in ["real", "official", "tech", "dev", "human", "verified"]):
            profile_type = "human"
        else:
            types = ["bot", "monitor", "human"]
            profile_type = types[seed % len(types)]

        extracted_at = datetime.now(timezone.utc)
        
        if profile_type == "bot":
            profile = Profile(
                username=handle,
                displayName=f"{handle.capitalize()} 🚀",
                bio="Crypto investor 🚀 NFT enthusiast. DM for partnerships. Let's make money together!",
                verified=False,
                followers=12,
                following=4200,
                totalPosts=120,
                listedCount=0,
                accountCreatedAt=extracted_at - timedelta(days=12),
                avatarUrl=None,
                defaultProfile=True,
                defaultProfileImage=True
            )
            posts = [
                Post(text="Earn $1000 daily with this simple trick! Click the link: https://bit.ly/fake-earning", urls=["https://bit.ly/fake-earning"]),
                Post(text="Join my Discord channel for daily crypto calls! https://bit.ly/fake-earning", urls=["https://bit.ly/fake-earning"]),
                Post(text="DM me if you want to collaborate! Link: https://bit.ly/fake-earning", urls=["https://bit.ly/fake-earning"]),
                Post(text="Earn $1000 daily with this simple trick! Click the link: https://bit.ly/fake-earning", urls=["https://bit.ly/fake-earning"]),
                Post(text="Join my Discord channel for daily crypto calls! https://bit.ly/fake-earning", urls=["https://bit.ly/fake-earning"]),
            ]
        elif profile_type == "monitor":
            profile = Profile(
                username=handle,
                displayName=f"{handle.capitalize()} (Updates)",
                bio="Just posting my thoughts. Fan of football and movies. Standard views.",
                verified=False,
                followers=245,
                following=512,
                totalPosts=890,
                listedCount=2,
                accountCreatedAt=extracted_at - timedelta(days=240),
                avatarUrl="https://abs.twimg.com/images/themes/theme1/bg.png",
                defaultProfile=False,
                defaultProfileImage=False
            )
            posts = [
                Post(text="That match last night was incredible. What a comeback by the team!", hashtags=["football"]),
                Post(text="Highly recommend checking out the new season of this show. It's fantastic.", urls=["https://imdb.com"]),
                Post(text="Going live in a bit. Join us for a chat!", urls=["https://youtube.com"]),
                Post(text="Beautiful weather outside today. Perfect for a walk.", mentions=["friends"]),
                Post(text="Just finished reading a new book. Highly recommend it.", urls=["https://amazon.com"])
            ]
        else:  # human
            profile = Profile(
                username=handle,
                displayName=f"{handle.capitalize()} (Verified)",
                bio="Software engineer, researcher, and coffee lover. Building things at the intersection of AI and Web.",
                verified=True,
                followers=15420,
                following=382,
                totalPosts=4250,
                listedCount=124,
                accountCreatedAt=extracted_at - timedelta(days=1450),
                avatarUrl="https://abs.twimg.com/images/themes/theme14/bg.gif",
                defaultProfile=False,
                defaultProfileImage=False
            )
            posts = [
                Post(text="Had a great time presenting at the workshop today. Thanks to everyone who attended!"),
                Post(text="Just finished reading a fascinating paper on LLMs. The future is exciting."),
                Post(text="Beautiful morning for a run! 🏃‍♂️☕"),
                Post(text="Exciting new updates coming to the open source project next week. Stay tuned!", hashtags=["opensource", "ai"]),
                Post(text="Great discussion on system architectures in our team meeting today.")
            ]

        return RawProfile(
            platform=Platform.X,
            extractedAt=extracted_at,
            profile=profile,
            posts=posts
        )
