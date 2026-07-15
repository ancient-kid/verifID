/**
 * Page hook — runs in the page's MAIN world at document_start.
 *
 * X renders profiles by calling its own private GraphQL API. Those responses
 * carry the full user object (followers_count, friends_count, statuses_count,
 * listed_count, created_at, default_profile, default_profile_image, ...) — the
 * strong, Twibot-aligned features the rendered DOM does not reliably expose.
 * This hook wraps fetch/XHR, and for the profile and timeline endpoints it
 * forwards the raw JSON to the isolated-world content script via postMessage.
 *
 * Because these calls fire during page load — before the content script's
 * listener exists — every forwarded payload is also buffered and re-sent on
 * demand when the content script asks to "replay". Shape parsing lives in the
 * isolated-world parser, not here, so this file stays small and stable.
 */
(() => {
  if (window.__VERIFID_PAGE_HOOK__) return;
  window.__VERIFID_PAGE_HOOK__ = true;

  const HOOK_SOURCE = "verifid-page-hook";
  const CONTENT_SOURCE = "verifid-content";
  const REQUEST_REPLAY = "request-replay";
  const MAX_BUFFER = 40;

  // Endpoint name -> record kind. Matched as a URL substring.
  const ENDPOINTS = [
    { needle: "UserByScreenName", kind: "user" },
    { needle: "UserResultByScreenName", kind: "user" },
    { needle: "UserTweetsAndReplies", kind: "tweets" },
    { needle: "UserTweets", kind: "tweets" },
    { needle: "UserMedia", kind: "tweets" }
  ];

  /** @type {Array<{kind: string, url: string, payload: unknown}>} */
  const buffer = [];

  function classify(url) {
    for (const endpoint of ENDPOINTS) {
      if (url.includes(endpoint.needle)) return endpoint.kind;
    }
    return null;
  }

  function post(record) {
    window.postMessage({ source: HOOK_SOURCE, ...record }, window.location.origin);
  }

  function remember(kind, url, payload) {
    const record = { kind, url, payload };
    buffer.push(record);
    if (buffer.length > MAX_BUFFER) buffer.shift();
    post(record);
  }

  function safeParse(text) {
    try {
      return JSON.parse(text);
    } catch {
      return null;
    }
  }

  async function inspectFetchResponse(url, response) {
    const kind = classify(url);
    if (!kind) return;
    try {
      const payload = safeParse(await response.clone().text());
      if (payload) remember(kind, url, payload);
    } catch {
      /* never let capture break the page */
    }
  }

  // --- fetch ---------------------------------------------------------------
  const nativeFetch = window.fetch;
  window.fetch = async function (...args) {
    const response = await nativeFetch.apply(this, args);
    const request = args[0];
    const url =
      typeof request === "string" ? request : (request && request.url) || "";
    if (url) void inspectFetchResponse(url, response);
    return response;
  };

  // --- XMLHttpRequest ------------------------------------------------------
  const nativeOpen = XMLHttpRequest.prototype.open;
  const nativeSend = XMLHttpRequest.prototype.send;

  XMLHttpRequest.prototype.open = function (method, url, ...rest) {
    this.__verifidUrl = String(url || "");
    return nativeOpen.call(this, method, url, ...rest);
  };

  XMLHttpRequest.prototype.send = function (...args) {
    const url = this.__verifidUrl || "";
    const kind = classify(url);
    if (kind) {
      this.addEventListener(
        "load",
        () => {
          const payload = safeParse(this.responseText || "");
          if (payload) remember(kind, url, payload);
        },
        { once: true }
      );
    }
    return nativeSend.apply(this, args);
  };

  // --- replay on request ---------------------------------------------------
  window.addEventListener("message", (event) => {
    if (event.source !== window) return;
    const data = event.data;
    if (!data || data.source !== CONTENT_SOURCE || data.type !== REQUEST_REPLAY) {
      return;
    }
    for (const record of buffer) post(record);
  });
})();
