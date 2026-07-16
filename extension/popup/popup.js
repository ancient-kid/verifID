/**
 * Popup controller.
 *
 * Drives one analysis: ensure the content scripts are present, ask the content
 * collector to capture a RawProfile, render a short summary plus the raw JSON,
 * and persist the result. The model verdict is filled by the native-messaging
 * host in the next phase; until then the verdict panel reports capture quality.
 */

const analyzeBtn = document.getElementById("analyzeBtn");
const detailedAnalysisBtn = document.getElementById("detailedAnalysisBtn");
const loadLastBtn = document.getElementById("loadLastBtn");
const clearBtn = document.getElementById("clearBtn");
const outputEl = document.getElementById("output");
const statusText = document.getElementById("statusText");
const verdictText = document.getElementById("verdictText");
const verdictDetail = document.getElementById("verdictDetail");

let currentCapture = null;

function base64urlEncode(jsonObj) {
  const jsonString = JSON.stringify(jsonObj);
  const binaryString = unescape(encodeURIComponent(jsonString));
  const base64 = btoa(binaryString);
  return base64.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

// Files that make up the isolated-world content bundle, in load order.
const CONTENT_SCRIPTS = [
  "utils/dom.js",
  "parsers/twitterParser.js",
  "collectors/twitterCollector.js",
  "content/content.js"
];
const PAGE_HOOK = "page/page-hook.js";
const X_URL_PATTERN = /^https:\/\/(x\.com|twitter\.com)\//i;

function setStatus(text, tone = "neutral") {
  statusText.textContent = text;
  statusText.style.color =
    tone === "error" ? "#f87171" : tone === "ok" ? "#34d399" : "#9aa4af";
}

function setVerdict(text, detail = "", tone = "neutral") {
  verdictText.textContent = text;
  verdictText.style.color =
    tone === "bot" ? "#f87171" : tone === "human" ? "#34d399" : "#e6edf3";
  verdictDetail.textContent = detail;
}

function setOutput(value) {
  outputEl.textContent =
    typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function getActiveTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  return tab || null;
}

function sendToTab(tabId, message) {
  return new Promise((resolve, reject) => {
    chrome.tabs.sendMessage(tabId, message, (response) => {
      const error = chrome.runtime.lastError;
      if (error) reject(new Error(error.message));
      else resolve(response);
    });
  });
}

async function ensureInjected(tabId) {
  try {
    const pong = await sendToTab(tabId, { type: "PING" });
    if (pong && pong.ok) return;
  } catch {
    /* not injected yet — inject below */
  }
  await chrome.scripting.executeScript({
    target: { tabId },
    world: "MAIN",
    files: [PAGE_HOOK]
  });
  await chrome.scripting.executeScript({
    target: { tabId },
    world: "ISOLATED",
    files: CONTENT_SCRIPTS
  });
  await sleep(400);
}

function captureDetail(raw) {
  const p = raw.profile || {};
  const source = raw.meta && raw.meta.source === "api" ? "API" : "DOM fallback";
  return (
    `Source: ${source} · followers: ${p.followers ?? "?"} · ` +
    `posts: ${(raw.posts || []).length} · verified: ${p.verified}`
  );
}

function renderVerdict(result, raw) {
  if (result.ok) {
    const pct = Math.round(result.fake_probability * 100);
    if (result.label === "bot") {
      setVerdict(`⚠ Likely FAKE / BOT`, `${pct}% fake · ${captureDetail(raw)}`, "bot");
    } else {
      setVerdict(`✓ Likely HUMAN`, `${pct}% fake · ${captureDetail(raw)}`, "human");
    }
    return;
  }
  if (result.reason === "incomplete") {
    setVerdict(
      "Can't classify — incomplete capture",
      `Missing: ${(result.missing || []).join(", ")}. Reload the profile and retry.`,
      "neutral"
    );
    return;
  }
  if (result.reason === "host") {
    setVerdict(
      "Model host not found",
      "Run the native-host setup (docs/NATIVE_HOST_SETUP.md), then retry.",
      "neutral"
    );
    return;
  }
  setVerdict("Classification error", result.error || "Unknown error", "neutral");
}

async function classify(raw) {
  const result = await chrome.runtime.sendMessage({ type: "CLASSIFY", payload: raw });
  renderVerdict(result || { ok: false, error: "No response" }, raw);
}

async function analyze() {
  setStatus("Analyzing…", "neutral");
  setOutput("Working…");
  setVerdict("Analyzing…");

  const tab = await getActiveTab();
  if (!tab || !tab.id) throw new Error("No active tab.");
  if (!X_URL_PATTERN.test(tab.url || "")) {
    throw new Error("Open a public X profile tab first.");
  }

  await ensureInjected(tab.id);
  const response = await sendToTab(tab.id, { type: "CAPTURE_X_PROFILE" });
  if (!response || !response.ok) {
    throw new Error(response?.error || "Capture failed.");
  }

  const raw = response.data;
  currentCapture = raw;
  detailedAnalysisBtn.style.display = "inline-block";
  setOutput(raw);
  setStatus("Captured — classifying…", "ok");
  await chrome.runtime.sendMessage({ type: "STORE_RESULT", payload: raw });
  await classify(raw);
  setStatus("Done.", "ok");
}

analyzeBtn.addEventListener("click", () => {
  analyze().catch((error) => {
    setStatus(error.message || String(error), "error");
    setVerdict("Failed", error.message || String(error));
    setOutput({ ok: false, error: error.message || String(error) });
  });
});

loadLastBtn.addEventListener("click", async () => {
  const { lastCapture } = await chrome.storage.local.get(["lastCapture"]);
  if (!lastCapture) {
    setStatus("No saved capture.", "neutral");
    setOutput("No saved capture yet.");
    return;
  }
  currentCapture = lastCapture;
  detailedAnalysisBtn.style.display = "inline-block";
  setOutput(lastCapture);
  setVerdict("Loaded (not re-classified)", captureDetail(lastCapture), "neutral");
  setStatus("Loaded saved result.", "ok");
});

clearBtn.addEventListener("click", async () => {
  await chrome.runtime.sendMessage({ type: "CLEAR_RESULTS" });
  currentCapture = null;
  detailedAnalysisBtn.style.display = "none";
  setOutput("Cleared.");
  setVerdict("Not analyzed yet");
  setStatus("Saved data cleared.", "ok");
});

detailedAnalysisBtn.addEventListener("click", () => {
  if (!currentCapture) {
    setStatus("No capture available.", "error");
    return;
  }
  const base64 = base64urlEncode(currentCapture);
  const url = `http://localhost:3000/analyze?data=${base64}`;
  chrome.tabs.create({ url });
});

(async function init() {
  const { lastCapture } = await chrome.storage.local.get(["lastCapture"]);
  if (lastCapture) {
    currentCapture = lastCapture;
    detailedAnalysisBtn.style.display = "inline-block";
    setOutput(lastCapture);
    setVerdict("Loaded (not re-classified)", captureDetail(lastCapture), "neutral");
    setStatus("Loaded previous capture.", "ok");
  }
})();
