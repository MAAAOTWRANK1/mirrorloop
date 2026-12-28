"use client";

import { useState } from "react";
import { Play, ShieldAlert, ShieldCheck } from "lucide-react";

export interface TraceStep {
  step_index: number;
  phase: "observe" | "plan" | "policy_check" | "tool_call" | "blocked" | "complete";
  summary: string;
  tool_name: string | null;
  allowed: boolean | null;
  reason: string | null;
  latency_ms: number;
  data: Record<string, unknown>;
}

export interface AgentTrace {
  run_id: string;
  planner_name: string;
  risk_score: number;
  risk_level: "low" | "elevated" | "high";
  nudged: boolean;
  blocked_actions: number;
  final_message: string;
  suggested_micro_action: string;
  total_latency_ms: number;
  steps: TraceStep[];
}

export interface AgentScenario {
  id: string;
  title: string;
  description: string;
  trace: AgentTrace;
}

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function phaseToken(phase: TraceStep["phase"]): { bg: string; color: string } {
  switch (phase) {
    case "blocked":
      return { bg: "var(--accent-rose-soft)", color: "var(--accent-rose)" };
    case "tool_call":
      return { bg: "var(--accent-sage-soft)", color: "var(--accent-sage)" };
    case "policy_check":
      return { bg: "var(--accent-slate-soft)", color: "var(--accent-slate)" };
    case "plan":
      return { bg: "var(--accent-terracotta-soft)", color: "var(--accent-terracotta)" };
    default:
      return { bg: "var(--bg-subtle)", color: "var(--text-muted)" };
  }
}

