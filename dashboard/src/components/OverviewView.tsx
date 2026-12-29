"use client";

import { useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, ShieldCheck, Sparkles } from "lucide-react";
import type { HeatCell, WindowData } from "@/lib/aggregateLiveEvents";

const HOURS_LABELS = [0, 4, 8, 12, 16, 20, 23];

function cellBackground(risk: number): string {
  if (risk >= 0.52) return "var(--accent-rose)";
  if (risk >= 0.36) return "var(--accent-terracotta)";
  if (risk >= 0.22) return "var(--accent-slate)";
  if (risk > 0) return "var(--accent-sage)";
  return "var(--bg-subtle)";
}

function cellOpacity(risk: number): number {
  if (risk >= 0.52) return 0.85;
  if (risk >= 0.36) return 0.72;
  if (risk >= 0.22) return 0.55;
  if (risk > 0) return 0.38;
  return 0.75;
}

export function OverviewView({
  data,
  tone,
  thresholdIdx,
  loading,
  error,
}: {
  data: WindowData;
  tone: "gentle" | "data";
  thresholdIdx: number;
  loading: boolean;
  error: string | null;
}) {
  const [hovered, setHovered] = useState<HeatCell | null>(null);
  const point = data.threshold_curve[thresholdIdx] ?? data.threshold_curve[0];
  const maxLift = useMemo(
    () => Math.max(...data.top_triggers.map((t) => t.lift), 1),
    [data.top_triggers],
  );

  if (loading) {
    return (
      <div className="view-enter space-y-5">
        <div className="skeleton h-14 w-2/3 rounded-xl" />
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="skeleton h-28 rounded-xl" />
          <div className="skeleton h-28 rounded-xl" />
          <div className="skeleton h-28 rounded-xl" />
        </div>
        <div className="skeleton h-72 rounded-xl" />
      </div>
    );
  }

  return (
    <div className="view-enter space-y-6">
      {/* Editorial Hero Greeting */}
      <div className="space-y-1.5">
        <h2
          className={`text-3xl font-normal tracking-tight sm:text-[34px] ${
            tone === "gentle" ? "font-serif" : "font-mono text-xl sm:text-2xl"
          }`}
        >
          {tone === "gentle" ? (
            <>
              Here&apos;s what your last <span className="italic">{data.days} days</span> actually
              looked like.
            </>
          ) : (
            `window=${data.days}d · n=${data.total_events} · focus=${Math.round(data.focus_ratio * 100)}% · baseline_risk=${data.baseline_risk_rate.toFixed(3)}`
          )}
        </h2>
        <p className="text-sm" style={{ color: "var(--text-muted)" }}>
          Live bucketed counts from your connected API. Zero raw URLs or page titles are ever stored.
        </p>
      </div>

      {error && (
        <div
          className="rounded-xl border px-4 py-3 font-mono text-xs"
          style={{
            borderColor: "var(--accent-terracotta)",
            backgroundColor: "var(--accent-terracotta-soft)",
            color: "var(--accent-terracotta)",
          }}
        >
          {error}
        </div>
      )}

      {data.total_events === 0 && !error && (
        <div className="editorial-card space-y-2 p-6">
          <h3 className="font-serif text-xl font-medium">No live events recorded yet</h3>
          <p className="text-sm leading-relaxed" style={{ color: "var(--text-muted)" }}>
            Connect your <strong>Chrome Extension</strong>, <strong>Android phone</strong>, or{" "}
            <strong>Huawei MatePad</strong> to <code>https://mirrorloop-api.vercel.app</code> and
            hit <strong>Refresh</strong>. Real patterns will populate these charts automatically.
          </p>
        </div>
      )}

      {/* 3 Tactile KPI Tiles */}
      <section className="grid gap-4 sm:grid-cols-3">
        <div className="editorial-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium" style={{ color: "var(--text-muted)" }}>
              Focus vs. Drift
            </span>
            <Sparkles size={15} style={{ color: "var(--accent-sage)" }} />
          </div>
          <p className="tabular mt-3 font-serif text-4xl font-medium">
            {Math.round(data.focus_ratio * 100)}%
          </p>
          <p className="tabular mt-1.5 font-mono text-[11px]" style={{ color: "var(--text-muted)" }}>
            {data.focus_hours}h focused · {data.small_wins} small wins
          </p>
        </div>

        <div className="editorial-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium" style={{ color: "var(--text-muted)" }}>
              Risk Windows Caught
            </span>
            <Activity size={15} style={{ color: "var(--accent-terracotta)" }} />
          </div>
          <p className="tabular mt-3 font-serif text-4xl font-medium">
            {data.total_events === 0 ? "—" : `${Math.round(point.recall * 100)}%`}
          </p>
          <p className="tabular mt-1.5 font-mono text-[11px]" style={{ color: "var(--text-muted)" }}>
            {data.total_events === 0
              ? `threshold ≥ ${point.threshold.toFixed(2)}`
              : `${point.caught} / ${point.total_risk} flagged at ≥ ${point.threshold.toFixed(2)}`}
          </p>
        </div>

        <div className="editorial-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium" style={{ color: "var(--text-muted)" }}>
              Alert Fatigue
            </span>
            <ShieldCheck
              size={15}
              style={{
                color:
                  point.false_alarms_per_day <= 2.0
                    ? "var(--accent-sage)"
                    : "var(--accent-terracotta)",
              }}
            />
          </div>
          <p
            className="tabular mt-3 font-serif text-4xl font-medium"
            style={{
              color:
                point.false_alarms_per_day <= 2.0
                  ? "var(--accent-sage)"
                  : "var(--accent-terracotta)",
            }}
          >
            {point.false_alarms_per_day.toFixed(1)}
            <span className="ml-1.5 font-mono text-xs" style={{ color: "var(--text-muted)" }}>
              /day
            </span>
          </p>
          <p className="tabular mt-1.5 font-mono text-[11px]" style={{ color: "var(--text-muted)" }}>
            precision {Math.round(point.precision * 100)}% · cooldown 45m
          </p>
        </div>
      </section>

      {/* Recharts Area Chart: Focus vs Drift Circadian Rhythm */}
      <section className="editorial-card p-6">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
          <div>
            <h3 className="font-serif text-xl font-medium">Circadian Focus &amp; Drift Rhythm</h3>
            <p className="text-xs" style={{ color: "var(--text-muted)" }}>
              Total minutes of deep focus (sage) vs. browsing &amp; drift (terracotta) by hour of day
            </p>
          </div>
          <div className="flex items-center gap-4 text-[11px]" style={{ color: "var(--text-muted)" }}>
            <span className="inline-flex items-center gap-1.5">
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: "var(--accent-sage)" }}
              />
              Focus
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: "var(--accent-terracotta)" }}
              />
              Drift
            </span>
          </div>
        </div>
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data.hourly_trend} margin={{ top: 6, right: 12, left: -18, bottom: 0 }}>
              <defs>
                <linearGradient id="focusGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="var(--accent-sage)" stopOpacity={0.4} />
                  <stop offset="95%" stopColor="var(--accent-sage)" stopOpacity={0.02} />
                </linearGradient>
                <linearGradient id="driftGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="var(--accent-terracotta)" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="var(--accent-terracotta)" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-hairline)" vertical={false} />
              <XAxis
                dataKey="hour"
                tick={{ fill: "var(--text-muted)", fontSize: 11, fontFamily: "JetBrains Mono, ui-monospace, monospace" }}
                axisLine={false}
                tickLine={false}
                interval={2}
              />
              <YAxis
                tick={{ fill: "var(--text-muted)", fontSize: 11, fontFamily: "JetBrains Mono, ui-monospace, monospace" }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "var(--bg-surface)",
                  border: "1px solid var(--border-hairline)",
                  borderRadius: "10px",
                  color: "var(--text-primary)",
                  fontSize: "12px",
                  fontFamily: "JetBrains Mono, ui-monospace, monospace",
                }}
              />
              <Area
                type="monotone"
                dataKey="focus_min"
                name="Focus (min)"
                stroke="var(--accent-sage)"
                strokeWidth={2}
                fillOpacity={1}
                fill="url(#focusGrad)"
              />
              <Area
                type="monotone"
                dataKey="drift_min"
                name="Drift (min)"
                stroke="var(--accent-terracotta)"
                strokeWidth={2}
                fillOpacity={1}
                fill="url(#driftGrad)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </section>

      {/* Main Grid: 24x7 Heatmap + Top 3 Triggers */}
      <section className="grid gap-4 lg:grid-cols-3">
        <div className="editorial-card p-6 lg:col-span-2">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="font-serif text-xl font-medium">24×7 Trigger Heatmap</h3>
              <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                Mean risk score across {data.total_events.toLocaleString()} live bucketed events
              </p>
            </div>
            <div className="flex items-center gap-1.5 text-[11px]" style={{ color: "var(--text-muted)" }}>
              <span>Calm</span>
              {[0.1, 0.25, 0.4, 0.6].map((lvl) => (
                <span
                  key={lvl}
                  className="h-2.5 w-2.5 rounded-[3px]"
                  style={{ backgroundColor: cellBackground(lvl), opacity: cellOpacity(lvl) }}
                />
              ))}
              <span>High</span>
            </div>
          </div>

          <div className="space-y-1.5 overflow-x-auto">
            {data.heatmap.map((row) => (
              <div key={row[0].day} className="flex min-w-[460px] items-center gap-2">
                <span className="w-8 font-mono text-[11px]" style={{ color: "var(--text-muted)" }}>
                  {row[0].day}
                </span>
                <div
                  className="grid flex-1 gap-1"
                  style={{ gridTemplateColumns: "repeat(24, minmax(0, 1fr))" }}
                >
                  {row.map((cell) => (
                    <button
                      key={`${cell.day}-${cell.hour}`}
                      type="button"
                      onMouseEnter={() => setHovered(cell)}
                      onFocus={() => setHovered(cell)}
                      className="h-6 rounded-[4px] transition-transform hover:scale-110 hover:ring-1"
                      style={{
                        backgroundColor: cellBackground(cell.risk),
                        opacity: cellOpacity(cell.risk),
                      }}
                      aria-label={`${cell.day} ${cell.hour}:00 risk ${cell.risk}`}
                    />
                  ))}
                </div>
              </div>
            ))}
            <div className="flex min-w-[460px] items-center gap-2 pt-1">
              <span className="w-8" />
              <div
                className="flex flex-1 justify-between font-mono text-[10px]"
                style={{ color: "var(--text-muted)" }}
              >
                {HOURS_LABELS.map((h) => (
                  <span key={h}>{String(h).padStart(2, "0")}h</span>
                ))}
              </div>
            </div>
          </div>

          <div
            className="tabular mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border px-3.5 py-2.5 font-mono text-xs"
            style={{
              borderColor: "var(--border-hairline)",
              backgroundColor: "var(--bg-subtle)",
              color: "var(--text-muted)",
            }}
          >
            {hovered ? (
              <>
                <span style={{ color: "var(--text-primary)" }}>
                  {hovered.day} · {String(hovered.hour).padStart(2, "0")}:00
                </span>
                <span>
                  risk={hovered.risk.toFixed(2)} · switches={hovered.avg_switches} · mood=
                  {hovered.top_mood} · n={hovered.samples}
                </span>
              </>
            ) : (
              <span>Hover any tile to inspect switch velocity, dominant mood, and sample count.</span>
            )}
          </div>
        </div>

        <div className="editorial-card p-6">
          <h3 className="font-serif text-xl font-medium">Top 3 Triggers</h3>
          <p className="mt-0.5 text-xs" style={{ color: "var(--text-muted)" }}>
            Relative lift vs. {Math.round(data.baseline_risk_rate * 100)}% baseline rate
          </p>

          {data.top_triggers.length === 0 ? (
            <p className="mt-8 text-xs italic" style={{ color: "var(--text-muted)" }}>
              No trigger signals recorded yet in this window.
            </p>
          ) : (
            <div className="mt-6 space-y-6">
              {data.top_triggers.map((item, idx) => {
                const barColor =
                  idx === 0
                    ? "var(--accent-rose)"
                    : idx === 1
                      ? "var(--accent-terracotta)"
                      : "var(--accent-slate)";
                return (
                  <div key={item.label} className="space-y-2">
                    <div className="flex items-baseline justify-between gap-2 text-xs">
                      <span className="font-medium">
                        {idx + 1}. {item.label}
                      </span>
                      <span className="tabular font-mono text-sm font-semibold" style={{ color: barColor }}>
                        {item.lift.toFixed(2)}×
                      </span>
                    </div>
                    <div className="h-2 w-full rounded-full" style={{ backgroundColor: "var(--bg-subtle)" }}>
                      <div
                        className="h-2 rounded-full transition-all duration-500"
                        style={{
                          width: `${Math.min(100, (item.lift / maxLift) * 100)}%`,
                          backgroundColor: barColor,
                        }}
                      />
                    </div>
                    <p className="tabular font-mono text-[11px]" style={{ color: "var(--text-muted)" }}>
                      {Math.round(item.rate * 100)}% risk rate · n={item.count}
                    </p>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
