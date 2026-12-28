export interface RawLiveEvent {
  device_type: "android" | "desktop_chrome";
  ts_bucket: string;
  app_category: string;
  switch_count: number;
  duration_sec: number;
  is_night: boolean;
  is_incognito_session: boolean;
  mood_tap?: string | null;
  event_tag?: string | null;
}

export interface HeatCell {
  day: string;
  hour: number;
  risk: number;
  avg_switches: number;
  top_mood: string;
  samples: number;
}

export interface TriggerItem {
  label: string;
  lift: number;
  rate: number;
  count: number;
}

export interface ThresholdPoint {
  threshold: number;
  caught: number;
  total_risk: number;
  recall: number;
  false_alarms_per_day: number;
  precision: number;
}

export interface HourlyPoint {
  hour: string;
  focus_min: number;
  drift_min: number;
  avg_risk: number;
}

export interface WindowData {
  days: number;
  total_events: number;
  focus_ratio: number;
  focus_hours: number;
  small_wins: number;
  baseline_risk_rate: number;
  heatmap: HeatCell[][];
  hourly_trend: HourlyPoint[];
  top_triggers: TriggerItem[];
  threshold_curve: ThresholdPoint[];
}

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const FOCUS_CATS = new Set(["coding", "study"]);
const RISK_MOODS = new Set(["bored", "stuck", "tired", "lonely"]);
const THRESHOLDS = Array.from({ length: 13 }, (_, i) => Number((0.3 + i * 0.05).toFixed(2)));

function riskScore(ev: RawLiveEvent): number {
  let score = 0.05;
  if (ev.is_night) score += 0.25;
  if (ev.switch_count >= 8) score += 0.3;
  else if (ev.switch_count >= 5) score += 0.15;
  if (ev.is_incognito_session) score += 0.25;
  if (ev.mood_tap && RISK_MOODS.has(ev.mood_tap)) score += 0.2;
  return Math.min(1, score);
}

function isRiskEvent(ev: RawLiveEvent): boolean {
  return Boolean(
    ev.is_incognito_session || ev.event_tag === "urge" || ev.event_tag === "slip_reset",
  );
}

/**
 * Computes MirrorLoop's Overview WindowData directly from real API-exported events.
 * Mirrors `ml/build_dashboard_data.py` so Demo and Live modes share identical semantics.
 */
