# VerifID — Web Implementation Plan

Turning the existing **ML + Chrome extension** into a full web product: a website where
anyone can paste an X (Twitter) profile URL and get a **fake / genuine verdict with a
detailed, human-readable explanation of *why***, plus a **"Detailed Analysis"** button in
the extension that hands the captured profile off to that website.

This document is the contract for the `backend/` (FastAPI) and `frontend/` (Next.js)
folders. The ML pipeline in `ml/` is reused as-is — nothing about how the model is
trained or scored changes.

---

## 1. What already exists (do not rebuild)

| Piece | Location | Status |
|-------|----------|--------|
| RandomForest model (25 features) | `ml/models/random_forest.pkl` | trained, ROC-AUC 0.907 |
| Feature contract (single source of truth) | `ml/registry/feature_registry.py` | 25 features |
| `RawProfile` input schema | `ml/schemas/raw_profile.py` | source-agnostic |
| Feature pipeline | `ml/feature_pipeline/` | adapter → 5 stages → vector |
| `Predictor` (adapt → featurize → score) | `ml/inference/predictor.py` | working; has a completeness gate |
| Chrome extension (captures `RawProfile` from X's API) | `extension/` | working |

The website **does not re-implement any of this**. The backend imports `ml/` directly and
reuses the exact adapter + pipeline + model the extension already uses, so a verdict from
the website is identical to a verdict from the extension.

> The v2 ML rebuild described in project memory (LightGBM + BERTweet + fusion) is **not in
> this working copy** — the repo is at v1. The web app targets the v1 RandomForest that is
> actually on disk. When v2 lands, only `backend/app/ml_bridge.py` needs to point at the
> new model; the API contract below is unchanged.

---

## 2. The two ways a profile reaches the model

The hard part of "paste a URL and analyze it" is **getting the profile data**. X does not
let an anonymous server read a profile. There are two entry paths, and the site supports
both:

### Path A — Extension hand-off (100% reliable, no API keys)
The extension already captures a full, accurate `RawProfile` from X's own GraphQL API
(followers, following, created-at, listed-count, default-avatar flags, recent tweets).
When the user clicks **"Detailed Analysis"** in the popup, the extension base64-encodes
that capture and opens:

```
http://localhost:3000/analyze?data=<base64url(RawProfile JSON)>
```

The website decodes it and POSTs it to `POST /analyze`. This is the **primary, always-works**
path and needs no scraper and no keys.

### Path B — Manual URL entry (needs a data provider)
On the landing page the user pastes `https://x.com/<handle>`. The backend's **Collector**
turns the handle into a `RawProfile`:

- **`mock` provider (default)** — deterministic synthetic profile derived from the handle.
  Lets the URL flow be demoed end-to-end with zero configuration. Every response from it is
  flagged `"source": "mock"` and `"is_demo": true` so the UI can label it clearly.
- **`rapidapi` provider** — real scrape via a RapidAPI Twitter endpoint. Activated by setting
  `COLLECTOR_PROVIDER=rapidapi` + `SCRAPER_API_KEY` in `backend/.env`. Must return the strong
  fields (`listed_count`, `default_profile`, `default_profile_image`, `created_at`) or the
  completeness gate rejects the profile.

Both paths converge on the **same** analysis function and the **same** response shape.

```
                                   ┌─────────────────────────────┐
 Extension popup ──"Detailed"──▶   │  Next.js  /analyze?data=...  │
                                   └──────────────┬──────────────┘
                                                  │ POST /analyze {capture}
 Website landing ──paste URL──▶ POST /analyze-url │
        │                                {url}    │
        ▼                                         ▼
   Collector (mock | rapidapi) ──RawProfile──▶  FastAPI
                                                  │
                            ml/ : ExtensionAdapter → feature pipeline → RandomForest
                                                  │
                                        Explainer (rules + feature importances)
                                                  │
                                                  ▼
                                    AnalysisResponse (verdict + reasons)
```

---

## 3. Folder layout

```
verifID/
├── implementation.md          ← this file
├── ml/                        ← existing pipeline + model (reused, unchanged)
├── extension/                 ← existing; popup gets a "Detailed Analysis" button
├── backend/                   ← NEW — FastAPI
│   ├── main.py                ← app, CORS, routes, lifespan
│   ├── requirements.txt       ← fastapi + uvicorn + httpx (+ reuses ml/venv libs)
│   ├── .env.example
│   ├── README.md
│   └── app/
│       ├── config.py          ← pydantic-settings (.env)
│       ├── ml_bridge.py       ← puts ml/ on sys.path; wraps model → features + prob
│       ├── explainer.py       ← feature values → ranked human-readable reasons + tier
│       ├── schemas.py         ← API request/response models
│       ├── analysis.py        ← orchestrates ml_bridge + explainer → AnalysisResponse
│       └── collectors/
│           ├── base.py        ← Collector ABC + errors + URL→handle parsing
│           ├── mock.py        ← deterministic demo provider
│           ├── rapidapi.py    ← real scrape (needs key)
│           └── factory.py     ← pick provider from settings
└── frontend/                  ← NEW — Next.js (App Router, TypeScript)
    ├── package.json
    ├── app/
    │   ├── page.tsx           ← landing: paste URL → result
    │   ├── analyze/page.tsx   ← extension hand-off: ?data= → result
    │   ├── layout.tsx, globals.css
    ├── components/            ← UrlForm, ResultCard, ReasonList, Gauge, ProfileHeader
    └── lib/                   ← api.ts, types.ts, config.ts
```

---


### Frontend
take inspiration from apple website like typography, fonts, color scheme, theme, palette, layout 
use dark mode and light mode from apple website

## 4. Backend API contract

Base URL (dev): `http://localhost:8000`

### `GET /health`
`{ "status": "ok", "model_version": "...", "collector": "mock" }`

### `POST /analyze`
Body: a `RawProfile`-shaped capture (what the extension emits), either bare or wrapped:
```json
{ "capture": { "platform": "x", "extractedAt": "...", "profile": { ... }, "posts": [ ... ] } }
```
Used by Path A (extension hand-off).

### `POST /analyze-url`
Body: `{ "url": "https://x.com/handle" }` (a bare handle is also accepted).
Used by Path B. Runs the configured Collector, then the same analysis.

### `AnalysisResponse` (returned by both)
```json
{
  "username": "crypto_x9f2kz",
  "url": "https://x.com/crypto_x9f2kz",
  "verdict": "bot",                       // "bot" | "human" | "unknown"
  "fake_probability": 0.641,              // 0..1 from the model
  "confidence": 0.64,                     // |p - 0.5| * 2, how decisive
  "threshold": 0.456,                     // tuned decision threshold
  "risk_tier": "High Risk",               // Genuine | Monitor | High Risk | Confirmed Flag | Insufficient Data
  "summary": "This account shows several bot-like signals: it follows far more accounts than follow it back, most posts contain links, and it still uses the default avatar.",
  "reasons": [
    { "code": "mass_following", "title": "Mass-follow pattern",
      "detail": "Follows 4200 accounts but only 12 follow back.",
      "direction": "suspicious", "severity": 0.82, "feature": "followers_following_ratio", "value": 0.0 }
  ],
  "profile": { "username": "...", "displayName": "...", "bio": "...", "followers": 12,
               "following": 4200, "totalPosts": 50, "listedCount": 0, "verified": false,
               "accountCreatedAt": "2026-06-01T00:00:00Z", "avatarUrl": null,
               "defaultProfile": true, "defaultProfileImage": true },
  "features": { "...": 0.0 },             // full feature vector, for the detail table
  "source": "extension",                  // "extension" | "mock" | "rapidapi"
  "is_demo": false,
  "model_version": "2026-07-15T10:39:07Z",
  "analyzed_at": "2026-07-16T..."
}
```

If the profile is missing fields the model needs (completeness gate), the response has
`verdict: "unknown"`, `risk_tier: "Insufficient Data"`, and a single reason listing the
missing fields — the site never shows a fabricated verdict.

---

## 5. Explainability (the "why")

The model outputs a probability; the **Explainer** turns feature values into plain-English
reasons. It is a deterministic rule set (no extra dependency) where each rule:

1. inspects one feature (e.g. `followers_following_ratio`, `duplicate_tweet_ratio`,
   `default_profile_image`, `account_age_days`, `url_ratio`, `tweet_similarity`, …),
2. fires a **suspicious** or **genuine** reason with a base severity,
3. scales that severity by the model's **global feature importance** for that feature, so the
   reasons the UI shows up top are the ones the model actually weighs.

Reasons are sorted (suspicious first, by severity) and the top few compose the `summary`
sentence. The five **risk tiers** are derived from `fake_probability` and the completeness
gate. This keeps explanations honest — they describe the same features the model scored,
not a separate hand-wavy story.

---

## 6. Running it

**Backend** (reuses the ML venv so the pickle's exact library versions match):
```
ml/venv/Scripts/python.exe -m pip install fastapi "uvicorn[standard]" httpx pydantic-settings
cd backend
../ml/venv/Scripts/python.exe -m uvicorn main:app --reload --port 8000
```

**Frontend**:
```
cd frontend
npm install
npm run dev            # http://localhost:3000
```

**Extension**: reload it at `chrome://extensions`, open any X profile, click **Analyze**,
then **Detailed Analysis** to jump to the website.

Config: `backend/.env` (copy from `.env.example`) sets the collector provider, optional
scraper key, and allowed CORS origins. `frontend/.env.local` sets `NEXT_PUBLIC_API_BASE`
(defaults to `http://localhost:8000`).

---

## 7. Scope notes

- **Reliable path is the extension hand-off** — it uses X's own API data. Manual URL entry is
  only as good as the configured Collector; `mock` is for demos, `rapidapi` for real scrapes.
- The backend is stateless in this phase (no database). The memory's Neon Postgres + watchlist
  layer is a later phase and is intentionally out of scope here.
- When the v2 ML stack lands, swap the model path in `ml_bridge.py`; the API and frontend are
  unaffected.
