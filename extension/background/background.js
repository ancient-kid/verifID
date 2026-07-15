const STORAGE_KEY_LAST = "lastCapture";
const STORAGE_KEY_HISTORY = "captureHistory";
const MAX_HISTORY = 20;
const NATIVE_HOST = "com.verifid.predictor";

chrome.runtime.onInstalled.addListener(() => {
  chrome.storage.local.set({
    [STORAGE_KEY_LAST]: null,
    [STORAGE_KEY_HISTORY]: []
  });
});

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (!message || typeof message.type !== "string") {
    return;
  }

  // Relay a captured RawProfile to the local native-messaging host, which runs
  // the Python model and returns a verdict. Kept in the background so the
  // native-host connection is centralized.
  if (message.type === "CLASSIFY") {
    chrome.runtime.sendNativeMessage(
      NATIVE_HOST,
      { type: "classify", capture: message.payload },
      (response) => {
        const error = chrome.runtime.lastError;
        if (error) {
          sendResponse({ ok: false, reason: "host", error: error.message });
          return;
        }
        sendResponse(response);
      }
    );
    return true;
  }

  if (message.type === "STORE_RESULT") {
    const payload = message.payload ?? null;

    chrome.storage.local.get(
      { [STORAGE_KEY_HISTORY]: [] },
      (data) => {
        const history = Array.isArray(data[STORAGE_KEY_HISTORY])
          ? data[STORAGE_KEY_HISTORY]
          : [];

        const nextHistory = [payload, ...history].slice(0, MAX_HISTORY);

        chrome.storage.local.set(
          {
            [STORAGE_KEY_LAST]: payload,
            [STORAGE_KEY_HISTORY]: nextHistory
          },
          () => {
            sendResponse({ ok: true });
          }
        );
      }
    );

    return true;
  }

  if (message.type === "GET_LAST_RESULT") {
    chrome.storage.local.get(
      {
        [STORAGE_KEY_LAST]: null,
        [STORAGE_KEY_HISTORY]: []
      },
      (data) => {
        sendResponse({
          ok: true,
          lastCapture: data[STORAGE_KEY_LAST],
          history: data[STORAGE_KEY_HISTORY]
        });
      }
    );

    return true;
  }

  if (message.type === "CLEAR_RESULTS") {
    chrome.storage.local.set(
      {
        [STORAGE_KEY_LAST]: null,
        [STORAGE_KEY_HISTORY]: []
      },
      () => sendResponse({ ok: true })
    );

    return true;
  }
});