export function TraceViewer({
  scenarios,
  tone,
  apiKey,
}: {
  scenarios: AgentScenario[];
  tone: "gentle" | "data";
  apiKey?: string;
}) {
  const [selectedId, setSelectedId] = useState(scenarios[0]?.id ?? "");
  const [selectedStepIdx, setSelectedStepIdx] = useState<number>(0);
  const [liveTrace, setLiveTrace] = useState<AgentTrace | null>(null);
  const [running, setRunning] = useState(false);
  const [statusNote, setStatusNote] = useState<string | null>(null);

  const selected = scenarios.find((s) => s.id === selectedId) ?? scenarios[0];
  const activeTrace = liveTrace ?? selected?.trace;

  async function runLiveTest() {
    setRunning(true);
    setStatusNote(null);
    try {
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (apiKey?.trim()) {
        headers["X-API-Key"] = apiKey.trim();
      }
      const res = await fetch(`${API_URL}/api/v1/agent/run`, {
        method: "POST",
        headers,
        body: JSON.stringify({
          hour_local: 23,
          recent_switches_10m: 9,
          recent_incognito_flag: true,
          mood_tap: "lonely",
          tone,
          recent_categories: ["browser", "social", "browser"],
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const trace = (await res.json()) as AgentTrace;
      setLiveTrace(trace);
      setSelectedStepIdx(0);
      setStatusNote(`Live trace executed (${trace.total_latency_ms} ms)`);
    } catch {
      setStatusNote("API offline — showing pre-computed real snapshot.");
      setLiveTrace(null);
    } finally {
      setRunning(false);
    }
  }

  if (!activeTrace) return null;

  const activeStep = activeTrace.steps[selectedStepIdx] ?? activeTrace.steps[0];
  const maxStepMs = Math.max(...activeTrace.steps.map((s) => s.latency_ms), 0.05);
  const riskStep = activeTrace.steps.find(
    (s) => s.phase === "tool_call" && s.tool_name === "score_risk_window",
  );
  const attributions = Array.isArray(riskStep?.data?.top_attributions)
    ? (riskStep.data.top_attributions as Array<{ feature: string; contribution: number }>)
    : [];
  const modelSource =
    typeof riskStep?.data?.model_source === "string" ? riskStep.data.model_source : null;

  return (
    <div className="view-enter space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="space-y-1">
          <h2 className="font-serif text-3xl font-normal tracking-tight">
            Agent Harness <span className="italic">Trace Inspector</span>
          </h2>
          <p className="text-sm" style={{ color: "var(--text-muted)" }}>
            Inspect every bounded execution step, policy decision, and SHAP-lite ML attribution.
          </p>
        </div>
        <button
          type="button"
          onClick={runLiveTest}
          disabled={running}
          className="inline-flex items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-medium transition disabled:opacity-50"
          style={{
            borderColor: "var(--accent-sage)",
            backgroundColor: "var(--accent-sage-soft)",
            color: "var(--accent-sage)",
          }}
        >
          <Play size={13} />
          {running ? "Running…" : "Run Live Scenario"}
        </button>
      </div>

      {/* 3-Pane Split Inspector (Scenarios | Timeline | JSON Payload) */}
      <div className="grid gap-4 xl:grid-cols-12">
        {/* Left Pane: Scenario Picker */}
        <aside className="editorial-card space-y-2 p-4 xl:col-span-3">
          <p className="px-1 font-mono text-[10px] uppercase tracking-wider" style={{ color: "var(--text-muted)" }}>
            Scenarios ({scenarios.length})
          </p>
          {scenarios.map((sc) => {
            const active = !liveTrace && sc.id === selectedId;
            const isBlocked = sc.trace.blocked_actions > 0;
            return (
              <button
                key={sc.id}
                type="button"
                onClick={() => {
                  setLiveTrace(null);
                  setStatusNote(null);
                  setSelectedId(sc.id);
                  setSelectedStepIdx(0);
                }}
                className="w-full rounded-xl border p-3 text-left transition"
                style={{
                  borderColor: active ? "var(--accent-terracotta)" : "var(--border-hairline)",
                  backgroundColor: active ? "var(--bg-subtle)" : "transparent",
                }}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold">{sc.title}</span>
                  {isBlocked ? (
                    <ShieldAlert size={13} style={{ color: "var(--accent-rose)" }} />
                  ) : (
                    <ShieldCheck
                      size={13}
                      style={{
                        color: sc.trace.nudged ? "var(--accent-terracotta)" : "var(--accent-sage)",
                      }}
                    />
                  )}
                </div>
                <p className="mt-1 text-[11px] leading-snug" style={{ color: "var(--text-muted)" }}>
                  {sc.description}
                </p>
                <p className="tabular mt-1.5 font-mono text-[10px]" style={{ color: "var(--text-muted)" }}>
                  {sc.trace.steps.length} steps · {sc.trace.total_latency_ms}ms
                </p>
              </button>
            );
          })}
          {statusNote && (
            <p className="px-1 pt-1 font-mono text-[11px]" style={{ color: "var(--accent-sage)" }}>
              {statusNote}
            </p>
          )}
        </aside>

        {/* Middle Pane: Execution Timeline */}
        <section className="editorial-card space-y-4 p-5 xl:col-span-5">
          <div className="border-b pb-3" style={{ borderColor: "var(--border-hairline)" }}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-serif text-lg font-medium">
                {liveTrace ? "Live Execution" : selected?.title}
              </h3>
              {modelSource && (
                <span
                  className="rounded-full px-2.5 py-0.5 font-mono text-[10px]"
                  style={{
                    backgroundColor: "var(--accent-sage-soft)",
                    color: "var(--accent-sage)",
                  }}
                >
                  {modelSource}
                </span>
              )}
            </div>
            <p className="tabular mt-1 font-mono text-[11px]" style={{ color: "var(--text-muted)" }}>
              risk={activeTrace.risk_score.toFixed(2)} ({activeTrace.risk_level}) · blocked=
              {activeTrace.blocked_actions} · {activeTrace.total_latency_ms}ms
            </p>
          </div>

          <div
            className="rounded-xl border p-3.5"
            style={{
              borderColor: "var(--border-hairline)",
              backgroundColor: "var(--bg-subtle)",
            }}
          >
            <p className={`text-sm leading-relaxed ${tone === "gentle" ? "font-serif italic" : "font-mono text-xs"}`}>
              “{activeTrace.final_message}”
            </p>
            <p className="mt-1.5 text-[11px]" style={{ color: "var(--text-muted)" }}>
              {activeTrace.suggested_micro_action}
            </p>
          </div>

          <ol className="relative space-y-1.5 pl-4">
            <span
              className="absolute bottom-3 left-[7px] top-3 w-px"
              style={{ backgroundColor: "var(--border-hairline)" }}
              aria-hidden="true"
            />
            {activeTrace.steps.map((step) => {
              const badge = phaseToken(step.phase);
              const isSelected = step.step_index === selectedStepIdx;
              const barPct = Math.max(4, Math.min(100, (step.latency_ms / maxStepMs) * 100));
              return (
                <li key={step.step_index} className="relative">
                  <span
                    className="absolute -left-[13px] top-3.5 h-2.5 w-2.5 rounded-full border-2"
                    style={{
                      backgroundColor: badge.color,
                      borderColor: "var(--bg-surface)",
                    }}
                    aria-hidden="true"
                  />
                  <button
                    type="button"
                    onClick={() => setSelectedStepIdx(step.step_index)}
                    className="w-full rounded-xl border px-3 py-2.5 text-left transition"
                    style={{
                      borderColor: isSelected ? "var(--accent-slate)" : "var(--border-hairline)",
                      backgroundColor: isSelected ? "var(--bg-subtle)" : "transparent",
                    }}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span
                          className="rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase"
                          style={{ backgroundColor: badge.bg, color: badge.color }}
                        >
                          {step.phase}
                        </span>
                        {step.tool_name && (
                          <code className="font-mono text-[11px]" style={{ color: "var(--text-primary)" }}>
                            {step.tool_name}
                          </code>
                        )}
                      </div>
                      <span className="tabular font-mono text-[10px]" style={{ color: "var(--text-muted)" }}>
                        {step.latency_ms.toFixed(2)}ms
                      </span>
                    </div>
                    <p className="mt-1 truncate text-[11px]" style={{ color: "var(--text-muted)" }}>
                      {step.summary}
                    </p>
                    <div className="mt-2 h-1 w-full rounded-full" style={{ backgroundColor: "var(--border-hairline)" }}>
                      <div
                        className="h-1 rounded-full"
                        style={{ width: `${barPct}%`, backgroundColor: badge.color }}
                      />
                    </div>
                  </button>
                </li>
              );
            })}
          </ol>
        </section>

        {/* Right Pane: Step Payload JSON Inspector */}
        <section className="editorial-card flex flex-col space-y-4 p-5 xl:col-span-4">
          <div className="border-b pb-3" style={{ borderColor: "var(--border-hairline)" }}>
            <p className="font-mono text-[10px] uppercase tracking-wider" style={{ color: "var(--text-muted)" }}>
              Step Inspector · #{activeStep.step_index}
            </p>
            <h3 className="mt-1 font-mono text-sm font-semibold">
              {activeStep.phase}
              {activeStep.tool_name ? ` → ${activeStep.tool_name}` : ""}
            </h3>
          </div>

          {attributions.length > 0 && (
            <div className="space-y-1.5">
              <p className="font-mono text-[10px] uppercase tracking-wider" style={{ color: "var(--text-muted)" }}>
                Top ML Drivers (SHAP-lite)
              </p>
              <div className="flex flex-wrap gap-1.5">
                {attributions.map((attr) => (
                  <span
                    key={attr.feature}
                    className="tabular rounded-md border px-2 py-1 font-mono text-[10px]"
                    style={{
                      borderColor: "var(--border-hairline)",
                      backgroundColor: "var(--bg-subtle)",
                    }}
                  >
                    {attr.feature}: {attr.contribution >= 0 ? "+" : ""}
                    {attr.contribution.toFixed(3)}
                  </span>
                ))}
              </div>
            </div>
          )}

          <pre
            className="flex-1 overflow-auto rounded-xl border p-3.5 font-mono text-[11px] leading-relaxed"
            style={{
              borderColor: "var(--border-hairline)",
              backgroundColor: "var(--bg-canvas)",
              color: "var(--text-primary)",
            }}
          >
            {JSON.stringify(activeStep, null, 2)}
          </pre>
        </section>
      </div>
    </div>
  );
}
