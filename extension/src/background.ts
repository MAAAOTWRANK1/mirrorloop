import {
  type AppCategory,
  type MirrorTone,
  type PrivacySafeEvent,
  buildMirrorSummary,
  categorizeUrl,
} from "./categorizer.js";

const API_URL = "http://localhost:8000/api/v1/events/batch";
const FLUSH_ALARM = "mirrorloop_flush";
const COOLDOWN_MS = 45 * 60_000;
const MAX_ALERTS_PER_DAY = 4;

interface StoredState {
  queue: PrivacySafeEvent[];
  recentSwitchTs: number[];
  currentCategory: AppCategory;
  currentIncognito: boolean;
  lastTickMs: number;
  isIdle: boolean;
  isWindowFocused: boolean;
  tone: MirrorTone;
  lastSyncOk: boolean | null;
  apiKey: string;
  serverUrl: string;
  alertsDateKey: string;
  alertsSentToday: number;
  lastAlertMs: number;
}

const DEFAULT_STATE: StoredState = {
  queue: [],
  recentSwitchTs: [],
  currentCategory: "browser",
  currentIncognito: false,
  lastTickMs: Date.now(),
  isIdle: false,
  isWindowFocused: true,
  tone: "gentle",
  lastSyncOk: null,
  apiKey: "",
  serverUrl: API_URL,
  alertsDateKey: "",
  alertsSentToday: 0,
  lastAlertMs: 0,
};

async function loadState(): Promise<StoredState> {
  const stored = await chrome.storage.local.get(Object.keys(DEFAULT_STATE));
  return { ...DEFAULT_STATE, ...(stored as Partial<StoredState>) };
}

async function saveState(state: StoredState): Promise<void> {
  await chrome.storage.local.set(state);
}

function getMinuteBucketIso(nowMs: number): string {
  const d = new Date(nowMs);
  d.setUTCSeconds(0, 0);
  return d.toISOString();
}

function isNightLocal(nowMs: number): boolean {
  const h = new Date(nowMs).getHours();
  return h >= 23 || h <= 5;
}

