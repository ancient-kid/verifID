const STORAGE_KEY_LAST = "lastCapture";
const STORAGE_KEY_HISTORY = "captureHistory";
const MAX_HISTORY = 20;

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