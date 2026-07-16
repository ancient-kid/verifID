import pandas as pd
from app.instagram.schema import InstagramProfile

# Authoritative feature column order for the scaler
FEATURE_NAMES = [
    'profile pic', 'nums/length username', 'fullname words',
    'nums/length fullname', 'name==username', 'description length',
    'external URL', 'private', '#posts', '#followers', '#follows'
]

def check_completeness(profile: InstagramProfile) -> list[str]:
    """
    Check if required statistical metrics are present in the profile.
    """
    missing = []
    if profile.followers is None:
        missing.append("followers")
    if profile.following is None:
        missing.append("following")
    if profile.posts is None:
        missing.append("posts")
    return missing

def calculate_features(profile: InstagramProfile) -> pd.DataFrame:
    """
    Calculate the 11 features from an InstagramProfile object, aligned to the model's contract.
    """
    profile_pic = 1 if profile.has_profile_pic else 0
    
    username = profile.username
    nums_length_username = sum(c.isdigit() for c in username) / len(username) if len(username) > 0 else 0.0
    
    fullname = profile.full_name
    fullname_words = len(fullname.strip().split())
    nums_length_fullname = sum(c.isdigit() for c in fullname) / len(fullname) if len(fullname) > 0 else 0.0
    
    name_eq_username = 1 if username.lower() == fullname.lower() and len(username) > 0 else 0
    
    description_length = len(profile.biography)
    
    external_url = 1 if profile.external_url else 0
    
    private = 1 if profile.is_private else 0
    
    num_posts = profile.posts if profile.posts is not None else 0
    num_followers = profile.followers if profile.followers is not None else 0
    num_follows = profile.following if profile.following is not None else 0

    features = [
        profile_pic,
        nums_length_username,
        fullname_words,
        nums_length_fullname,
        name_eq_username,
        description_length,
        external_url,
        private,
        num_posts,
        num_followers,
        num_follows
    ]

    return pd.DataFrame([features], columns=FEATURE_NAMES)
