/**
 * Instagram collector — orchestrates one capture into an Instagram profile payload.
 *
 * It listens for the page-hook's forwarded GraphQL payloads (web_profile_info),
 * buffering the latest. If no API user object is available, it falls back
 * to DOM scraping so a profile is always produced.
 */
(() => {
  const VID = (window.__VERIFID__ = window.__VERIFID__ || {});

  const HOOK_SOURCE = "verifid-page-hook";
  const CONTENT_SOURCE = "verifid-content";
  const REQUEST_REPLAY = "request-replay";
  const CAPTURE_SETTLE_MS = 450;

  function sleep(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  class InstagramCollector {
    constructor() {
      this._latestUserPayload = null;
      window.addEventListener("message", (event) => this._onMessage(event));
      this._requestReplay();
    }

    _onMessage(event) {
      if (event.source !== window) return;
      const data = event.data;
      if (!data || data.source !== HOOK_SOURCE) return;
      if (data.kind === "user") {
        this._latestUserPayload = data.payload;
      }
    }

    _requestReplay() {
      window.postMessage(
        { source: CONTENT_SOURCE, type: REQUEST_REPLAY },
        window.location.origin
      );
    }

    /**
     * Capture the current profile into an Instagram profile payload object.
     * @returns {Promise<object>} the payload.
     */
    async capture() {
      const { dom, parser } = VID;
      
      const domProfile = dom.scrapeProfile();
      if (!domProfile) {
        throw new Error("Open a public Instagram profile page, then click Analyze.");
      }

      this._requestReplay();
      await sleep(CAPTURE_SETTLE_MS);

      const apiUser = this._latestUserPayload
        ? parser.parseApiUser(this._latestUserPayload)
        : null;

      const rawProfile = parser.buildRawProfile({
        apiUser,
        domProfile
      });

      rawProfile.meta = {
        source: apiUser ? "api" : "dom-fallback",
        apiUserPresent: Boolean(apiUser)
      };
      return rawProfile;
    }
  }

  VID.collector = new InstagramCollector();
})();
