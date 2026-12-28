import {
  type AppCategory,
  type MirrorTone,
  type PrivacySafeEvent,
  buildMirrorSummary,
} from "./categorizer.js";

interface PopupState {
  queue?: PrivacySafeEvent[];
  recentSwitchTs?: number[];
  currentCategory?: AppCategory;
  currentIncognito?: boolean;
  tone?: MirrorTone;
  lastSyncOk?: boolean | null;
  apiKey?: string;
  serverUrl?: string;
  theme?: "dark" | "light";
}

function el<T extends HTMLElement>(id: string): T {
  const node = document.getElementById(id);
  if (!node) throw new Error(`Missing element #${id}`);
  return node as T;
}

async function render(): Promise<void> {
  const state = (await chrome.storage.local.get([
    "queue",
    "recentSwitchTs",
    "currentCategory",
    "currentIncognito",
    "tone",
    "lastSyncOk",
    "apiKey",
    "serverUrl",
    "theme",
  ])) as PopupState;

  const isDark = state.theme !== "light";
  document.body.classList.toggle("dark", isDark);
  el<HTMLButtonElement>("themeToggle").textContent = isDark ? "Paper" : "Night";

  const nowMs = Date.now();
  const switches10m = (state.recentSwitchTs ?? []).filter((t) => t >= nowMs - 10 * 60_000).length;
  const tone: MirrorTone = state.tone === "data" ? "data" : "gentle";
  const category = state.currentCategory ?? "browser";
  const queued = state.queue?.length ?? 0;

  const summary = buildMirrorSummary({
    hourLocal: new Date(nowMs).getHours(),
    switches10m,
    hasIncognito: Boolean(state.currentIncognito),
    tone,
  });

  el<HTMLButtonElement>("toneGentle").classList.toggle("active", tone === "gentle");
  el<HTMLButtonElement>("toneData").classList.toggle("active", tone === "data");
  el("cardLabel").textContent = tone === "gentle" ? "Calm Mirror" : "RISK WINDOW";

  const pill = el("riskPill");
  pill.textContent = `${summary.riskLevel.toUpperCase()} · ${summary.riskScore.toFixed(2)}`;
  pill.className = `pill ${summary.riskLevel === "low" ? "" : summary.riskLevel}`.trim();

  const msg = el("mirrorMsg");
  msg.textContent = summary.message;
  msg.className = tone === "data" ? "msg mono" : "msg";

  const action = el("mirrorAction");
  action.textContent = summary.action;
  action.className = tone === "data" ? "action mono" : "action";

  el("switchCount").textContent = String(switches10m);
  el("categoryVal").textContent = category;
  el("queueCount").textContent = String(queued);

  const dot = el("syncDot");
  dot.className = state.lastSyncOk === true ? "dot ok" : state.lastSyncOk === false ? "dot err" : "dot";

  const urlInput = el<HTMLInputElement>("serverUrlInput");
  if (document.activeElement !== urlInput) {
    urlInput.value = state.serverUrl ?? "http://localhost:8000/api/v1/events/batch";
  }

  const keyInput = el<HTMLInputElement>("apiKeyInput");
  if (document.activeElement !== keyInput) {
    keyInput.value = state.apiKey ?? "";
  }
}

el<HTMLInputElement>("serverUrlInput").addEventListener("change", async (event) => {
  const raw = (event.target as HTMLInputElement).value.trim().replace(/\/+$/, "");
  if (!raw) {
    await chrome.storage.local.set({ serverUrl: "http://localhost:8000/api/v1/events/batch" });
    return;
  }
  const normalized = raw.endsWith("/api/v1/events/batch") ? raw : `${raw}/api/v1/events/batch`;
  await chrome.storage.local.set({ serverUrl: normalized });
  await render();
});

el<HTMLInputElement>("apiKeyInput").addEventListener("change", async (event) => {
  const input = event.target as HTMLInputElement;
  await chrome.storage.local.set({ apiKey: input.value.trim() });
});

async function setTone(tone: MirrorTone): Promise<void> {
  await chrome.storage.local.set({ tone });
  await render();
}

el<HTMLButtonElement>("toneGentle").addEventListener("click", () => void setTone("gentle"));
el<HTMLButtonElement>("toneData").addEventListener("click", () => void setTone("data"));

el<HTMLButtonElement>("themeToggle").addEventListener("click", async () => {
  const isDarkNow = document.body.classList.contains("dark");
  await chrome.storage.local.set({ theme: isDarkNow ? "light" : "dark" });
  await render();
});

el<HTMLButtonElement>("syncBtn").addEventListener("click", async () => {
  const btn = el<HTMLButtonElement>("syncBtn");
  btn.textContent = "Syncing…";
  btn.disabled = true;
  try {
    await chrome.runtime.sendMessage({ type: "MIRRORLOOP_SYNC_NOW" });
  } catch {
    // Offline or service worker asleep.
  } finally {
    btn.textContent = "Sync now";
    btn.disabled = false;
    await render();
  }
});

void render();
