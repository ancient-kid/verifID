/**
 * Instagram Parser — parses captured API payloads and DOM scraper values
 * into the Instagram Profile schema format.
 */
(() => {
  const VID = (window.__VERIFID__ = window.__VERIFID__ || {});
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

  function isUserResult(node) {
    return Boolean(
      node.username !== undefined &&
      node.edge_followed_by !== undefined &&
      node.edge_follow !== undefined
    );
  }

  function parseApiUser(payload) {
    const user = deepFind(payload, isUserResult)[0];
    if (!user) return null;

    const hasPic = Boolean(
      user.profile_pic_url && 
      !user.profile_pic_url.includes("default_profile_pic") && 
      user.profile_pic_url.length > 0
    );

    return {
      username: user.username || "",
      fullName: user.full_name || "",
      biography: user.biography || "",
      followers: user.edge_followed_by?.count ?? null,
      following: user.edge_follow?.count ?? null,
      posts: user.edge_owner_to_timeline_media?.count ?? null,
      isPrivate: Boolean(user.is_private),
      isVerified: Boolean(user.is_verified),
      hasProfilePic: hasPic,
      externalUrl: user.external_url || null
    };
  }

  function buildRawProfile({ apiUser, domProfile }) {
    const dom = domProfile || {};
    const user = apiUser || {};

    const pick = (primary, fallback) =>
      primary !== null && primary !== undefined && primary !== "" ? primary : fallback;

    const profile = {
      username: pick(user.username, dom.username || ""),
      fullName: pick(user.fullName, dom.fullName || ""),
      biography: pick(user.biography, dom.biography || ""),
      followers: pick(user.followers, dom.followers ?? null),
      following: pick(user.following, dom.following ?? null),
      posts: pick(user.posts, dom.posts ?? null),
      isPrivate: user.isPrivate ?? dom.isPrivate ?? false,
      isVerified: user.isVerified ?? dom.isVerified ?? false,
      hasProfilePic: user.hasProfilePic ?? dom.hasProfilePic ?? false,
      externalUrl: pick(user.externalUrl, dom.externalUrl || null)
    };

    return {
      platform: "instagram",
      extractedAt: new Date().toISOString(),
      profile
    };
  }

  VID.parser = { parseApiUser, buildRawProfile };
})();
