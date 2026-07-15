/**
 * Twitter/X collector — orchestrates one capture into a RawProfile.
 *
 * It listens for the page-hook's forwarded GraphQL payloads (user + tweets),
 * buffering the latest of each. Because those calls fire during page load,
 * before this listener exists, it asks the hook to "replay" its buffer on
 * construction and again at capture time. If no API user object is available,
 * it falls back to DOM scraping so a RawProfile is always produced.
 *
 * Phase 2 (Reddit) adds a sibling collector; the ML pipeline is untouched.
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

  class TwitterCollector {
    constructor() {
      this._latestUserPayload = null;
      this._tweetPayloads = [];
      window.addEventListener("message", (event) => this._onMessage(event));
      this._requestReplay();
    }

    _onMessage(event) {
      if (event.source !== window) return;
      const data = event.data;
      if (!data || data.source !== HOOK_SOURCE) return;
      if (data.kind === "user") {
        this._latestUserPayload = data.payload;
      } else if (data.kind === "tweets") {
        this._tweetPayloads.push(data.payload);
        if (this._tweetPayloads.length > 4) this._tweetPayloads.shift();
      }
    }

    _requestReplay() {
      window.postMessage(
        { source: CONTENT_SOURCE, type: REQUEST_REPLAY },
        window.location.origin
      );
    }

    /**
     * Capture the current profile into a RawProfile object.
     * @returns {Promise<object>} the RawProfile.
     */
    async capture() {
      const { dom, parser } = VID;
      if (!dom.isProfilePage()) {
        throw new Error("Open a public X profile page, then click Analyze.");
      }

      this._requestReplay();
      await sleep(CAPTURE_SETTLE_MS);

      const apiUser = this._latestUserPayload
        ? parser.parseApiUser(this._latestUserPayload)
        : null;
      const apiTweets = this._collectApiTweets(parser);

      const rawProfile = parser.buildRawProfile({
        apiUser,
        apiTweets,
        domProfile: dom.scrapeProfile(),
        domPosts: dom.scrapePosts()
      });

      rawProfile.meta = {
        source: apiUser ? "api" : "dom-fallback",
        apiUserPresent: Boolean(apiUser),
        apiTweetCount: apiTweets.length
      };
      return rawProfile;
    }

    _collectApiTweets(parser) {
      const merged = [];
      const seen = new Set();
      for (const payload of this._tweetPayloads) {
        for (const post of parser.parseApiTweets(payload)) {
          const key = `${post.text}|${post.timestamp}`;
          if (seen.has(key)) continue;
          seen.add(key);
          merged.push(post);
        }
      }
      return merged;
    }
  }

  VID.collector = new TwitterCollector();
})();
