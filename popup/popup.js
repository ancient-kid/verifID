const captureBtn = document.getElementById("captureBtn");
const loadLastBtn = document.getElementById("loadLastBtn");
const clearBtn = document.getElementById("clearBtn");
const outputEl = document.getElementById("output");
const statusText = document.getElementById("statusText");

function setStatus(text, tone = "neutral") {
  statusText.textContent = text;
  statusText.style.color = tone === "error" ? "#f87171" : tone === "ok" ? "#34d399" : "#9aa4af";
}

function pretty(value) {
  return JSON.stringify(value, null, 2);
}

function setOutput(value) {
  outputEl.textContent = typeof value === "string" ? value : pretty(value);
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function getActiveTab() {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  return tabs?.[0] || null;
}

function sendMessageToTab(tabId, message) {
  return new Promise((resolve, reject) => {
    chrome.tabs.sendMessage(tabId, message, (response) => {
      const err = chrome.runtime.lastError;
      if (err) {
        reject(new Error(err.message));
        return;
      }
      resolve(response);
    });
  });
}

async function injectContentScript(tabId) {
  await chrome.scripting.executeScript({
    target: { tabId },
    files: ["content/content.js"]
  });

  await sleep(300);
}

async function captureCurrentTab() {
  const tab = await getActiveTab();
  if (!tab || !tab.id) {
    throw new Error("No active tab found.");
  }

  const url = tab.url || "";
  if (!/^https:\/\/(x\.com|twitter\.com)\//i.test(url)) {
    throw new Error("Open a public X profile tab first.");
  }

  let response = null;

  try {
    response = await sendMessageToTab(tab.id, { type: "CAPTURE_X_PROFILE" });
  } catch {
    await injectContentScript(tab.id);
    response = await sendMessageToTab(tab.id, { type: "CAPTURE_X_PROFILE" });
  }

  if (!response || !response.ok) {
    throw new Error(response?.error || "Capture failed.");
  }

  return response.data;
}

async function loadLastResult() {
  const data = await chrome.storage.local.get(["lastCapture", "captureHistory"]);
  return {
    lastCapture: data.lastCapture ?? null,
    captureHistory: Array.isArray(data.captureHistory) ? data.captureHistory : []
  };
}

async function saveLastResult(payload) {
  await chrome.runtime.sendMessage({
    type: "STORE_RESULT",
    payload
  });
}

captureBtn.addEventListener("click", async () => {
  try {
    setStatus("Capturing live data...", "neutral");
    setOutput("Working...");

    const result = await captureCurrentTab();
    setOutput(result);
    setStatus("Capture completed.", "ok");
    await saveLastResult(result);
  } catch (error) {
    setStatus(error.message || String(error), "error");
    setOutput({
      ok: false,
      error: error.message || String(error)
    });
  }
});

loadLastBtn.addEventListener("click", async () => {
  try {
    setStatus("Loading saved result...", "neutral");
    const { lastCapture, captureHistory } = await loadLastResult();

    if (!lastCapture) {
      setOutput("No saved capture yet.");
      setStatus("No saved capture found.", "neutral");
      return;
    }

    setOutput({
      lastCapture,
      historyCount: captureHistory.length
    });
    setStatus("Loaded saved result.", "ok");
  } catch (error) {
    setStatus(error.message || String(error), "error");
  }
});

clearBtn.addEventListener("click", async () => {
  try {
    setStatus("Clearing saved data...", "neutral");
    await chrome.runtime.sendMessage({ type: "CLEAR_RESULTS" });
    setOutput("Cleared.");
    setStatus("Saved data cleared.", "ok");
  } catch (error) {
    setStatus(error.message || String(error), "error");
  }
});

(async function init() {
  const data = await chrome.storage.local.get(["lastCapture"]);
  if (data.lastCapture) {
    setOutput(data.lastCapture);
    setStatus("Loaded previous capture.", "ok");
  } else {
    setStatus("Idle", "neutral");
  }
})();