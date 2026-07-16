/**
 * Instagram DOM Scraper Fallback
 *
 * Scrapes profile fields from the rendered HTML DOM.
 */
(() => {
  const VID = (window.__VERIFID__ = window.__VERIFID__ || {});

  function parseAbbreviatedCount(text) {
    if (!text) return null;
    const cleaned = text.trim().replace(/,/g, "").toUpperCase();
    const num = parseFloat(cleaned);
    if (isNaN(num)) return null;

    if (cleaned.includes("K")) return Math.round(num * 1000);
    if (cleaned.includes("M")) return Math.round(num * 1000000);
    return Math.round(num);
  }

  function scrapeProfile() {
    const pathname = window.location.pathname;
    const pathParts = pathname.split("/").filter(Boolean);
    
    // We expect the handle to be the first segment of the path, e.g. /jack/ -> jack
    if (pathParts.length === 0 || pathParts[0] === "explore" || pathParts[0] === "developer") {
      return null;
    }
    const username = pathParts[0];

    // Scrape stats (posts, followers, following)
    let posts = null;
    let followers = null;
    let following = null;

    // Scan all text nodes / headers for stats patterns: e.g. "123 posts", "45K followers"
    const elements = document.querySelectorAll("header span, header a, header li, span, a");
    for (const el of elements) {
      const text = el.textContent || "";
      
      const postsMatch = text.match(/^([0-9.,KkMm]+)\s+posts?$/i);
      if (postsMatch) {
        posts = parseAbbreviatedCount(postsMatch[1]);
        continue;
      }
      
      const followersMatch = text.match(/^([0-9.,KkMm]+)\s+followers?$/i);
      if (followersMatch) {
        followers = parseAbbreviatedCount(followersMatch[1]);
        continue;
      }
      
      const followingMatch = text.match(/^([0-9.,KkMm]+)\s+following$/i);
      if (followingMatch) {
        following = parseAbbreviatedCount(followingMatch[1]);
        continue;
      }
    }

    // Full name and biography
    // Usually full name is inside a header section or bold text
    let fullName = "";
    let biography = "";
    
    // Simple heuristic: find elements in header with structure
    const boldSpans = document.querySelectorAll("header h1, header h2, header span");
    for (const span of boldSpans) {
      // Full name is often in a specific span or h1 next to avatar
      const text = span.textContent || "";
      if (text && text !== username && !fullName && text.length < 50 && !text.includes("posts") && !text.includes("followers")) {
        fullName = text;
        break;
      }
    }

    // Bio text
    const bioElement = document.querySelector("header h1 ~ span, header h2 ~ span, header ~ div span");
    if (bioElement) {
      biography = bioElement.textContent || "";
    }

    // External URL
    let externalUrl = null;
    const externalLink = document.querySelector("header a[target='_blank']");
    if (externalLink) {
      externalUrl = externalLink.getAttribute("href") || externalLink.textContent || null;
    }

    // Verified badge
    // Checks for verified badge SVG or element with title
    const verifiedBadge = document.querySelector("header svg[title='Verified'], svg[aria-label='Verified']");
    const isVerified = !!verifiedBadge;

    // Private account status
    const privateTextElement = document.querySelector("h2");
    let isPrivate = false;
    if (privateTextElement) {
      const h2Text = privateTextElement.textContent || "";
      if (h2Text.toLowerCase().includes("this account is private")) {
        isPrivate = true;
      }
    }

    // Profile Pic
    const profilePicImg = document.querySelector("header img, img[alt*='profile picture']");
    const hasProfilePic = !!(profilePicImg && profilePicImg.getAttribute("src"));

    return {
      username,
      fullName: fullName || username,
      biography,
      followers,
      following,
      posts: posts ?? 0,
      isPrivate,
      isVerified,
      hasProfilePic,
      externalUrl
    };
  }

  function isProfilePage() {
    return scrapeProfile() !== null;
  }

  VID.dom = { scrapeProfile, isProfilePage };
})();
