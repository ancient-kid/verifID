from typing import Any, Dict, List, Tuple
from app.ml_bridge import get_feature_importances

FRAGMENTS = {
    ("followers_following_ratio", "suspicious"): "it follows far more accounts than follow it back",
    ("followers_following_ratio", "genuine"): "it has a strong follower-to-following ratio",
    ("default_profile_image", "suspicious"): "it still uses the default avatar",
    ("default_profile_image", "genuine"): "it uses a custom profile image",
    ("default_profile", "suspicious"): "it uses default layout and theme settings",
    ("account_age_days", "suspicious"): "it was created very recently",
    ("account_age_days", "genuine"): "it has an established history",
    ("duplicate_tweet_ratio", "suspicious"): "it posts repetitive duplicate tweets",
    ("tweet_similarity", "suspicious"): "its posts are highly similar and templated",
    ("url_ratio", "suspicious"): "most of its posts contain external links",
    ("username_entropy", "suspicious"): "its username handle appears randomized",
    ("bio_exists", "suspicious"): "it lacks a custom bio description",
    ("verified", "genuine"): "it carries the verified checkmark",
    ("listed_count", "genuine"): "it is featured in public lists"
}

def get_risk_tier(fake_probability: float, is_incomplete: bool = False) -> str:
    """
    Get the human-readable risk tier based on fake probability and completeness.
    """
    if is_incomplete:
        return "Insufficient Data"
    
    if fake_probability < 0.20:
        return "Genuine"
    elif fake_probability < 0.4555:
        return "Monitor"
    elif fake_probability < 0.75:
        return "High Risk"
    else:
        return "Confirmed Flag"

