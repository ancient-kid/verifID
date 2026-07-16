import os
import pickle
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier

MODEL_PATH = 'rf_model.pkl'
SCALER_PATH = 'rf_scaler.pkl'

def calculate_features(username, fullname, bio, has_pic, has_url, is_private, posts, followers, follows):
    # 1. profile pic
    profile_pic = 1 if has_pic.lower() in ['yes', 'y', '1', 'true'] else 0

    # 2. nums/length username
    nums_length_username = sum(c.isdigit() for c in username) / len(username) if len(username) > 0 else 0.0

    # 3. fullname words
    fullname_words = len(fullname.strip().split())

    # 4. nums/length fullname
    nums_length_fullname = sum(c.isdigit() for c in fullname) / len(fullname) if len(fullname) > 0 else 0.0

    # 5. name==username
    name_eq_username = 1 if username.lower() == fullname.lower() and len(username) > 0 else 0

    # 6. description length
    description_length = len(bio)

    # 7. external URL
    external_url = 1 if has_url.lower() in ['yes', 'y', '1', 'true'] else 0

    # 8. private
    private = 1 if is_private.lower() in ['yes', 'y', '1', 'true'] else 0

    # 9. #posts
    num_posts = int(posts) if posts.isdigit() else 0

    # 10. #followers
    num_followers = int(followers) if followers.isdigit() else 0

    # 11. #follows
    num_follows = int(follows) if follows.isdigit() else 0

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

    feature_names = [
        'profile pic', 'nums/length username', 'fullname words',
        'nums/length fullname', 'name==username', 'description length',
        'external URL', 'private', '#posts', '#followers', '#follows'
    ]

    return pd.DataFrame([features], columns=feature_names)


def train_and_save_model():
    print("Training model for the first time...")
    df_train = pd.read_csv('train.csv')
    x_train = df_train.drop(columns=['fake'])
    y_train = df_train['fake']

    scaler = StandardScaler()
    X_train = scaler.fit_transform(x_train)

    model = RandomForestClassifier(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)

    with open(MODEL_PATH, 'wb') as f:
        pickle.dump(model, f)
    with open(SCALER_PATH, 'wb') as f:
        pickle.dump(scaler, f)

    print("Model trained and saved!\n")
    return model, scaler


def load_model_and_scaler():
    if not os.path.exists(MODEL_PATH) or not os.path.exists(SCALER_PATH):
        return train_and_save_model()

    print("Loading saved model...\n")
    with open(MODEL_PATH, 'rb') as f:
        model = pickle.load(f)
    with open(SCALER_PATH, 'rb') as f:
        scaler = pickle.load(f)
    return model, scaler


def main():
    print("\n" + "=" * 50)
    print("  Instagram Fake Account Detection Predictor")
    print("=" * 50 + "\n")

    username  = input("  1. Username              : ")
    fullname  = input("  2. Full Name             : ")
    bio       = input("  3. Bio / Description     : ")
    has_pic   = input("  4. Profile picture?      (Yes/No): ")
    has_url   = input("  5. External URL in bio?  (Yes/No): ")
    is_private= input("  6. Private account?      (Yes/No): ")
    posts     = input("  7. Number of Posts       : ")
    followers = input("  8. Number of Followers   : ")
    follows   = input("  9. Number of Following   : ")

    features_df = calculate_features(
        username, fullname, bio, has_pic, has_url, is_private,
        posts, followers, follows
    )

    model, scaler = load_model_and_scaler()

    # Scale and predict
    scaled = scaler.transform(features_df)
    prediction = model.predict(scaled)[0]
    probabilities = model.predict_proba(scaled)[0]

    print("\n" + "=" * 50)
    if prediction == 1:
        print("  🚨  PREDICTION: This account is likely FAKE  🚨")
    else:
        print("  ✅  PREDICTION: This account is likely REAL  ✅")
    print("-" * 50)
    print(f"  Confidence (Real) : {probabilities[0] * 100:.1f}%")
    print(f"  Confidence (Fake) : {probabilities[1] * 100:.1f}%")
    print("=" * 50 + "\n")
if __name__ == "__main__":
    main()