function localDateKey(nowMs: number): string {
  const d = new Date(nowMs);
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${m}-${day}`;
}

async function maybeNotifyCalmMirror(state: StoredState, nowMs: number): Promise<void> {
  const today = localDateKey(nowMs);
  if (state.alertsDateKey !== today) {
    state.alertsDateKey = today;
    state.alertsSentToday = 0;
  }

  // Enforce strict anti-spam guardrails (max 4/day, 45m cooldown)
  if (state.alertsSentToday >= MAX_ALERTS_PER_DAY) return;
  if (state.lastAlertMs > 0 && nowMs - state.lastAlertMs < COOLDOWN_MS) return;

  const summary = buildMirrorSummary({
    hourLocal: new Date(nowMs).getHours(),
    switches10m: state.recentSwitchTs.length,
    hasIncognito: state.currentIncognito,
    tone: state.tone,
  });

  if (summary.riskLevel !== "high") return;

  state.alertsSentToday += 1;
  state.lastAlertMs = nowMs;

  chrome.notifications.create(`mirrorloop_${nowMs}`, {
    type: "basic",
    iconUrl: chrome.runtime.getURL("icons/icon128.png"),
    title: state.tone === "gentle" ? "MirrorLoop · Calm check-in" : "MirrorLoop · HIGH RISK",
    message: `${summary.message} ${summary.action}`,
    priority: 1,
  });
}

function pruneRecentSwitches(timestamps: number[], nowMs: number): number[] {
  const cutoff = nowMs - 10 * 60_000;
  return timestamps.filter((t) => t >= cutoff);
}

function appendOrMergeEvent(
  queue: PrivacySafeEvent[],
  next: {
    tsBucket: string;
    category: AppCategory;
    switchDelta: number;
    durationDeltaSec: number;
    isNight: boolean;
    isIncognito: boolean;
  },
): PrivacySafeEvent[] {
  const last = queue[queue.length - 1];
  if (
    last &&
    last.ts_bucket === next.tsBucket &&
    last.app_category === next.category &&
    last.is_incognito_session === next.isIncognito
  ) {
    last.switch_count = Math.min(500, last.switch_count + next.switchDelta);
    last.duration_sec = Math.min(3600, last.duration_sec + next.durationDeltaSec);
    return queue;
  }
  queue.push({
    device_type: "desktop_chrome",
    ts_bucket: next.tsBucket,
    app_category: next.category,
    switch_count: Math.min(500, next.switchDelta),
    duration_sec: Math.min(3600, next.durationDeltaSec),
    is_night: next.isNight,
    is_incognito_session: next.isIncognito,
  });
  return queue.slice(-500); // bound offline queue memory
}

async function recordTabActivity(tab: chrome.tabs.Tab | undefined, isSwitch: boolean): Promise<void> {
  if (!tab) return;
  const nowMs = Date.now();
  const state = await loadState();
  const category = categorizeUrl(tab.url); // raw URL discarded immediately
  const elapsedSec =
    state.isIdle || !state.isWindowFocused
      ? 0
      : Math.min(300, Math.max(0, Math.round((nowMs - state.lastTickMs) / 1000)));

  state.queue = appendOrMergeEvent(state.queue, {
    tsBucket: getMinuteBucketIso(nowMs),
    category: isSwitch ? state.currentCategory : category,
    switchDelta: isSwitch ? 1 : 0,
    durationDeltaSec: elapsedSec,
    isNight: isNightLocal(nowMs),
    isIncognito: isSwitch ? state.currentIncognito : Boolean(tab.incognito),
  });

  if (isSwitch) {
    state.recentSwitchTs = pruneRecentSwitches([...state.recentSwitchTs, nowMs], nowMs);
  } else {
    state.recentSwitchTs = pruneRecentSwitches(state.recentSwitchTs, nowMs);
  }

  state.currentCategory = category;
  state.currentIncognito = Boolean(tab.incognito);
  state.lastTickMs = nowMs;
  await maybeNotifyCalmMirror(state, nowMs);
  await saveState(state);
}

async function flushQueue(): Promise<boolean> {
  const state = await loadState();
  if (state.queue.length === 0) {
    state.lastSyncOk = true;
    await saveState(state);
    return true;
  }

  const batch = state.queue.slice(0, 100);
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (state.apiKey.trim()) {
    headers["X-API-Key"] = state.apiKey.trim();
  }
  const targetUrl = state.serverUrl.trim() || API_URL;
  try {
    const res = await fetch(targetUrl, {
      method: "POST",
      headers,
      body: JSON.stringify({ events: batch }),
    });
    if (!res.ok) {
      state.lastSyncOk = false;
      await saveState(state);
      return false;
    }
    state.queue = state.queue.slice(batch.length);
    state.lastSyncOk = true;
    await saveState(state);
    return true;
  } catch {
    state.lastSyncOk = false;
    await saveState(state);
    return false;
  }
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.idle.setDetectionInterval(120);
  chrome.alarms.create(FLUSH_ALARM, { periodInMinutes: 2 });
});

chrome.tabs.onActivated.addListener(async (activeInfo) => {
  try {
    const tab = await chrome.tabs.get(activeInfo.tabId);
    await recordTabActivity(tab, true);
  } catch {
    // Tab may have closed before retrieval.
  }
});

chrome.tabs.onUpdated.addListener(async (_tabId, changeInfo, tab) => {
  if (tab.active && (changeInfo.url || changeInfo.status === "complete")) {
    await recordTabActivity(tab, Boolean(changeInfo.url));
  }
});

chrome.idle.onStateChanged.addListener(async (idleState) => {
  const state = await loadState();
  state.isIdle = idleState !== "active";
  state.lastTickMs = Date.now();
  await saveState(state);
});

chrome.windows.onFocusChanged.addListener(async (windowId) => {
  const state = await loadState();
  const focused = windowId !== chrome.windows.WINDOW_ID_NONE;
  state.isWindowFocused = focused;
  state.lastTickMs = Date.now();
  await saveState(state);
});

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name === FLUSH_ALARM) {
    await flushQueue();
  }
});

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type === "MIRRORLOOP_SYNC_NOW") {
    flushQueue().then((ok) => sendResponse({ ok }));
    return true;
  }
  return false;
});
