(() => {
  if (window.__XEXT_PAGE_HOOK_INSTALLED__) return;
  window.__XEXT_PAGE_HOOK_INSTALLED__ = true;

  const seen = new Set();

  function safeJsonParse(text) {
    try {
      return JSON.parse(text);
    } catch {
      return null;
    }
  }

  function looksLikeJson(text) {
    if (!text) return false;
    const t = text.trim();
    return t.startsWith("{") || t.startsWith("[");
  }

  function sendRecord(record) {
    window.postMessage(
      {
        __xext: true,
        type: "XEXT_NET_JSON",
        record
      },
      "*"
    );
  }

  async function captureResponseBody(response, meta) {
    try {
      const contentType = response.headers.get("content-type") || "";
      const clone = response.clone();
      const text = await clone.text();

      if (!contentType.includes("json") && !looksLikeJson(text)) {
        return;
      }

      const payload = safeJsonParse(text);
      if (!payload) return;

      const key = `${meta.kind}|${meta.url}|${text.slice(0, 160)}`;
      if (seen.has(key)) return;
      seen.add(key);

      sendRecord({
        ...meta,
        ok: response.ok,
        status: response.status,
        contentType,
        payload,
        capturedAt: new Date().toISOString()
      });
    } catch {
      // Swallow errors; do not break the page.
    }
  }

  const nativeFetch = window.fetch;
  window.fetch = async function (...args) {
    const request = args[0];
    const init = args[1] || {};

    let url = "";
    let method = "GET";

    if (typeof request === "string") {
      url = request;
    } else if (request && typeof request === "object") {
      url = request.url || "";
      method = request.method || method;
    }

    if (init.method) method = init.method.toUpperCase();

    const response = await nativeFetch.apply(this, args);
    void captureResponseBody(response, {
      kind: "fetch",
      url,
      method
    });
    return response;
  };

  const nativeOpen = XMLHttpRequest.prototype.open;
  const nativeSend = XMLHttpRequest.prototype.send;

  XMLHttpRequest.prototype.open = function (method, url, ...rest) {
    this.__xextMeta = {
      kind: "xhr",
      method: String(method || "GET").toUpperCase(),
      url: String(url || "")
    };
    return nativeOpen.call(this, method, url, ...rest);
  };

  XMLHttpRequest.prototype.send = function (...args) {
    this.addEventListener(
      "load",
      () => {
        try {
          const meta = this.__xextMeta || {};
          const text = this.responseText || "";
          const ct = this.getResponseHeader("content-type") || "";

          if (!ct.includes("json") && !looksLikeJson(text)) return;

          const payload = safeJsonParse(text);
          if (!payload) return;

          const key = `${meta.kind}|${meta.url}|${text.slice(0, 160)}`;
          if (seen.has(key)) return;
          seen.add(key);

          sendRecord({
            ...meta,
            ok: this.status >= 200 && this.status < 300,
            status: this.status,
            contentType: ct,
            payload,
            capturedAt: new Date().toISOString()
          });
        } catch {
          // ignore
        }
      },
      { once: true }
    );

    return nativeSend.apply(this, args);
  };
})();