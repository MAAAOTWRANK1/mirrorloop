"use client";

import { useEffect, useMemo, useState } from "react";
import {
  BarChart3,
  KeyRound,
  LayoutDashboard,
  Menu,
  Moon,
  RefreshCw,
  ShieldCheck,
  Sun,
  Workflow,
  X,
} from "lucide-react";
import { type DeepMlReport, type ModelRow, ModelsView } from "@/components/ModelsView";
import { OverviewView } from "@/components/OverviewView";
import { PrivacyCenter } from "@/components/PrivacyCenter";
import { type AgentScenario, TraceViewer } from "@/components/TraceViewer";
import rawData from "@/data/synthetic_dashboard.json";
import {
  type RawLiveEvent,
  type WindowData,
  aggregateLiveEvents,
} from "@/lib/aggregateLiveEvents";

type WindowKey = "7d" | "30d" | "90d";
type ToneMode = "gentle" | "data";
type TabKey = "overview" | "models" | "traces" | "privacy";
type DataSourceMode = "demo" | "live";

interface DashboardPayload {
  source: string;
  alert_budget_max_fp_per_day: number;
  windows: Record<WindowKey, WindowData>;
  model_comparison: ModelRow[];
  deep_ml: DeepMlReport | null;
  agent_scenarios: AgentScenario[];
}

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const payload = rawData as DashboardPayload;
const RANGE_DAYS: Record<WindowKey, number> = { "7d": 7, "30d": 30, "90d": 90 };

const NAV_ITEMS: Array<{ key: TabKey; label: string; icon: typeof LayoutDashboard }> = [
  { key: "overview", label: "Overview", icon: LayoutDashboard },
  { key: "models", label: "Models & Drift", icon: BarChart3 },
  { key: "traces", label: "Trace Inspector", icon: Workflow },
  { key: "privacy", label: "Privacy Center", icon: ShieldCheck },
];

