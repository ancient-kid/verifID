/**
 * DOM scraping utilities — the fallback source when the API hook misses.
 *
 * The GraphQL user object (via page-hook) is the primary, reliable source of
 * account statistics. These helpers only fill gaps: they read what the rendered
 * profile header exposes (followers, following, joined date, post count) and
 * scrape visible tweets. Attached to the shared isolated-world namespace so the
 * collector can call them without imports.
 */
(() => {
  const VID = (window.__VERIFID__ = window.__VERIFID__ || {});

  const RESERVED_PATHS = new Set([
    "", "home", "explore", "search", "notifications", "messages", "i",
    "settings", "compose", "login", "logout", "signup", "flow", "intent",
    "bookmarks", "communities", "lists", "topics", "hashtag", "status"
  ]);

  const COMPACT_MULTIPLIER = { k: 1e3, m: 1e6, b: 1e9 };

  function normalize(value) {
    return String(value ?? "").replace(/\s+/g, " ").trim();
  }

  function textOf(node) {
    return node ? normalize(node.textContent || "") : "";
  }

  function metaContent(selector) {
    const el = document.querySelector(selector);
    return el ? normalize(el.getAttribute("content") || "") : "";
  }

  function parseCompactNumber(input) {
    const raw = normalize(input).replace(/,/g, "");
    const match = raw.match(/(\d+(?:\.\d+)?)\s*([kmb])?/i);
    if (!match) return null;
    const value = Number(match[1]);
    if (!Number.isFinite(value)) return null;
    const suffix = (match[2] || "").toLowerCase();
    return Math.round(value * (COMPACT_MULTIPLIER[suffix] || 1));
  }

  function usernameFromUrl() {
    const first = location.pathname.replace(/^\/+|\/+$/g, "").split("/")[0] || "";
    if (!first || RESERVED_PATHS.has(first.toLowerCase())) return "";
    return first.replace(/^@/, "");
  }

  /**
   * Extract a follower/following count from its profile-header link.
   *
   * Reads both the visible compact text and the anchor's `title` attribute
   * (which often holds the exact number), checking the /followers,
   * /verified_followers, and /following hrefs. This is the fix for the earlier
   * scraper returning null for counts that were plainly on the page.
   */
  function countFromLinks(hrefNeedles) {
    for (const anchor of document.querySelectorAll("a[href]")) {
      const href = (anchor.getAttribute("href") || "").toLowerCase();
      if (!hrefNeedles.some((needle) => href.endsWith(needle))) continue;
      const title = anchor.getAttribute("title");
      const fromTitle = title ? parseCompactNumber(title) : null;
      if (Number.isFinite(fromTitle)) return fromTitle;
      const fromText = parseCompactNumber(textOf(anchor));
      if (Number.isFinite(fromText)) return fromText;
    }
    return null;
  }

  function scrapeFollowers() {
    return countFromLinks(["/followers", "/verified_followers"]);
  }

  function scrapeFollowing() {
    return countFromLinks(["/following"]);
  }

  function scrapeJoinedHint() {
    const node = document.querySelector('[data-testid="UserJoinDate"]');
    const fromNode = node ? textOf(node) : "";
    if (fromNode) return fromNode.replace(/^.*?joined/i, "Joined").trim();
    const description = metaContent('meta[name="description"]');
    const match = description.match(/Joined\s+([A-Za-z]+\s+\d{4})/i);
    return match ? `Joined ${match[1]}` : "";
  }

  function scrapeTotalPostsHint() {
    // The header shows "N posts" near the display name in the sticky bar.
    const match = normalize(document.body?.innerText || "").match(
      /([\d.,]+[kmb]?)\s+posts/i
    );
    return match ? parseCompactNumber(match[1]) : null;
  }

  function scrapeProfile() {
    const title =
      metaContent('meta[property="og:title"]') || document.title || "";
    const displayName = normalize(title.replace(/\s*\(@[^)]*\).*$/, ""));
    const bioNode = document.querySelector('[data-testid="UserDescription"]');
    const avatar =
      document.querySelector('[data-testid="UserAvatar"] img') ||
      document.querySelector('img[src*="profile_images"]');

    return {
      username: usernameFromUrl(),
      displayName,
      bio: bioNode ? textOf(bioNode) : "",
      verified: Boolean(
        document.querySelector('svg[aria-label*="Verified" i]')
      ),
      followers: scrapeFollowers(),
      following: scrapeFollowing(),
      totalPosts: scrapeTotalPostsHint(),
      joinedHint: scrapeJoinedHint(),
      avatarUrl: avatar ? avatar.getAttribute("src") || "" : ""
    };
  }

  function scrapePosts(limit = 30) {
    const posts = [];
    for (const article of document.querySelectorAll("article")) {
      const textNode =
        article.querySelector('[data-testid="tweetText"]') ||
        article.querySelector("div[lang]");
      const text = textOf(textNode);
      const time = article.querySelector("time");
      if (!text && !time) continue;
      posts.push({
        text,
        timestamp: time ? time.getAttribute("datetime") || null : null,
        hashtags: [...text.matchAll(/#(\w+)/g)].map((m) => m[1]),
        mentions: [...text.matchAll(/@(\w+)/g)].map((m) => m[1]),
        urls: [...article.querySelectorAll('a[href^="http"]')]
          .map((a) => a.getAttribute("href") || "")
          .filter(Boolean),
        hasMedia:
          article.querySelectorAll('img[src*="media"], video').length > 0
      });
      if (posts.length >= limit) break;
    }
    return posts;
  }

  function isProfilePage() {
    const segments = location.pathname.replace(/^\/+|\/+$/g, "").split("/");
    return segments.length === 1 && !RESERVED_PATHS.has(segments[0].toLowerCase());
  }

  VID.dom = {
    scrapeProfile,
    scrapePosts,
    isProfilePage,
    usernameFromUrl,
    parseCompactNumber
  };
})();
