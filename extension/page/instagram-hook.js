/**
 * Instagram Page hook — runs in the page's MAIN world at document_start.
 *
 * Instagram fetches profile details via its own private REST/GraphQL APIs.
 * When the user loads a profile, it makes requests to web_profile_info.
 * This hook wraps fetch/XHR, and forwards those API payloads to the
 * isolated content script.
 */
(() => {
  if (window.__VERIFID_IG_PAGE_HOOK__) return;
  window.__VERIFID_IG_PAGE_HOOK__ = true;

  const HOOK_SOURCE = "verifid-page-hook";
  const CONTENT_SOURCE = "verifid-content";
  const REQUEST_REPLAY = "request-replay";
  const MAX_BUFFER = 20;

  // Endpoint name -> record kind. Matched as a URL substring.
  const ENDPOINTS = [
    { needle: "web_profile_info", kind: "user" },
    { needle: "feed/user", kind: "posts" }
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
