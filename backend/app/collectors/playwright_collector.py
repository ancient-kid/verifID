"""Playwright-based live collector for X profiles.

Mirrors the Chrome extension's capture strategy on the server: load the
profile page in headless Chromium and intercept X's own GraphQL responses
(UserByScreenName / UserTweets). Those payloads carry the full legacy user
object (followers_count, friends_count, statuses_count, listed_count,
created_at, default_profile, default_profile_image) — the strong features the
rendered DOM does not reliably expose. Parsing uses tolerant deep-search, like
the extension's twitterParser.js, because X periodically reshapes the response.
"""

import asyncio
from datetime import datetime, timezone
from typing import Any, Callable

from app.collectors.base import BaseCollector, ProfileNotFoundError, ScraperError

# Locate and add the 'ml/' directory to the Python path
import sys
from pathlib import Path
_ML_ROOT = Path(__file__).resolve().parent.parent.parent.parent / "ml"
if str(_ML_ROOT) not in sys.path:
    sys.path.insert(0, str(_ML_ROOT))

from schemas.raw_profile import RawProfile, Profile, Post, Platform

USER_NEEDLES = ("UserByScreenName", "UserResultByScreenName")
TWEET_NEEDLES = ("UserTweetsAndReplies", "UserTweets", "UserMedia")

MAX_TWEETS = 40
MAX_WALK_NODES = 20000
PAGE_TIMEOUT_MS = 30000
USER_CAPTURE_TIMEOUT_S = 25.0
TWEETS_EXTRA_WAIT_S = 6.0


def _deep_find(root: Any, predicate: Callable[[dict], bool]) -> list[dict]:
    """Breadth-tolerant search for dict nodes matching a predicate."""
    found: list[dict] = []
    stack = [root]
    visited = 0
    while stack and visited < MAX_WALK_NODES:
        node = stack.pop()
        visited += 1
        if isinstance(node, dict):
            if predicate(node):
                found.append(node)
            stack.extend(v for v in node.values() if isinstance(v, (dict, list)))
        elif isinstance(node, list):
            stack.extend(v for v in node if isinstance(v, (dict, list)))
    return found


def _parse_x_datetime(value: Any) -> datetime | None:
    """Parse X's date formats: 'Wed Aug 29 17:12:58 +0000 2012' or ISO."""
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%a %b %d %H:%M:%S %z %Y")
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _parse_user_payload(payload: dict) -> Profile | None:
    """Extract the user object from a captured UserByScreenName payload."""
    result = next(
        iter(_deep_find(
            payload,
            lambda n: isinstance(n.get("legacy"), dict)
            and n["legacy"].get("followers_count") is not None,
        )),
        None,
    )
    core: dict = {}
    blue_verified = False
    verification: dict = {}

    if result is not None:
        legacy = result["legacy"]
        core = result.get("core") or {}
        blue_verified = bool(result.get("is_blue_verified"))
        verification = result.get("verification") or {}
    else:
        legacy = next(
            iter(_deep_find(
                payload,
                lambda n: n.get("followers_count") is not None
                and n.get("friends_count") is not None,
            )),
            None,
        )
        if legacy is None:
            return None

    # X occasionally migrates fields out of `legacy`; deep-search as fallback.
    listed_count = legacy.get("listed_count")
    if listed_count is None:
        listed_node = next(
            iter(_deep_find(payload, lambda n: n.get("listed_count") is not None)),
            None,
        )
        listed_count = listed_node.get("listed_count") if listed_node else None

    created_at = _parse_x_datetime(legacy.get("created_at") or core.get("created_at"))

    avatar = legacy.get("profile_image_url_https") or ""
    if not avatar and result is not None:
        avatar = ((result.get("avatar") or {}).get("image_url")) or ""

    def _to_int(value: Any) -> int | None:
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    return Profile(
        username=legacy.get("screen_name") or core.get("screen_name") or "",
        displayName=legacy.get("name") or core.get("name") or "",
        bio=legacy.get("description") or "",
        verified=bool(
            legacy.get("verified") or blue_verified or verification.get("verified")
        ),
        followers=_to_int(legacy.get("followers_count")),
        following=_to_int(legacy.get("friends_count")),
        totalPosts=_to_int(legacy.get("statuses_count")),
        listedCount=_to_int(listed_count),
        accountCreatedAt=created_at,
        avatarUrl=avatar.replace("_normal.", "_400x400.") if avatar else None,
        defaultProfile=bool(legacy.get("default_profile")),
        defaultProfileImage=bool(legacy.get("default_profile_image")),
    )


