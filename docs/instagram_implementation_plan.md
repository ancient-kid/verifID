# VerifID — Instagram Support Implementation Plan

Goal: make the browser extension (and the web hand-off + backend) work for
**Instagram** profiles in addition to X, reusing the already-trained Instagram
model (`instagram/rf_model.pkl` + `rf_scaler.pkl`).

## 0. Design principle

X and Instagram use **two independent model contracts**:

| | X | Instagram |
|---|---|---|
| Input | `RawProfile` → `ml/` feature pipeline | 11 flat features |
| Model | `ml/models/random_forest.pkl` (feature registry) | `instagram/rf_model.pkl` + `rf_scaler.pkl` |
| Required fields | followers, following, total_posts, listed_count, account_created_at | username, full_name, bio, followers, following, posts, private, has_pic, external_url |

They **do not share a feature space**, so Instagram is a *parallel path* — NOT
shoehorned into `RawProfile`. Both paths converge on the same `AnalysisResponse`
JSON so the frontend and hand-off page render with minimal change. Every capture
is tagged with `platform: "x" | "instagram"` and the backend dispatches on it.

The 11 Instagram features (order is authoritative — matches the scaler's training
column order in `instagram/predict.py`):

```
profile pic, nums/length username, fullname words, nums/length fullname,
name==username, description length, external URL, private, #posts,
#followers, #follows
```

Data source (extension, logged-in user session): Instagram's web app fetches
`https://www.instagram.com/api/v1/users/web_profile_info/?username=<u>`
(header `x-ig-app-id: 936619743392459`). Response `data.user` carries every raw
field the 11 features need:
`username, full_name, biography, external_url, is_private, is_verified,
profile_pic_url, edge_followed_by.count, edge_follow.count,
edge_owner_to_timeline_media.count`.

---

## 1. Backend — Instagram inference path  (do this first; fully de-risked)

Model already verified: loads in sklearn 1.9.0, `n_features_in_=11`, classes `[0,1]`,
sensible predictions (0.97 fake for spammy, 0.00 for healthy).

**New files (`backend/app/instagram/`):**

1. `schema.py` — `InstagramProfile` + `InstagramCapture` pydantic models with
   camelCase aliases matching the extension's emitted JSON
   (`fullName, hasProfilePic, externalUrl, isPrivate, isVerified, followers,
   following, posts, biography, username`). `platform: Literal["instagram"]`.

2. `features.py` — port `calculate_features` from `instagram/predict.py`, but
   operating on typed/numeric capture fields (not `input()` strings). Returns an
   ordered `DataFrame` with the exact 11 column names. Add a completeness gate:
   `followers`, `following`, `posts` must be present (the binary flags safely
   default to 0/false).

3. `model.py` — load `rf_model.pkl` + `rf_scaler.pkl` once at import (path via
   config, default `<repo>/instagram/`). `predict(capture) -> (p_fake, features)`;
   threshold 0.5; `IncompleteInstagramProfileError(missing)`.

4. `explainer.py` — map each of the 11 features to a human-readable
   suspicious/genuine `ReasonResponse` + severity, and a one-line `summary`
   (e.g. "digit-heavy username", "no profile picture", "following ≫ followers",
   "empty bio", "private + very few posts"). Mirrors the X `explainer.py` output
   shape so `ReasonList` renders unchanged.

**Wire into `backend/main.py`:**

5. Make `/analyze` **platform-aware**. Peek `payload["capture"]["platform"]`
   (or top-level `platform`). If `"instagram"` → run IG path and build the same
   `AnalysisResponse`; else the existing X path. IG's `IncompleteInstagramProfileError`
   maps to the same "Insufficient Data" response the X path already produces.

6. `config.py` — add `INSTAGRAM_MODEL_DIR` (default `<repo>/instagram`).

**`AnalysisResponse` reuse:** keep the shape identical. `features` carries the 11
IG features; `profile` is a superset — add optional IG fields to
`ProfileResponse` (`fullName, isPrivate, hasProfilePic, externalUrl`) left null
for X. `url` becomes `https://instagram.com/<username>`.

**Test:** `backend` unit test feeding a sample IG capture through `/analyze`
asserting verdict + reasons (reuse the two sanity vectors already validated).

---

## 2. Extension — Instagram capture