export default function DashboardPage() {
  const [tab, setTab] = useState<TabKey>("overview");
  const [range, setRange] = useState<WindowKey>("30d");
  const [tone, setTone] = useState<ToneMode>("gentle");
  const [dataSource, setDataSource] = useState<DataSourceMode>("demo");
  const [liveEvents, setLiveEvents] = useState<RawLiveEvent[] | null>(null);
  const [liveStatus, setLiveStatus] = useState<string | null>(null);
  const [apiKey, setApiKey] = useState("");
  const [showKeyPopover, setShowKeyPopover] = useState(false);
  const [loadingLive, setLoadingLive] = useState(false);
  const [isDark, setIsDark] = useState(true); // Soft Night default
  const [thresholdIdx, setThresholdIdx] = useState(7);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  // Restore saved theme preference (defaults to Soft Night dark)
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem("mirrorloop_theme");
      if (saved === "light") {
        setIsDark(false);
        document.documentElement.classList.remove("dark");
      } else {
        setIsDark(true);
        document.documentElement.classList.add("dark");
      }
    } catch {
      // Ignore storage access restrictions
    }
  }, []);

  function toggleTheme() {
    const next = !isDark;
    setIsDark(next);
    document.documentElement.classList.toggle("dark", next);
    try {
      window.localStorage.setItem("mirrorloop_theme", next ? "dark" : "light");
    } catch {
      // Ignore
    }
  }

  async function switchDataSource(next: DataSourceMode) {
    setDataSource(next);
    if (next === "demo") {
      setLiveStatus(null);
      return;
    }
    setLoadingLive(true);
    setLiveStatus(null);
    try {
      const headers: Record<string, string> = {};
      if (apiKey.trim()) headers["X-API-Key"] = apiKey.trim();
      const res = await fetch(`${API_URL}/api/v1/account/export`, { headers });
      if (!res.ok) {
        throw new Error(res.status === 401 ? "HTTP 401 — check X-API-Key" : `HTTP ${res.status}`);
      }
      const body = (await res.json()) as { telemetry_events?: RawLiveEvent[] };
      const rows = Array.isArray(body.telemetry_events) ? body.telemetry_events : [];
      setLiveEvents(rows);
      setLiveStatus(
        rows.length > 0
          ? `Connected · ${rows.length.toLocaleString()} live events loaded.`
          : "Connected · 0 live events stored yet.",
      );
    } catch (err) {
      setLiveEvents([]);
      setLiveStatus(
        err instanceof Error
          ? `API offline (${err.message}). Showing empty live state.`
          : "API offline.",
      );
    } finally {
      setLoadingLive(false);
    }
  }

  const data: WindowData = useMemo(() => {
    if (dataSource === "live") {
      return aggregateLiveEvents(liveEvents ?? [], RANGE_DAYS[range]);
    }
    return payload.windows[range];
  }, [dataSource, liveEvents, range]);

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between p-5">
      <div className="space-y-8">
        <div>
          <h1 className="font-serif text-2xl font-medium tracking-tight">MirrorLoop</h1>
          <p className="mt-0.5 text-[11px]" style={{ color: "var(--text-muted)" }}>
            Quiet pattern intelligence
          </p>
        </div>

        <nav className="space-y-1">
          {NAV_ITEMS.map(({ key, label, icon: Icon }) => {
            const active = tab === key;
            return (
              <button
                key={key}
                type="button"
                onClick={() => {
                  setTab(key);
                  setMobileNavOpen(false);
                }}
                className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-left text-[13px] font-medium transition"
                style={{
                  backgroundColor: active ? "var(--bg-subtle)" : "transparent",
                  color: active ? "var(--text-primary)" : "var(--text-muted)",
                  borderLeft: active ? "2px solid var(--accent-terracotta)" : "2px solid transparent",
                }}
              >
                <Icon size={15} style={{ color: active ? "var(--accent-terracotta)" : undefined }} />
                {label}
              </button>
            );
          })}
        </nav>
      </div>

      <div
        className="space-y-2 rounded-xl border p-3.5 text-[11px]"
        style={{
          borderColor: "var(--border-hairline)",
          backgroundColor: "var(--bg-subtle)",
          color: "var(--text-muted)",
        }}
      >
        <div className="flex items-center gap-2 font-medium" style={{ color: "var(--accent-sage)" }}>
          <span
            className="h-2 w-2 rounded-full"
            style={{ backgroundColor: "var(--accent-sage)" }}
          />
          Strict no-URL privacy
        </div>
        <p className="leading-relaxed">
          32/32 red-team checks passing. Zero raw URLs or titles stored.
        </p>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen">
      {/* Desktop Left Sidebar */}
      <aside
        className="hidden w-60 shrink-0 border-r lg:block"
        style={{ borderColor: "var(--border-hairline)", backgroundColor: "var(--bg-surface)" }}
      >
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="w-64 border-r shadow-xl"
            style={{ borderColor: "var(--border-hairline)", backgroundColor: "var(--bg-surface)" }}
          >
            <div className="flex justify-end px-4 pt-4">
              <button type="button" onClick={() => setMobileNavOpen(false)} aria-label="Close menu">
                <X size={18} />
              </button>
            </div>
            {sidebarContent}
          </div>
          <button
            type="button"
            className="flex-1 bg-black/40"
            onClick={() => setMobileNavOpen(false)}
            aria-label="Close backdrop"
          />
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Sticky Command Top Bar */}
        <header
          className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b px-6 py-3.5 backdrop-blur-md"
          style={{
            borderColor: "var(--border-hairline)",
            backgroundColor: "color-mix(in srgb, var(--bg-canvas) 88%, transparent)",
          }}
        >
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="rounded-lg border p-1.5 lg:hidden"
              style={{ borderColor: "var(--border-hairline)" }}
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open menu"
            >
              <Menu size={16} />
            </button>

            <div
              className="inline-flex rounded-full border p-0.5 text-[11px]"
              style={{ borderColor: "var(--border-hairline)", backgroundColor: "var(--bg-surface)" }}
            >
              {(["demo", "live"] as DataSourceMode[]).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => void switchDataSource(mode)}
                  className="rounded-full px-3 py-1 font-medium transition"
                  style={{
                    backgroundColor: dataSource === mode ? "var(--bg-subtle)" : "transparent",
                    color:
                      dataSource === mode
                        ? mode === "live"
                          ? "var(--accent-sage)"
                          : "var(--text-primary)"
                        : "var(--text-muted)",
                  }}
                >
                  {mode === "demo" ? "Demo" : "Live API"}
                </button>
              ))}
            </div>

            {dataSource === "live" && liveStatus && (
              <span className="hidden font-mono text-[11px] sm:inline" style={{ color: "var(--text-muted)" }}>
                {liveStatus}
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            {dataSource === "live" && (
              <button
                type="button"
                onClick={() => void switchDataSource("live")}
                className="rounded-lg border p-1.5"
                style={{
                  borderColor: "var(--border-hairline)",
                  backgroundColor: "var(--bg-surface)",
                  color: "var(--text-muted)",
                }}
                title="Refresh live data"
              >
                <RefreshCw size={14} className={loadingLive ? "animate-spin" : ""} />
              </button>
            )}

            <div
              className="inline-flex rounded-lg border p-0.5"
              style={{ borderColor: "var(--border-hairline)", backgroundColor: "var(--bg-surface)" }}
            >
              {(["7d", "30d", "90d"] as WindowKey[]).map((key) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setRange(key)}
                  className="rounded-md px-2.5 py-1 font-mono text-[11px] font-medium transition"
                  style={{
                    backgroundColor: range === key ? "var(--bg-subtle)" : "transparent",
                    color: range === key ? "var(--text-primary)" : "var(--text-muted)",
                  }}
                >
                  {key}
                </button>
              ))}
            </div>

            <div
              className="inline-flex rounded-lg border p-0.5"
              style={{ borderColor: "var(--border-hairline)", backgroundColor: "var(--bg-surface)" }}
            >
              {(["gentle", "data"] as ToneMode[]).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => setTone(mode)}
                  className="rounded-md px-2.5 py-1 text-[11px] font-medium transition"
                  style={{
                    backgroundColor: tone === mode ? "var(--accent-sage-soft)" : "transparent",
                    color: tone === mode ? "var(--accent-sage)" : "var(--text-muted)",
                  }}
                >
                  {mode === "gentle" ? "Gentle" : "Data"}
                </button>
              ))}
            </div>

            <div className="relative">
              <button
                type="button"
                onClick={() => setShowKeyPopover((prev) => !prev)}
                className="rounded-lg border p-1.5"
                style={{
                  borderColor: "var(--border-hairline)",
                  backgroundColor: "var(--bg-surface)",
                  color: apiKey ? "var(--accent-sage)" : "var(--text-muted)",
                }}
                title="Optional X-API-Key"
              >
                <KeyRound size={14} />
              </button>
              {showKeyPopover && (
                <div
                  className="editorial-card absolute right-0 top-10 z-40 w-64 space-y-2 p-3 shadow-lg"
                >
                  <label className="block font-mono text-[10px] uppercase" style={{ color: "var(--text-muted)" }}>
                    X-API-Key (optional)
                  </label>
                  <input
                    type="password"
                    value={apiKey}
                    onChange={(e) => setApiKey(e.target.value)}
                    placeholder="Leave blank for local dev"
                    className="w-full rounded-lg border px-2.5 py-1.5 font-mono text-[11px] focus:outline-none"
                    style={{
                      borderColor: "var(--border-hairline)",
                      backgroundColor: "var(--bg-canvas)",
                      color: "var(--text-primary)",
                    }}
                  />
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={toggleTheme}
              className="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-[11px] font-medium"
              style={{
                borderColor: "var(--border-hairline)",
                backgroundColor: "var(--bg-surface)",
                color: "var(--text-muted)",
              }}
            >
              {isDark ? <Sun size={13} /> : <Moon size={13} />}
              {isDark ? "Paper" : "Night"}
            </button>
          </div>
        </header>

        {/* Active View */}
        <main className="mx-auto w-full max-w-6xl flex-1 px-6 py-8">
          {tab === "overview" && (
            <OverviewView
              data={data}
              dataSource={dataSource}
              tone={tone}
              thresholdIdx={thresholdIdx}
              loading={loadingLive}
            />
          )}
          {tab === "models" && (
            <ModelsView
              data={data}
              models={payload.model_comparison}
              deepMl={payload.deep_ml}
              alertBudget={payload.alert_budget_max_fp_per_day}
              thresholdIdx={thresholdIdx}
              onThresholdChange={setThresholdIdx}
              tone={tone}
            />
          )}
          {tab === "traces" && (
            <TraceViewer scenarios={payload.agent_scenarios} tone={tone} apiKey={apiKey} />
          )}
          {tab === "privacy" && (
            <PrivacyCenter demoExportPayload={payload} apiKey={apiKey} />
          )}
        </main>
      </div>
    </div>
  );
}
