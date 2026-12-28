export type AppCategory =
  | "coding"
  | "study"
  | "browser"
  | "social"
  | "video"
  | "chat"
  | "other";

export type MirrorTone = "gentle" | "data";

/** Privacy-strict event shape matching `backend/app/schemas/events.py`. */
export interface PrivacySafeEvent {
  device_type: "desktop_chrome";
  ts_bucket: string;
  app_category: AppCategory;
  switch_count: number;
  duration_sec: number;
  is_night: boolean;
  is_incognito_session: boolean;
}

const HOST_RULES: Array<[RegExp, AppCategory]> = [
  [/(github\.com|gitlab\.com|stackoverflow\.com|localhost|127\.0\.0\.1|vercel\.com|supabase\.com|codepen\.io)/, "coding"],
  [/(docs\.|developer\.|arxiv\.org|notion\.so|coursera\.org|kaggle\.com|huggingface\.co|medium\.com|wikipedia\.org)/, "study"],
  [/(youtube\.com|youtu\.be|twitch\.tv|netflix\.com|vimeo\.com|bilibili\.com)/, "video"],
  [/(instagram\.com|tiktok\.com|twitter\.com|x\.com|reddit\.com|facebook\.com|threads\.net)/, "social"],
  [/(web\.whatsapp\.com|discord\.com|telegram\.org|slack\.com|messenger\.com)/, "chat"],
];

/**
 * Maps a raw URL to a coarse category **strictly in memory**.
 * The input URL and hostname are discarded immediately and never returned.
 */
export function categorizeUrl(rawUrl: string | undefined): AppCategory {
  if (!rawUrl) return "other";
  if (rawUrl.startsWith("chrome://") || rawUrl.startsWith("chrome-extension://")) {
    return "browser";
  }

  let hostname = "";
  try {
    hostname = new URL(rawUrl).hostname.toLowerCase();
  } catch {
    return "other";
  }

  for (const [pattern, category] of HOST_RULES) {
    if (pattern.test(hostname)) {
      return category;
    }
  }
  return "browser";
}

export function buildMirrorSummary(params: {
  hourLocal: number;
  switches10m: number;
  hasIncognito: boolean;
  tone: MirrorTone;
}): { riskScore: number; riskLevel: "low" | "elevated" | "high"; message: string; action: string } {
  let score = 0.05;
  const triggers: string[] = [];

  if (params.hourLocal >= 23 || params.hourLocal <= 5) {
    score += 0.25;
    triggers.push("late_night_window");
  }
  if (params.switches10m >= 8) {
    score += 0.3;
    triggers.push("rapid_tab_switching");
  } else if (params.switches10m >= 5) {
    score += 0.15;
    triggers.push("moderate_tab_switching");
  }
  if (params.hasIncognito) {
    score += 0.25;
    triggers.push("incognito_session_signal");
  }

  const riskScore = Math.min(1, Math.round(score * 100) / 100);
  const riskLevel = riskScore >= 0.65 ? "high" : riskScore >= 0.35 ? "elevated" : "low";

  if (params.tone === "data") {
    const signals = triggers.length > 0 ? triggers.join(", ") : "none";
    return {
      riskScore,
      riskLevel,
      message: `${String(params.hourLocal).padStart(2, "0")}:00 · switches_10m=${params.switches10m} · risk=${riskScore.toFixed(2)} (${riskLevel}). Signals: ${signals}.`,
      action:
        riskLevel === "high"
          ? "action=pause_120s | reset_context=true"
          : riskLevel === "elevated"
            ? "action=break_60s | single_tab_focus=true"
            : "action=maintain_pace",
    };
  }

  if (riskLevel === "high") {
    return {
      riskScore,
      riskLevel,
      message: `Hey — ${params.switches10m} quick tab switches right now looks like a tough window. No judgment, just data.`,
      action: "Step away for 2 minutes, breathe, or close extra tabs.",
    };
  }
  if (riskLevel === "elevated") {
    return {
      riskScore,
      riskLevel,
      message: "Heads up — a small drift pattern is starting. Catching it early saves energy.",
      action: "Pick one tab to stay on for the next 10 minutes.",
    };
  }
  return {
    riskScore,
    riskLevel,
    message: "Patterns look steady right now. Keep a calm, sustainable pace.",
    action: "Protect your next break.",
  };
}