Mirror the X trio (hook → parser → collector), platform-selected at runtime.

**`manifest.json`:**
- `host_permissions`: add `https://www.instagram.com/*`.
- Add MAIN-world content_script entry for instagram matches → `page/instagram-hook.js`.
- Add ISOLATED entry for instagram matches → `utils/instagramDom.js`,
  `parsers/instagramParser.js`, `collectors/instagramCollector.js`, `content/content.js`.
- Generalize `action.default_title` → "Analyze Profile".

**New `page/instagram-hook.js`** (MAIN world, mirrors `page-hook.js`):
wrap `fetch`/`XHR`, classify URLs containing `web_profile_info` (kind `user`) and
`feed/user` / `api/v1/users/.../info` (kind `posts`, optional), buffer + replay,
`postMessage` with `source: "verifid-page-hook"`.

**New `parsers/instagramParser.js`:** deep-find `data.user` (or the bare user
object), map to an Instagram capture:
```
{ platform:"instagram", extractedAt, profile:{ username, fullName, biography,
  hasProfilePic, externalUrl, isPrivate, isVerified, followers, following, posts } }
```
plus a DOM fallback in **`utils/instagramDom.js`** (header stats, private/verified
badges, pic presence) for when the API response wasn't captured.

**New `collectors/instagramCollector.js`:** mirrors `twitterCollector.js` —
listen for hook payloads, replay on capture, prefer API over DOM.

**`content/content.js`:** make platform-aware. Detect `location.host`; register
the right collector; respond to a generalized `CAPTURE_PROFILE` message (keep
`CAPTURE_X_PROFILE` as alias). `PING` reports platform + readiness.

**`popup/popup.js`:** detect active-tab host (x.com/twitter.com vs instagram.com),
pick the URL pattern + capture message accordingly, inject the correct script
bundle. Classify + "Detailed Analysis" hand-off work unchanged (capture already
carries `platform`; base64 → `/analyze?data=`). Update copy/labels.

**Native host (optional, for popup CLASSIFY):** `ml/inference/native_host.py`
currently only knows X. Either (a) route IG captures to the new backend `/analyze`
over HTTP from the popup instead of the native host, or (b) extend the host to
dispatch on `platform`. Recommend (a) — aligns with the memory's "extension →
FastAPI over HTTP, retire native messaging" pivot.

---

## 3. Frontend — platform-aware rendering

- `lib/types.ts`: add `platform?` and optional IG fields to `ProfileResponse`.
- `components/ProfileHeader.tsx` / `ResultCard.tsx`: show a platform badge; when
  `platform==="instagram"` show Posts / Followers / Following / Private / Verified /
  Has-pic instead of X-only tiles (Listed In, account-created). `ReasonList` and
  the gauge are generic — no change.
- Footer/home copy: generalize "X's GraphQL API" → "the platform's API".

---

## 4. (Optional) Instagram URL scraping — `/analyze-url`

Lower priority; logged-out `web_profile_info` is aggressively rate-limited/login-
walled (same class of problem as X). If desired later: add a
`PlaywrightInstagramCollector` that loads `instagram.com/<user>` headless and
intercepts `web_profile_info`, dispatched by a `platform` hint on the URL request.
Extension-first is the reliable path because it rides the user's logged-in session.

---

## 5. Sequencing & verification

1. **Backend IG path** (§1) + unit test — self-contained, no browser needed.
2. **Extension** (§2) — load unpacked, open a real IG profile, Analyze, confirm
   capture JSON + classify verdict.
3. **Frontend** (§3) — "Detailed Analysis" hand-off renders IG result.
4. End-to-end: known-fake and known-real IG accounts through both popup and web.

## Risks / notes

- **sklearn pickle compatibility** — ✅ already verified in `backend/venv` (1.9.0).
  Keep the model files where they are; reference by path (no re-training needed).
- **Feature column order** must match the scaler exactly — use the 11-name list
  above verbatim; build the DataFrame with those column names.
- **Logged-out scraping** is unreliable → extension (logged-in session) is the
  primary capture path, exactly like X.
- **`.h5` Keras model** in `instagram/` is unused by `predict.py`; ignore it
  (avoids a TensorFlow dependency in the backend).
- Keep the `AnalysisResponse` contract stable so the hand-off page is untouched
  except for platform-conditional tiles.
