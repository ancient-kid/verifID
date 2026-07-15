# Native Host Setup (Windows)

The Chrome extension gets its verdict from a local Python process — the
**native-messaging host** — which loads the trained model and runs the feature
pipeline. No server, no network. This is a one-time setup.

## Prerequisites

- The project venv exists at `ml/venv` with dependencies installed
  (`ml/venv/Scripts/python.exe -m pip install -r ml/requirements.txt`).
- A trained model exists at `ml/models/random_forest.pkl` (produced by
  `ml/training/train_and_evaluate.ipynb`).

## 1. Load the extension

1. Open `chrome://extensions`.
2. Enable **Developer mode** (top-right).
3. Click **Load unpacked** and select the `extension/` folder.
4. Copy the extension's **ID** (a long lowercase string under its name).

## 2. Register the native host

From the `ml/` directory, using the **project venv** python:

```bat
ml\venv\Scripts\python.exe -m inference.register_host --extension-id <YOUR_EXTENSION_ID>
```

This writes three things:

- `ml/inference/verifid_host.bat` — launcher that runs the host with the venv python.
- `ml/inference/com.verifid.predictor.json` — the host manifest (allows your extension id).
- Registry value `HKCU\Software\Google\Chrome\NativeMessagingHosts\com.verifid.predictor`
  pointing at that manifest.

## 3. Verify the host works (without Chrome)

```bat
ml\venv\Scripts\python.exe -m inference.native_host --selftest
```

Expected: a line like `{'ok': True, 'label': 'human', 'fake_probability': 0.04, ...}`.

## 4. Use it

Open a public X profile, click the extension, then **Analyze profile**. The
popup captures the profile, sends it to the host, and shows the verdict
(**Likely HUMAN** / **Likely FAKE / BOT**) with the fake probability.

## Troubleshooting

- **"Model host not found"** in the popup → the registry entry is missing or the
  extension id in the manifest doesn't match. Re-run step 2 with the correct id.
- **"Can't classify — incomplete capture"** → the API capture missed required
  account fields (followers, following, total_posts, listed_count, created date).
  Reload the profile fully and retry; the page-hook needs X's API call to fire.
- Editing the extension changes nothing about the host, but **reloading the
  extension can change its id** if you loaded it from a different path — re-run
  step 2 if so.

## Uninstall

```bat
ml\venv\Scripts\python.exe -m inference.register_host --unregister
```
