/**
 * Twitter/X parser — turns captured API payloads (and DOM fallbacks) into the
 * canonical RawProfile schema the ML pipeline expects.
 *
 * The schema is the shared contract with the Python side: the extension and the
 * Twibot-20 dataset must produce structurally identical RawProfile objects. The
 * profile fields are sourced from X's GraphQL user object when available (strong
 * features), falling back to scraped DOM values field by field.
 *
 * X periodically reshapes its GraphQL responses (fields migrate between the
 * `legacy` and `core` sub-objects), so parsing uses tolerant deep-search rather
 * than fixed paths: find the object that carries `followers_count` for the user,
 * and objects carrying `full_text` for tweets.
 */
(() => {
  const VID = (window.__VERIFID__ = window.__VERIFID__ || {});

  const MAX_TWEETS = 40;
  const MAX_WALK_NODES = 20000;

  function deepFind(root, predicate) {
    const found = [];
    const stack = [root];
    let visited = 0;
    while (stack.length && visited < MAX_WALK_NODES) {
      const node = stack.pop();
      visited += 1;
      if (!node || typeof node !== "object") continue;
      if (predicate(node)) found.push(node);
      for (const key in node) {
        const value = node[key];
        if (value && typeof value === "object") stack.push(value);
      }
    }
    return found;
  }

  function toIso(twitterDate) {
    if (!twitterDate) return null;
    const parsed = new Date(twitterDate);
    return Number.isNaN(parsed.getTime()) ? null : parsed.toISOString();
  }

  function upscaleAvatar(url) {
    return url ? url.replace("_normal.", "_400x400.") : "";
  }

  function isUserResult(node) {
    return Boolean(node.legacy && node.legacy.followers_count !== undefined);
  }

  function isBareUserLegacy(node) {
    return (
      node.followers_count !== undefined && node.friends_count !== undefined
    );
  }

  function isTweetLegacy(node) {
    return typeof node.full_text === "string" && node.entities !== undefined;
  }

  /**
   * Parse the user object from a captured "user" payload into RawProfile.profile.
   * Returns null if no user object is found.
   */
  function parseApiUser(payload) {
    let result = deepFind(payload, isUserResult)[0];
    let legacy;
    let core = {};
    let blueVerified = false;
    let verification;

    if (result) {
      legacy = result.legacy;
      core = result.core || {};
      blueVerified = Boolean(result.is_blue_verified);
      verification = result.verification;
    } else {
      legacy = deepFind(payload, isBareUserLegacy)[0];
      if (!legacy) return null;
    }

    const verified = Boolean(
      legacy.verified || blueVerified || (verification && verification.verified)
    );

    // X periodically migrates fields out of `legacy`; if listed_count is not
    // where we expect it, deep-search the whole payload for it.
    let listedCount = legacy.listed_count;
    if (listedCount === undefined || listedCount === null) {
      const listedNode = deepFind(
        payload,
        (node) => node.listed_count !== undefined && node.listed_count !== null
      )[0];
      listedCount = listedNode ? listedNode.listed_count : null;
    }
    const avatar =
      legacy.profile_image_url_https ||
      (result && result.avatar && result.avatar.image_url) ||
      "";

    return {
      username: legacy.screen_name || core.screen_name || "",
      displayName: legacy.name || core.name || "",
      bio: legacy.description || "",
      verified,
      followers: legacy.followers_count ?? null,
      following: legacy.friends_count ?? null,
      totalPosts: legacy.statuses_count ?? null,
      listedCount: listedCount ?? null,
      defaultProfile: Boolean(legacy.default_profile),
      defaultProfileImage: Boolean(legacy.default_profile_image),
      accountCreatedAt: toIso(legacy.created_at || core.created_at),
      avatarUrl: upscaleAvatar(avatar)
    };
  }

  /**
   * Parse tweets from a captured "tweets" payload into RawProfile.posts.
   * Deduplicates and caps to the most-recent MAX_TWEETS.
   */
  function parseApiTweets(payload) {
    const seen = new Set();
    const posts = [];
    for (const tweet of deepFind(payload, isTweetLegacy)) {
      const key = tweet.id_str || `${tweet.full_text}|${tweet.created_at}`;
      if (seen.has(key)) continue;
      seen.add(key);
      const entities = tweet.entities || {};
      const media = (tweet.extended_entities && tweet.extended_entities.media) || [];
      posts.push({
        text: tweet.full_text || "",
        timestamp: toIso(tweet.created_at),
        hashtags: (entities.hashtags || []).map((h) => h.text),
        mentions: (entities.user_mentions || []).map((m) => m.screen_name),
        urls: (entities.urls || []).map((u) => u.expanded_url || u.url),
        hasMedia: media.length > 0
      });
      if (posts.length >= MAX_TWEETS) break;
    }
    return posts;
  }

  /**
   * Merge API and DOM sources into a single RawProfile, preferring API values
   * and falling back to DOM field by field. This is the object handed to the
   * ML pipeline; its shape must match the Python extension adapter exactly.
   */
  function buildRawProfile({ apiUser, apiTweets, domProfile, domPosts }) {
    const dom = domProfile || {};
    const user = apiUser || {};

    const pick = (primary, fallback) =>
      primary !== null && primary !== undefined && primary !== "" ? primary : fallback;

    const profile = {
      username: pick(user.username, dom.username || ""),
      displayName: pick(user.displayName, dom.displayName || ""),
      bio: pick(user.bio, dom.bio || ""),
      verified: user.verified ?? dom.verified ?? false,
      followers: pick(user.followers, dom.followers ?? null),
      following: pick(user.following, dom.following ?? null),
      totalPosts: pick(user.totalPosts, dom.totalPosts ?? null),
      listedCount: user.listedCount ?? null,
      defaultProfile: user.defaultProfile ?? false,
      defaultProfileImage: user.defaultProfileImage ?? false,
      accountCreatedAt: user.accountCreatedAt ?? null,
      joinedHint: dom.joinedHint || "",
      avatarUrl: pick(user.avatarUrl, dom.avatarUrl || "")
    };

    const posts =
      apiTweets && apiTweets.length ? apiTweets : domPosts || [];

    return {
      platform: "x",
      extractedAt: new Date().toISOString(),
      profile,
      posts
    };
  }

  VID.parser = { parseApiUser, parseApiTweets, buildRawProfile };
})();
