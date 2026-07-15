(() => {
  if (window.__X_PROFILE_EXTRACTOR_INSTALLED__) return;
  window.__X_PROFILE_EXTRACTOR_INSTALLED__ = true;

  const RESERVED_PATHS = new Set([
    "",
    "home",
    "explore",
    "search",
    "notifications",
    "messages",
    "i",
    "settings",
    "compose",
    "login",
    "logout",
    "signup",
    "flow",
    "intent",
    "bookmark",
    "bookmarks",
    "communities",
    "lists",
    "topics",
    "jobs",
    "live",
    "hashtag",
    "status"
  ]);

  const PROFILE_SELECTORS = {
    name: [
      'meta[property="og:title"]',
      'meta[name="twitter:title"]',
      "h1"
    ],
    bio: [
      '[data-testid="UserDescription"]',
      'meta[name="description"]'
    ],
    avatar: [
      '[data-testid="UserAvatar"] img',
      'img[alt*="profile"]',
      'meta[property="og:image"]'
    ],
    verified: [
      '[aria-label*="Verified"]',
      '[data-testid="icon-verified"]',
      'svg[aria-label*="Verified"]'
    ],
    followers: [
      'a[href$="/followers"]',
      'a[href*="/followers?"]'
    ],
    following: [
      'a[href$="/following"]',
      'a[href*="/following?"]'
    ],
    postArticles: ["article"],
    tweetText: ['[data-testid="tweetText"]'],
    tweetTime: ["time"]
  };

  function sleep(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  function normalizeText(value) {
    return String(value ?? "")
      .replace(/\s+/g, " ")
      .trim();
  }

  function textOf(node) {
    if (!node) return "";
    return normalizeText(node.textContent || "");
  }

  function attrOf(node, name) {
    if (!node) return "";
    const value = node.getAttribute?.(name);
    return normalizeText(value || "");
  }

  function safeUrl(value) {
    try {
      return new URL(value, location.href).toString();
    } catch {
      return "";
    }
  }

  function uniq(arr) {
    return [...new Set(arr.filter(Boolean))];
  }

  function parseCompactNumber(input) {
    const raw = normalizeText(input).replace(/,/g, "");
    if (!raw) return null;

    const match = raw.match(/(\d+(?:\.\d+)?)\s*([kmb])?/i);
    if (!match) return null;

    const num = Number(match[1]);
    if (!Number.isFinite(num)) return null;

    const suffix = (match[2] || "").toLowerCase();
    if (suffix === "k") return Math.round(num * 1_000);
    if (suffix === "m") return Math.round(num * 1_000_000);
    if (suffix === "b") return Math.round(num * 1_000_000_000);
    return Math.round(num);
  }

  function extractMetaContent(selector) {
    const el = document.querySelector(selector);
    if (!el) return "";
    return normalizeText(el.getAttribute("content") || "");
  }

  function firstNonEmpty(...values) {
    for (const value of values) {
      const s = normalizeText(value);
      if (s) return s;
    }
    return "";
  }

  function stripTrailingPlatformSuffix(text) {
    return normalizeText(
      text
        .replace(/\s*\/\s*X$/i, "")
        .replace(/\s*\|\s*X$/i, "")
        .replace(/\s*on\s*X$/i, "")
    );
  }

  function parseDisplayNameAndHandleFromTitle(title) {
    const cleaned = stripTrailingPlatformSuffix(title);
    const result = {
      displayName: "",
      handle: ""
    };

    if (!cleaned) return result;

    const atParen = cleaned.match(/^(.*?)\s*\(@?([A-Za-z0-9_]{1,30})\)\s*$/);
    if (atParen) {
      result.displayName = normalizeText(atParen[1]);
      result.handle = normalizeText(atParen[2]).replace(/^@/, "");
      return result;
    }

    const atPattern = cleaned.match(/^(.*?)\s*@([A-Za-z0-9_]{1,30})\s*$/);
    if (atPattern) {
      result.displayName = normalizeText(atPattern[1]);
      result.handle = normalizeText(atPattern[2]).replace(/^@/, "");
      return result;
    }

    result.displayName = cleaned;
    return result;
  }

  function getUsernameFromUrl() {
    const path = location.pathname.replace(/^\/+|\/+$/g, "");
    if (!path) return "";

    const firstSegment = path.split("/")[0];
    if (!firstSegment || RESERVED_PATHS.has(firstSegment.toLowerCase())) return "";

    return firstSegment.replace(/^@/, "");
  }

  function isLikelyProfilePage() {
    const path = location.pathname.replace(/^\/+|\/+$/g, "");
    if (!path) return false;

    const segments = path.split("/");
    if (segments.length !== 1) return false;

    const head = segments[0].toLowerCase();
    return !RESERVED_PATHS.has(head);
  }

  function getPageContext() {
    const canonical =
      document.querySelector('link[rel="canonical"]')?.href ||
      extractMetaContent('meta[property="og:url"]') ||
      location.href;

    return {
      url: canonical,
      pathname: location.pathname,
      hostname: location.hostname,
      isProfilePage: isLikelyProfilePage()
    };
  }

  function waitForPageStabilization(timeoutMs = 1800) {
    return new Promise((resolve) => {
      const started = Date.now();
      let lastArticleCount = -1;
      let stableTicks = 0;

      const tick = () => {
        const articleCount = document.querySelectorAll("article").length;
        const hasHeader = Boolean(document.querySelector("h1"));
        const enoughTime = Date.now() - started > 500;

        if (articleCount === lastArticleCount) {
          stableTicks += 1;
        } else {
          stableTicks = 0;
          lastArticleCount = articleCount;
        }

        if ((stableTicks >= 2 && hasHeader) || Date.now() - started >= timeoutMs) {
          resolve();
          return;
        }

        if (!enoughTime && articleCount === 0) {
          setTimeout(tick, 250);
          return;
        }

        setTimeout(tick, 250);
      };

      tick();
    });
  }

  function extractName() {
    const titleRaw =
      extractMetaContent('meta[property="og:title"]') ||
      extractMetaContent('meta[name="twitter:title"]') ||
      textOf(document.querySelector("h1"));

    const parsed = parseDisplayNameAndHandleFromTitle(titleRaw);

    const headerName =
      textOf(document.querySelector("h1")) ||
      textOf(document.querySelector('div[data-testid="UserName"] span span')) ||
      textOf(document.querySelector('div[data-testid="UserName"]'));

    return {
      displayName: firstNonEmpty(parsed.displayName, headerName),
      handleFromTitle: parsed.handle,
      rawTitle: titleRaw
    };
  }

  function extractBio() {
    const direct = firstNonEmpty(
      textOf(document.querySelector('[data-testid="UserDescription"]')),
      textOf(document.querySelector('div[data-testid="UserDescription"]'))
    );

    if (direct) return direct;

    const metaDescription = extractMetaContent('meta[name="description"]');
    if (metaDescription) {
      const joinedSplit = metaDescription.split(/\s+Joined\s+/i)[0];
      return normalizeText(joinedSplit);
    }

    return "";
  }

  function extractAvatarUrl() {
    const avatarEl = document.querySelector('[data-testid="UserAvatar"] img')
      || document.querySelector('img[alt*="profile"]')
      || document.querySelector('img[src*="profile_images"]');

    if (avatarEl) {
      const src = avatarEl.getAttribute("src") || avatarEl.getAttribute("data-src");
      if (src) return safeUrl(src);
    }

    const metaImage = extractMetaContent('meta[property="og:image"]');
    return metaImage ? safeUrl(metaImage) : "";
  }

  function extractVerified() {
    const selectors = PROFILE_SELECTORS.verified;
    return selectors.some((selector) => document.querySelector(selector));
  }

  function extractCountFromLink(hrefKeyword) {
    const anchors = [...document.querySelectorAll("a")];
    for (const anchor of anchors) {
      const href = anchor.getAttribute("href") || "";
      const text = textOf(anchor);
      const lower = `${href} ${text}`.toLowerCase();
      if (!lower.includes(hrefKeyword)) continue;

      const value =
        parseCompactNumber(text) ??
        parseCompactNumber(href) ??
        parseCompactNumber(anchor.textContent || "");

      if (Number.isFinite(value)) return value;
    }
    return null;
  }

  function extractFollowers() {
    return extractCountFromLink("/followers");
  }

  function extractFollowing() {
    return extractCountFromLink("/following");
  }

  function extractJoinedHint() {
    const metaDescription = extractMetaContent('meta[name="description"]');
    const match = metaDescription.match(/Joined\s+([^.]+)(?:\.|$)/i);
    return match ? normalizeText(match[1]) : "";
  }

  function extractProfileLinks() {
    const links = [...document.querySelectorAll('a[href^="http"], a[href^="/"]')]
      .map((a) => safeUrl(a.getAttribute("href") || ""))
      .filter(Boolean)
      .filter((url) => !url.includes("/followers") && !url.includes("/following"));

    return uniq(links);
  }

  function normalizePostText(text) {
    return normalizeText(text)
      .replace(/\s+https?:\/\/\S+/gi, " ")
      .replace(/\s+#/g, " #")
      .replace(/\s+@/g, " @")
      .replace(/\s+/g, " ")
      .trim()
      .toLowerCase();
  }

  function extractPosts() {
    const articles = [...document.querySelectorAll("article")];
    const posts = [];

    for (const article of articles) {
      const tweetTextNode =
        article.querySelector('[data-testid="tweetText"]') ||
        article.querySelector("div[lang]") ||
        article;

      const text = textOf(tweetTextNode);
      const timeEl = article.querySelector("time");
      const timestamp = timeEl?.getAttribute("datetime") || "";

      const links = [...article.querySelectorAll('a[href^="http"]')]
        .map((a) => safeUrl(a.getAttribute("href") || ""))
        .filter(Boolean);

      const hashtags = [...text.matchAll(/#([A-Za-z0-9_]+)/g)].map((m) => m[1]);
      const mentions = [...text.matchAll(/@([A-Za-z0-9_]+)/g)].map((m) => m[1]);

      const mediaCount = article.querySelectorAll('img, video, [data-testid="card.wrapper"]').length;

      const item = {
        text,
        normalizedText: normalizePostText(text),
        timestamp,
        links: uniq(links),
        hashtags: uniq(hashtags),
        mentions: uniq(mentions),
        hasMedia: mediaCount > 0
      };

      if (item.text || item.timestamp || item.links.length || item.hashtags.length || item.mentions.length) {
        posts.push(item);
      }
    }

    return posts.slice(0, 30);
  }

  function countDuplicates(posts) {
    const seen = new Map();
    for (const post of posts) {
      const key = post.normalizedText;
      if (!key) continue;
      seen.set(key, (seen.get(key) || 0) + 1);
    }

    let duplicates = 0;
    for (const value of seen.values()) {
      if (value > 1) duplicates += value - 1;
    }

    return {
      duplicateCount: duplicates,
      duplicateRatio: posts.length ? duplicates / posts.length : 0
    };
  }

  function computeTimelineFeatures(posts) {
    const total = posts.length;
    const texts = posts.map((p) => p.text).filter(Boolean);

    const linkPosts = posts.filter((p) => p.links.length > 0).length;
    const hashtagPosts = posts.filter((p) => p.hashtags.length > 0).length;
    const mentionPosts = posts.filter((p) => p.mentions.length > 0).length;

    const totalLength = texts.reduce((sum, t) => sum + t.length, 0);
    const avgLength = total ? totalLength / total : 0;

    const timestamps = posts
      .map((p) => p.timestamp)
      .filter(Boolean)
      .map((ts) => new Date(ts).getTime())
      .filter((n) => Number.isFinite(n))
      .sort((a, b) => a - b);

    let timeSpanHours = null;
    if (timestamps.length >= 2) {
      timeSpanHours = (timestamps[timestamps.length - 1] - timestamps[0]) / 3_600_000;
    }

    const { duplicateCount, duplicateRatio } = countDuplicates(posts);

    return {
      postsCaptured: total,
      avgPostLength: Number(avgLength.toFixed(2)),
      linkPostRatio: total ? Number((linkPosts / total).toFixed(3)) : 0,
      hashtagPostRatio: total ? Number((hashtagPosts / total).toFixed(3)) : 0,
      mentionPostRatio: total ? Number((mentionPosts / total).toFixed(3)) : 0,
      duplicatePostCount: duplicateCount,
      duplicatePostRatio: Number(duplicateRatio.toFixed(3)),
      timeSpanHours: timeSpanHours === null ? null : Number(timeSpanHours.toFixed(2))
    };
  }

  function buildRawSnapshot() {
    const name = extractName();
    const bio = extractBio();
    const followers = extractFollowers();
    const following = extractFollowing();
    const avatarUrl = extractAvatarUrl();
    const verified = extractVerified();
    const posts = extractPosts();
    const profileLinks = extractProfileLinks();

    const usernameFromUrl = getUsernameFromUrl();
    const handleFromTitle = name.handleFromTitle || "";

    return {
      platform: "x",
      extractedAt: new Date().toISOString(),
      pageContext: getPageContext(),
      profile: {
        username: firstNonEmpty(usernameFromUrl, handleFromTitle),
        displayName: name.displayName,
        bio,
        avatarUrl,
        verified,
        followers,
        following,
        joinedHint: extractJoinedHint(),
        profileLinks
      },
      posts,
      signals: computeTimelineFeatures(posts),
      debug: {
        title: document.title,
        bodyTextSample: normalizeText(document.body?.innerText || "").slice(0, 500)
      }
    };
  }

  async function captureXProfile() {
    await waitForPageStabilization();

    const result = buildRawSnapshot();

    if (!result.profile.username) {
      const fallbackHandle =
        extractMetaContent('meta[property="og:url"]')
          .split("/")
          .filter(Boolean)
          .pop() || "";

      result.profile.username = fallbackHandle.replace(/^@/, "");
    }

    return result;
  }

  function respondAsync(fn, sendResponse) {
    fn()
      .then((data) => sendResponse({ ok: true, data }))
      .catch((error) =>
        sendResponse({
          ok: false,
          error: error?.message || String(error)
        })
      );
  }

  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (!message || typeof message.type !== "string") return;

    if (message.type === "PING") {
      sendResponse({
        ok: true,
        ready: true,
        hostname: location.hostname,
        isProfilePage: isLikelyProfilePage()
      });
      return true;
    }

    if (message.type === "CAPTURE_X_PROFILE") {
      respondAsync(async () => {
        const data = await captureXProfile();
        chrome.runtime.sendMessage({
          type: "STORE_RESULT",
          payload: data
        });
        return data;
      }, sendResponse);

      return true;
    }
  });
})();