def explain_prediction(
    features: Dict[str, float],
    raw_profile: Any,
    fake_probability: float,
    threshold: float
) -> Tuple[List[Dict[str, Any]], str]:
    """
    Inspect feature values and build a list of explanation reasons and a summary sentence.
    
    Returns:
        A tuple: (reasons list, summary string)
    """
    profile = raw_profile.profile
    posts = raw_profile.posts
    
    importances = get_feature_importances()
    max_imp = max(importances.values()) if importances else 1.0
    
    reasons = []
    
    def add_reason(code: str, title: str, detail: str, direction: str, base_severity: float, feature: str, value: float):
        imp = importances.get(feature, 0.05)
        # Scale severity based on local severity and global feature importance
        severity = base_severity * (0.4 + 0.6 * (imp / max_imp))
        reasons.append({
            "code": code,
            "title": title,
            "detail": detail,
            "direction": direction,
            "severity": round(min(max(severity, 0.0), 1.0), 3),
            "feature": feature,
            "value": float(value)
        })

    # Rule 1: followers_following_ratio
    ratio = features.get("followers_following_ratio", 0.0)
    following = profile.following or 0
    followers = profile.followers or 0
    if ratio < 0.1 and following > 50:
        add_reason(
            code="mass_following",
            title="Mass-follow pattern",
            detail=f"Follows {following} accounts but only {followers} follow back (ratio {ratio:.3f}).",
            direction="suspicious",
            base_severity=0.9,
            feature="followers_following_ratio",
            value=ratio
        )
    elif ratio > 5.0 and followers > 100:
        add_reason(
            code="mass_following",
            title="Strong follower base",
            detail=f"Has a high follower-to-following ratio of {ratio:.1f} ({followers} followers vs {following} following).",
            direction="genuine",
            base_severity=0.8,
            feature="followers_following_ratio",
            value=ratio
        )

    # Rule 2: default_profile_image
    def_img = features.get("default_profile_image", 0.0)
    if def_img == 1.0:
        add_reason(
            code="default_avatar",
            title="Default avatar",
            detail="Account is still using the default avatar image.",
            direction="suspicious",
            base_severity=0.8,
            feature="default_profile_image",
            value=def_img
        )
    else:
        add_reason(
            code="custom_avatar",
            title="Custom avatar",
            detail="Account has uploaded a custom profile picture.",
            direction="genuine",
            base_severity=0.5,
            feature="default_profile_image",
            value=def_img
        )

    # Rule 3: default_profile
    def_prof = features.get("default_profile", 0.0)
    if def_prof == 1.0:
        add_reason(
            code="default_theme",
            title="Default theme",
            detail="Account is using the default profile theme and settings.",
            direction="suspicious",
            base_severity=0.6,
            feature="default_profile",
            value=def_prof
        )

    # Rule 4: account_age_days
    age = features.get("account_age_days", 0.0)
    if age < 30:
        add_reason(
            code="new_account",
            title="New account",
            detail=f"Created very recently ({age:.0f} days ago).",
            direction="suspicious",
            base_severity=0.8,
            feature="account_age_days",
            value=age
        )
    elif age > 730:
        years = age / 365.25
        add_reason(
            code="established_account",
            title="Established account",
            detail=f"Active for over {years:.1f} years (created {age:.0f} days ago).",
            direction="genuine",
            base_severity=0.8,
            feature="account_age_days",
            value=age
        )

    # Rule 5: duplicate_tweet_ratio
    dup = features.get("duplicate_tweet_ratio", 0.0)
    if dup > 0.2:
        add_reason(
            code="duplicate_tweets",
            title="Repetitive content",
            detail=f"{dup * 100:.0f}% of recent posts are exact duplicates.",
            direction="suspicious",
            base_severity=0.85,
            feature="duplicate_tweet_ratio",
            value=dup
        )

    # Rule 6: tweet_similarity
    sim = features.get("tweet_similarity", 0.0)
    if sim > 0.5:
        add_reason(
            code="tweet_similarity",
            title="High text similarity",
            detail=f"Recent posts are highly similar (similarity score {sim:.2f}), suggesting automated templates.",
            direction="suspicious",
            base_severity=0.8,
            feature="tweet_similarity",
            value=sim
        )

    # Rule 7: url_ratio
    url_r = features.get("url_ratio", 0.0)
    if url_r > 0.5:
        add_reason(
            code="url_ratio",
            title="Link sharing pattern",
            detail=f"{url_r * 100:.0f}% of recent posts contain external links.",
            direction="suspicious",
            base_severity=0.7,
            feature="url_ratio",
            value=url_r
        )

    # Rule 8: username_entropy
    ent = features.get("username_entropy", 0.0)
    u_len = features.get("username_length", 0.0)
    if ent > 3.8 and u_len > 10:
        add_reason(
            code="randomized_handle",
            title="Randomized handle",
            detail=f"Handle has high randomness (entropy {ent:.2f}), typical of auto-generated accounts.",
            direction="suspicious",
            base_severity=0.7,
            feature="username_entropy",
            value=ent
        )

    # Rule 9: bio_exists
    bio_ex = features.get("bio_exists", 1.0)
    if bio_ex == 0.0:
        add_reason(
            code="empty_bio",
            title="Empty biography",
            detail="Profile lacks a custom biography or description.",
            direction="suspicious",
            base_severity=0.6,
            feature="bio_exists",
            value=bio_ex
        )

    # Rule 10: verified
    ver = features.get("verified", 0.0)
    if ver == 1.0:
        add_reason(
            code="verified_badge",
            title="Verified account",
            detail="The account carries X's verification badge.",
            direction="genuine",
            base_severity=0.95,
            feature="verified",
            value=ver
        )

    # Rule 11: listed_count
    listed = features.get("listed_count", 0.0)
    if listed > 5:
        add_reason(
            code="listed_count",
            title="Curated in lists",
            detail=f"The account is included in {listed:.0f} public lists, suggesting recognized status.",
            direction="genuine",
            base_severity=0.7,
            feature="listed_count",
            value=listed
        )

    # Sort reasons: suspicious first, then sorted by severity descending
    suspicious_reasons = sorted([r for r in reasons if r["direction"] == "suspicious"], key=lambda r: r["severity"], reverse=True)
    genuine_reasons = sorted([r for r in reasons if r["direction"] == "genuine"], key=lambda r: r["severity"], reverse=True)
    
    sorted_reasons = suspicious_reasons + genuine_reasons

    # Build summary sentence
    is_bot = fake_probability >= threshold
    if is_bot:
        active_reasons = suspicious_reasons
        prefix = "This account shows several bot-like signals: "
        fallback = "This account exhibits a high probability of being a bot or automated profile."
    else:
        active_reasons = genuine_reasons
        prefix = "This account appears genuine: "
        fallback = "This account shows strong signals of being a human-operated and authentic profile."

    active_fragments = []
    for r in active_reasons:
        frag = FRAGMENTS.get((r["feature"], r["direction"]))
        if frag and frag not in active_fragments:
            active_fragments.append(frag)
            if len(active_fragments) >= 3:
                break
                
    if active_fragments:
        if len(active_fragments) == 1:
            summary = prefix + active_fragments[0] + "."
        elif len(active_fragments) == 2:
            summary = prefix + f"{active_fragments[0]} and {active_fragments[1]}."
        else:
            summary = prefix + f"{active_fragments[0]}, {active_fragments[1]}, and {active_fragments[2]}."
    else:
        summary = fallback

    return sorted_reasons, summary
