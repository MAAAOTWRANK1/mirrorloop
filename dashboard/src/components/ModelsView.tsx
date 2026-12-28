"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { WindowData } from "@/lib/aggregateLiveEvents";

export interface ModelRow {
  model: string;
  pr_auc: number;
  roc_auc: number;
  f1: number;
  budget_precision: number;
  budget_fp_day: number;
  budget_threshold: number;
  notes: string;
}

export interface DeepMlReport {
  brier_score: number;
  baseline_brier: number;
  drift_alerts: number;
  reliability_curve: Array<{ bin: string; count: number; mean_pred: number; obs_rate: number }>;
  feature_drift: Array<{ feature: string; psi: number; status: string }>;
  permutation_importance: Array<{ feature: string; pr_auc_drop: number }>;
}

export function ModelsView({
  data,
  models,
  deepMl,
  alertBudget,
  thresholdIdx,
  onThresholdChange,
  tone,
}: {
  data: WindowData;
  models: ModelRow[];
  deepMl: DeepMlReport | null;
  alertBudget: number;
  thresholdIdx: number;
  onThresholdChange: (idx: number) => void;
  tone: "gentle" | "data";
}) {
  const point = data.threshold_curve[thresholdIdx] ?? data.threshold_curve[0];

  const tooltipStyle = {
    backgroundColor: "var(--bg-surface)",
    border: "1px solid var(--border-hairline)",
    borderRadius: "10px",
    color: "var(--text-primary)",
    fontSize: "12px",
    fontFamily: "JetBrains Mono, ui-monospace, monospace",
  };

  return (
    <div className="view-enter space-y-6">
      <div className="space-y-1.5">
        <h2 className="font-serif text-3xl font-normal tracking-tight">
          Models, Calibration &amp; <span className="italic">Drift</span>
        </h2>
        <p className="text-sm" style={{ color: "var(--text-muted)" }}>
          Chronological held-out test metrics forecasting <code>next_event_risk_window</code> — zero
          random-split leakage.
        </p>
      </div>

      {/* Alert Threshold Simulator + Recharts Precision/Recall Curve */}
      <section className="editorial-card p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h3 className="font-serif text-xl font-medium">Alert Threshold Trade-off</h3>
            <p
              className={`mt-1 text-xs ${tone === "data" ? "tabular font-mono" : ""}`}
              style={{ color: "var(--text-muted)" }}
            >
              {tone === "gentle"
                ? point.false_alarms_per_day <= 2.0
                  ? `At ${point.threshold.toFixed(2)}, you catch ${Math.round(point.recall * 100)}% of tough windows while staying calm at ${point.false_alarms_per_day.toFixed(1)} nudges/day.`
                  : `At ${point.threshold.toFixed(2)}, alerts feel noisy (${point.false_alarms_per_day.toFixed(1)} false alarms/day). Raising it protects your focus.`
                : `threshold=${point.threshold.toFixed(2)} · recall=${point.recall.toFixed(3)} · precision=${point.precision.toFixed(3)} · fp_day=${point.false_alarms_per_day.toFixed(2)}`}
            </p>
          </div>
          <span
            className="tabular rounded-full border px-3 py-1 font-mono text-xs font-semibold"
            style={{
              borderColor: "var(--border-hairline)",
              backgroundColor: "var(--bg-subtle)",
              color: "var(--accent-terracotta)",
            }}
          >
            θ = {point.threshold.toFixed(2)}
          </span>
        </div>

        <input
          type="range"
          min={0}
          max={data.threshold_curve.length - 1}
          step={1}
          value={thresholdIdx}
          onChange={(e) => onThresholdChange(Number(e.target.value))}
          className="editorial-range mt-5 w-full"
          aria-label="Alert threshold slider"
        />
        <div className="mt-1.5 flex justify-between font-mono text-[10px]" style={{ color: "var(--text-muted)" }}>
          <span>0.30 (Sensitive)</span>
          <span>0.60 (Balanced)</span>
          <span>0.90 (Quiet)</span>
        </div>

        <div className="mt-5 h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data.threshold_curve} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-hairline)" vertical={false} />
              <XAxis
                dataKey="threshold"
                tick={{ fill: "var(--text-muted)", fontSize: 11, fontFamily: "JetBrains Mono, ui-monospace, monospace" }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                domain={[0, 1]}
                tick={{ fill: "var(--text-muted)", fontSize: 11, fontFamily: "JetBrains Mono, ui-monospace, monospace" }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip contentStyle={tooltipStyle} />
              <ReferenceLine x={point.threshold} stroke="var(--accent-terracotta)" strokeDasharray="4 4" />
              <Line
                type="monotone"
                dataKey="recall"
                name="Recall"
                stroke="var(--accent-sage)"
                strokeWidth={2.2}
                dot={{ r: 2.5 }}
              />
              <Line
                type="monotone"
                dataKey="precision"
                name="Precision"
                stroke="var(--accent-slate)"
                strokeWidth={2.2}
                dot={{ r: 2.5 }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>

      {/* 3-Model Comparison Table */}
      <section className="editorial-card p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-serif text-xl font-medium">Chronological Model Benchmark</h3>
          <span className="font-mono text-[11px]" style={{ color: "var(--text-muted)" }}>
            Alert budget ≤ {alertBudget.toFixed(1)} FP/day
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr
                className="border-b"
                style={{ borderColor: "var(--border-hairline)", color: "var(--text-muted)" }}
              >
                <th className="py-2.5 pr-4 font-medium">Model</th>
                <th className="py-2.5 pr-4 font-medium">PR-AUC</th>
                <th className="py-2.5 pr-4 font-medium">ROC-AUC</th>
                <th className="py-2.5 pr-4 font-medium">Best F1</th>
                <th className="py-2.5 pr-4 font-medium">Prec @ Budget</th>
                <th className="py-2.5 pr-4 font-medium">FP / day</th>
                <th className="py-2.5 font-medium">Notes</th>
              </tr>
            </thead>
            <tbody className="tabular font-mono">
              {models.map((row) => (
                <tr
                  key={row.model}
                  className="border-b last:border-b-0"
                  style={{ borderColor: "var(--border-hairline)" }}
                >
                  <td className="py-3 pr-4 font-sans font-medium">{row.model}</td>
                  <td className="py-3 pr-4">{row.pr_auc.toFixed(4)}</td>
                  <td className="py-3 pr-4" style={{ color: "var(--accent-sage)" }}>
                    {row.roc_auc.toFixed(4)}
                  </td>
                  <td className="py-3 pr-4">{row.f1.toFixed(4)}</td>
                  <td className="py-3 pr-4" style={{ color: "var(--accent-terracotta)" }}>
                    {row.budget_precision.toFixed(4)}
                  </td>
                  <td className="py-3 pr-4">{row.budget_fp_day.toFixed(2)}</td>
                  <td className="py-3 font-sans" style={{ color: "var(--text-muted)" }}>
                    {row.notes}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Deep ML Diagnostics (Real Brier, Permutation Importance, PSI Drift) */}
      {deepMl && (
        <section className="grid gap-4 lg:grid-cols-2">
          <div className="editorial-card p-6">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="font-serif text-xl font-medium">Permutation Importance</h3>
                <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                  Mean held-out PR-AUC drop when each feature is shuffled
                </p>
              </div>
              <span className="tabular font-mono text-[11px]" style={{ color: "var(--accent-sage)" }}>
                Brier {deepMl.brier_score.toFixed(4)} vs {deepMl.baseline_brier.toFixed(4)}
              </span>
            </div>
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={deepMl.permutation_importance}
                  layout="vertical"
                  margin={{ top: 0, right: 16, left: 24, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border-hairline)" horizontal={false} />
                  <XAxis
                    type="number"
                    tick={{ fill: "var(--text-muted)", fontSize: 10, fontFamily: "JetBrains Mono, ui-monospace, monospace" }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    type="category"
                    dataKey="feature"
                    width={120}
                    tick={{ fill: "var(--text-muted)", fontSize: 10, fontFamily: "JetBrains Mono, ui-monospace, monospace" }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Bar dataKey="pr_auc_drop" name="PR-AUC drop" fill="var(--accent-slate)" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="editorial-card p-6">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="font-serif text-xl font-medium">Feature Drift (PSI)</h3>
                <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                  Train vs. chronological test distribution stability
                </p>
              </div>
              <span
                className="rounded-full px-2.5 py-0.5 font-mono text-[10px] font-semibold"
                style={{
                  backgroundColor:
                    deepMl.drift_alerts === 0 ? "var(--accent-sage-soft)" : "var(--accent-rose-soft)",
                  color: deepMl.drift_alerts === 0 ? "var(--accent-sage)" : "var(--accent-rose)",
                }}
              >
                {deepMl.drift_alerts} drift alerts
              </span>
            </div>
            <div className="space-y-2.5 max-h-56 overflow-y-auto pr-1">
              {deepMl.feature_drift.slice(0, 8).map((row) => {
                const isStable = row.status === "stable";
                const col = isStable
                  ? "var(--accent-sage)"
                  : row.status === "moderate_shift"
                    ? "var(--accent-terracotta)"
                    : "var(--accent-rose)";
                return (
                  <div
                    key={row.feature}
                    className="flex items-center justify-between rounded-lg border px-3 py-2 text-xs"
                    style={{ borderColor: "var(--border-hairline)" }}
                  >
                    <span className="font-mono text-[11px]">{row.feature}</span>
                    <div className="flex items-center gap-2 font-mono text-[11px] tabular">
                      <span style={{ color: "var(--text-muted)" }}>{row.psi.toFixed(4)}</span>
                      <span style={{ color: col }}>{row.status}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
