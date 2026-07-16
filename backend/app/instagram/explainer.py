from typing import Any, Dict, List, Tuple

IG_FRAGMENTS = {
    ("profile pic", "suspicious"): "it lacks a custom profile picture",
    ("profile pic", "genuine"): "it uses a custom profile picture",
    ("nums/length username", "suspicious"): "its handle contains a high density of numbers",
    ("name==username", "suspicious"): "its username and full name are identical",
    ("description length", "suspicious"): "it has an empty profile bio",
    ("#follows", "suspicious"): "it follows far more accounts than follow it back",
    ("#followers", "genuine"): "it has a strong follower base",
    ("#posts", "suspicious"): "it has no published posts",
    ("#posts", "genuine"): "it has an active history of posts",
    ("private", "suspicious"): "it is private with very few posts"
}

def get_instagram_feature_importances() -> Dict[str, float]:
    """
    Get the feature importances from the loaded Instagram model.
    """
    from app.instagram.model import _load_model_and_scaler
    model, _ = _load_model_and_scaler()
    names = [
        'profile pic', 'nums/length username', 'fullname words',
        'nums/length fullname', 'name==username', 'description length',
        'external URL', 'private', '#posts', '#followers', '#follows'
    ]
    importances = model.feature_importances_
    return {name: float(imp) for name, imp in zip(names, importances)}

def get_instagram_risk_tier(fake_probability: float, is_incomplete: bool = False) -> str:
    if is_incomplete:
        return "Insufficient Data"
    
    # Classification tuned threshold for Instagram is 0.50
    if fake_probability < 0.25:
        return "Genuine"
    elif fake_probability < 0.50:
        return "Monitor"
    elif fake_probability < 0.80:
        return "High Risk"
    else:
        return "Confirmed Flag"

def explain_instagram_prediction(
    features: Dict[str, float],
    capture: Any,
    fake_probability: float,
    threshold: float
) -> Tuple[List[Dict[str, Any]], str]:
    """
    Inspect Instagram feature values and construct human-readable reasons and summary.
    """
    profile = capture.profile
    importances = get_instagram_feature_importances()
    max_imp = max(importances.values()) if importances else 1.0
    
    reasons = []

    def add_reason(code: str, title: str, detail: str, direction: str, base_severity: float, feature: str, value: float):
        imp = importances.get(feature, 0.05)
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

    # 1. Profile picture
    pic = features.get("profile pic", 0.0)
    if pic == 0.0:
        add_reason("no_profile_pic", "No profile picture", "Profile lacks a custom avatar or photo.", "suspicious", 0.8, "profile pic", pic)
    else:
        add_reason("has_profile_pic", "Custom profile picture", "A custom profile picture has been uploaded.", "genuine", 0.4, "profile pic", pic)

    # 2. Username digits
    user_dig = features.get("nums/length username", 0.0)
    if user_dig > 0.20:
        add_reason("digit_dense_username", "Digit-heavy username", f"{user_dig * 100:.0f}% of username characters are numbers, suggesting automation.", "suspicious", 0.8, "nums/length username", user_dig)

    # 3. Full name digits
    name_dig = features.get("nums/length fullname", 0.0)
    if name_dig > 0.15:
        add_reason("digit_dense_fullname", "Digit-heavy name", f"Full name contains an unusually high ratio of numbers ({name_dig * 100:.0f}%).", "suspicious", 0.7, "nums/length fullname", name_dig)

    # 4. Name == username
    eq_name = features.get("name==username", 0.0)
    if eq_name == 1.0:
        add_reason("name_equals_username", "Identical names", "Username and display name are completely identical, a common default bot setting.", "suspicious", 0.5, "name==username", eq_name)

    # 5. Biography length
    bio_len = features.get("description length", 0.0)
    if bio_len == 0.0:
        add_reason("empty_bio", "Empty biography", "Account biography description is completely blank.", "suspicious", 0.5, "description length", bio_len)

    # 6. Followers vs Following
    followers = features.get("#followers", 0.0)
    follows = features.get("#follows", 0.0)
    ratio = follows / (followers + 1)
    if ratio > 5.0 and follows > 100:
        add_reason("mass_following", "Mass-following pattern", f"Following {follows:.0f} accounts but only has {followers:.0f} followers (ratio {ratio:.1f}).", "suspicious", 0.9, "#follows", follows)
    elif followers / (follows + 1) > 4.0 and followers > 200:
        add_reason("strong_follower_base", "Strong follower base", f"Has a strong follower base of {followers:.0f} accounts vs {follows:.0f} followed.", "genuine", 0.8, "#followers", followers)

    # 7. Private and low posts
    private = features.get("private", 0.0)
    posts = features.get("#posts", 0.0)
    if private == 1.0 and posts < 5:
        add_reason("private_low_posts", "Private with sparse posts", f"Account is private and has only uploaded {posts:.0f} posts.", "suspicious", 0.6, "private", private)
    
    # 8. Posts activity
    if posts == 0.0:
        add_reason("no_posts", "No posts", "The account has not published any posts.", "suspicious", 0.6, "#posts", posts)
    elif posts > 50:
        add_reason("active_publisher", "Active poster", f"Established history of posting ({posts:.0f} posts).", "genuine", 0.6, "#posts", posts)

    # 9. External URL
    ext_url = features.get("external URL", 0.0)
    if ext_url == 1.0:
        add_reason("has_external_url", "External link present", "Includes a custom external link in the bio description.", "genuine", 0.3, "external URL", ext_url)

    # Sort reasons: suspicious first, then sorted by severity descending
    suspicious_reasons = sorted([r for r in reasons if r["direction"] == "suspicious"], key=lambda r: r["severity"], reverse=True)
    genuine_reasons = sorted([r for r in reasons if r["direction"] == "genuine"], key=lambda r: r["severity"], reverse=True)
    
    sorted_reasons = suspicious_reasons + genuine_reasons

    # Build summary sentence
    is_bot = fake_probability >= threshold
    if is_bot:
        active_reasons = suspicious_reasons
        prefix = "This Instagram account shows several bot-like signals: "
        fallback = "This Instagram account has a high likelihood of being fake or automated."
    else:
        active_reasons = genuine_reasons
        prefix = "This Instagram account appears genuine: "
        fallback = "This Instagram account displays characteristics consistent with an authentic human profile."

    active_fragments = []
    # Special overrides for composite fragments
    for r in active_reasons:
        feat = r["feature"]
        dir_name = r["direction"]
        
        # Adjust for Followers/Following check
        if feat in ["#followers", "#follows"]:
            feat = "#follows" if dir_name == "suspicious" else "#followers"
            
        frag = IG_FRAGMENTS.get((feat, dir_name))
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
