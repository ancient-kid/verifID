/**
 * Content coordinator — the isolated-world entry point.
 *
 * Thin by design: the DOM helpers, parser, and collector are loaded before this
 * script and attached to the shared `window.__VERIFID__` namespace. This file
 * only bridges the popup/background message channel to the collector, returning
 * a RawProfile for a capture request.
 */
(() => {
  if (window.__VERIFID_CONTENT__) return;
  window.__VERIFID_CONTENT__ = true;

  const VID = (window.__VERIFID__ = window.__VERIFID__ || {});

  function respondAsync(promise, sendResponse) {
    promise
      .then((data) => sendResponse({ ok: true, data }))
      .catch((error) =>
        sendResponse({ ok: false, error: error?.message || String(error) })
      );
  }

  chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
    if (!message || typeof message.type !== "string") return;

    if (message.type === "PING") {
      sendResponse({
        ok: true,
        ready: Boolean(VID.collector),
        isProfilePage: Boolean(VID.dom && VID.dom.isProfilePage())
      });
      return true;
    }

    if (message.type === "CAPTURE_X_PROFILE" || message.type === "CAPTURE_PROFILE") {
      if (!VID.collector) {
        sendResponse({ ok: false, error: "Collector not initialized yet." });
        return true;
      }
      respondAsync(VID.collector.capture(), sendResponse);
      return true;
    }

    return undefined;
  });
})();