export function aggregateLiveEvents(events: RawLiveEvent[], days: number): WindowData {
  const parsed = events
    .map((ev) => ({ ts: new Date(ev.ts_bucket).getTime(), ev }))
    .filter((item) => Number.isFinite(item.ts));

  const maxTs = parsed.length > 0 ? Math.max(...parsed.map((p) => p.ts)) : Date.now();
  const cutoffMs = days * 86_400_000;
  const inWindow = parsed.filter((p) => maxTs - p.ts <= cutoffMs);

  const totalSec = inWindow.reduce((sum, p) => sum + Math.max(0, p.ev.duration_sec), 0) || 1;
  const focusSec = inWindow
    .filter((p) => FOCUS_CATS.has(p.ev.app_category))
    .reduce((sum, p) => sum + Math.max(0, p.ev.duration_sec), 0);

  // 7x24 heatmap (Mon=0 .. Sun=6)
  const riskSum = Array.from({ length: 7 }, () => Array<number>(24).fill(0));
  const swSum = Array.from({ length: 7 }, () => Array<number>(24).fill(0));
  const counts = Array.from({ length: 7 }, () => Array<number>(24).fill(0));
  const moods: Array<Array<Map<string, number>>> = Array.from({ length: 7 }, () =>
    Array.from({ length: 24 }, () => new Map<string, number>()),
  );

  for (const { ts, ev } of inWindow) {
    const d = new Date(ts);
    const weekday = (d.getDay() + 6) % 7; // Convert Sun=0 to Mon=0
    const hour = d.getHours();
    riskSum[weekday][hour] += riskScore(ev);
    swSum[weekday][hour] += ev.switch_count;
    counts[weekday][hour] += 1;
    if (ev.mood_tap) {
      const m = moods[weekday][hour];
      m.set(ev.mood_tap, (m.get(ev.mood_tap) ?? 0) + 1);
    }
  }

  const heatmap: HeatCell[][] = DAYS.map((day, d) =>
    Array.from({ length: 24 }, (_, h) => {
      const n = counts[d][h];
      let topMood = "none";
      let topCount = 0;
      for (const [k, v] of moods[d][h].entries()) {
        if (v > topCount) {
          topMood = k;
          topCount = v;
        }
      }
      return {
        day,
        hour: h,
        risk: n > 0 ? Number((riskSum[d][h] / n).toFixed(3)) : 0,
        avg_switches: n > 0 ? Number((swSum[d][h] / n).toFixed(1)) : 0,
        top_mood: topMood,
        samples: n,
      };
    }),
  );

  const scored = inWindow.map(({ ev }) => ({
    score: riskScore(ev),
    risk: isRiskEvent(ev),
    ev,
  }));
  const baseRate =
    scored.length > 0 ? scored.filter((s) => s.risk).length / scored.length : 0;

  const triggerDefs: Array<[string, (ev: RawLiveEvent) => boolean]> = [
    ["Late night (23–05h)", (e) => e.is_night],
    ["Rapid switching (≥8)", (e) => e.switch_count >= 8],
    ["Stuck or lonely mood", (e) => e.mood_tap === "stuck" || e.mood_tap === "lonely"],
    ["Bored / tired drift", (e) => e.mood_tap === "bored" || e.mood_tap === "tired"],
  ];

  const topTriggers: TriggerItem[] = triggerDefs
    .map(([label, pred]) => {
      const matched = scored.filter((s) => pred(s.ev));
      if (matched.length === 0) return null;
      const rate = matched.filter((m) => m.risk).length / matched.length;
      const lift = baseRate > 0 ? rate / baseRate : 0;
      return {
        label,
        lift: Number(lift.toFixed(2)),
        rate: Number(rate.toFixed(3)),
        count: matched.length,
      };
    })
    .filter((item): item is TriggerItem => item !== null)
    .sort((a, b) => b.lift - a.lift)
    .slice(0, 3);

  const totalRisk = scored.filter((s) => s.risk).length || 1;
  const thresholdCurve: ThresholdPoint[] = THRESHOLDS.map((th) => {
    const tp = scored.filter((s) => s.score >= th && s.risk).length;
    const fp = scored.filter((s) => s.score >= th && !s.risk).length;
    return {
      threshold: th,
      caught: tp,
      total_risk: totalRisk,
      recall: Number((tp / totalRisk).toFixed(3)),
      false_alarms_per_day: Number((fp / Math.max(1, days)).toFixed(2)),
      precision: Number((tp / Math.max(1, tp + fp)).toFixed(3)),
    };
  });

  const hourlyTrend: HourlyPoint[] = Array.from({ length: 24 }, (_, h) => {
    const inH = inWindow.filter((p) => new Date(p.ts).getHours() === h).map((p) => p.ev);
    const fMin =
      inH
        .filter((e) => FOCUS_CATS.has(e.app_category))
        .reduce((s, e) => s + Math.max(0, e.duration_sec), 0) / 60;
    const dMin =
      inH
        .filter((e) => !FOCUS_CATS.has(e.app_category))
        .reduce((s, e) => s + Math.max(0, e.duration_sec), 0) / 60;
    const avgRisk = inH.length > 0 ? inH.reduce((s, e) => s + riskScore(e), 0) / inH.length : 0;
    return {
      hour: `${String(h).padStart(2, "0")}h`,
      focus_min: Number(fMin.toFixed(1)),
      drift_min: Number(dMin.toFixed(1)),
      avg_risk: Number(avgRisk.toFixed(3)),
    };
  });

  return {
    days,
    total_events: inWindow.length,
    focus_ratio: Number((focusSec / totalSec).toFixed(4)),
    focus_hours: Number((focusSec / 3600).toFixed(1)),
    small_wins: inWindow.filter((p) => p.ev.event_tag === "small_win_done").length,
    baseline_risk_rate: Number(baseRate.toFixed(3)),
    heatmap,
    hourly_trend: hourlyTrend,
    top_triggers: topTriggers,
    threshold_curve: thresholdCurve,
  };
}