def _detect_unavailable(payload: dict) -> str | None:
    """Return a reason string if the payload marks the account unavailable."""
    unavailable = next(
        iter(_deep_find(payload, lambda n: n.get("__typename") == "UserUnavailable")),
        None,
    )
    if unavailable is not None:
        return unavailable.get("reason") or "unavailable"
    data = payload.get("data")
    if isinstance(data, dict) and not any(
        v for v in data.values() if v not in (None, {}, [])
    ):
        return "not_found"
    return None


def _parse_tweets_payload(payload: dict) -> list[Post]:
    """Extract original tweets (no retweets) from a timeline payload."""
    posts: list[Post] = []
    seen: set[str] = set()
    for tweet in _deep_find(
        payload,
        lambda n: isinstance(n.get("full_text"), str) and "entities" in n,
    ):
        text = tweet.get("full_text", "")
        key = tweet.get("id_str") or f"{text}|{tweet.get('created_at')}"
        if key in seen:
            continue
        seen.add(key)
        if text.startswith("RT @") or tweet.get("retweeted_status_result"):
            continue
        entities = tweet.get("entities") or {}
        media = (tweet.get("extended_entities") or {}).get("media") or []
        posts.append(Post(
            text=text,
            timestamp=_parse_x_datetime(tweet.get("created_at")),
            hashtags=[h.get("text", "") for h in entities.get("hashtags") or []],
            mentions=[m.get("screen_name", "") for m in entities.get("user_mentions") or []],
            urls=[u.get("expanded_url") or u.get("url", "") for u in entities.get("urls") or []],
            hasMedia=len(media) > 0,
        ))
        if len(posts) >= MAX_TWEETS:
            break
    return posts


class PlaywrightCollector(BaseCollector):
    """Scrape an X profile with headless Chromium by intercepting GraphQL."""

    async def collect(self, handle: str) -> RawProfile:
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            raise ScraperError(
                "Playwright is not installed. Run: pip install playwright && playwright install chromium"
            )

        captured: dict[str, Any] = {"user": None, "unavailable": None}
        tweet_payloads: list[dict] = []
        user_seen = asyncio.Event()
        tweets_seen = asyncio.Event()

        async def on_response(response) -> None:
            url = response.url
            try:
                if any(n in url for n in USER_NEEDLES):
                    payload = await response.json()
                    reason = _detect_unavailable(payload)
                    if reason and captured["user"] is None:
                        captured["unavailable"] = reason
                    profile = _parse_user_payload(payload)
                    if profile is not None:
                        captured["user"] = profile
                        captured["unavailable"] = None
                    user_seen.set()
                elif any(n in url for n in TWEET_NEEDLES):
                    tweet_payloads.append(await response.json())
                    tweets_seen.set()
            except Exception:
                # Never let a malformed response abort the capture loop.
                pass

        try:
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=True)
                context = await browser.new_context(
                    locale="en-US",
                    viewport={"width": 1280, "height": 900},
                )
                page = await context.new_page()

                # Skip heavy assets — we only need the XHR/fetch JSON.
                await page.route(
                    "**/*",
                    lambda route: route.abort()
                    if route.request.resource_type in ("image", "media", "font")
                    else route.continue_(),
                )
                page.on("response", on_response)

                try:
                    await page.goto(
                        f"https://x.com/{handle}",
                        wait_until="domcontentloaded",
                        timeout=PAGE_TIMEOUT_MS,
                    )
                except Exception as exc:
                    await browser.close()
                    raise ScraperError(f"Failed to load x.com profile page: {exc}")

                try:
                    await asyncio.wait_for(user_seen.wait(), USER_CAPTURE_TIMEOUT_S)
                except asyncio.TimeoutError:
                    pass

                # Best-effort: give the timeline a moment to stream in.
                if captured["user"] is not None and not tweet_payloads:
                    try:
                        await asyncio.wait_for(tweets_seen.wait(), TWEETS_EXTRA_WAIT_S)
                    except asyncio.TimeoutError:
                        pass

                await browser.close()
        except ScraperError:
            raise
        except Exception as exc:
            raise ScraperError(f"Playwright scraping failed: {exc}")

        if captured["unavailable"]:
            raise ProfileNotFoundError(
                f"Account @{handle} is unavailable on X ({captured['unavailable']})."
            )
        if captured["user"] is None:
            raise ScraperError(
                f"Could not capture profile data for @{handle}. "
                "X may be rate-limiting or requiring login for this page."
            )

        posts: list[Post] = []
        for payload in tweet_payloads:
            posts.extend(_parse_tweets_payload(payload))
            if len(posts) >= MAX_TWEETS:
                posts = posts[:MAX_TWEETS]
                break

        return RawProfile(
            platform=Platform.X,
            extractedAt=datetime.now(timezone.utc),
            profile=captured["user"],
            posts=posts,
        )
