"use client";

import { useState } from "react";
import { Download, Lock, Trash2 } from "lucide-react";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export function PrivacyCenter({ apiKey }: { apiKey?: string }) {
  const [status, setStatus] = useState<string | null>(null);
  const [confirmWipe, setConfirmWipe] = useState(false);

  async function handleExport() {
    setStatus(null);
    try {
      const headers: Record<string, string> = {};
      if (apiKey?.trim()) headers["X-API-Key"] = apiKey.trim();
      const res = await fetch(`${API_URL}/api/v1/account/export`, { headers });
      if (!res.ok) {
        throw new Error(res.status === 401 ? "HTTP 401 — check X-API-Key" : `HTTP ${res.status}`);
      }
      const data = await res.json();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "mirrorloop_export.json";
      link.click();
      URL.revokeObjectURL(url);
      setStatus("Exported live data JSON from API.");
    } catch (err) {
      setStatus(
        err instanceof Error ? `Export failed (${err.message}).` : "Export failed — API unreachable.",
      );
    }
  }

  async function handleWipe() {
    setStatus(null);
    try {
      const headers: Record<string, string> = {};
      if (apiKey?.trim()) headers["X-API-Key"] = apiKey.trim();
      const res = await fetch(`${API_URL}/api/v1/account/data`, {
        method: "DELETE",
        headers,
      });
      if (!res.ok) {
        throw new Error(res.status === 401 ? "HTTP 401 — check X-API-Key" : `HTTP ${res.status}`);
      }
      const body = (await res.json()) as {
        deleted_events: number;
        deleted_traces: number;
        deleted_small_wins: number;
      };
      setStatus(
        `Wiped database: ${body.deleted_events} events, ${body.deleted_traces} traces, ${body.deleted_small_wins} small wins.`,
      );
    } catch (err) {
      setStatus(
        err instanceof Error ? `Wipe failed (${err.message}).` : "Wipe failed — API unreachable.",
      );
    } finally {
      setConfirmWipe(false);
    }
  }

  return (
    <div className="view-enter space-y-6">
      <div className="space-y-1.5">
        <h2 className="font-serif text-3xl font-normal tracking-tight">
          Privacy <span className="italic">Contract</span>
        </h2>
        <p className="text-sm" style={{ color: "var(--text-muted)" }}>
          Enforced at the boundary via Pydantic <code>extra=&quot;forbid&quot;</code> and the Agent
          Harness Policy Gate — zero raw URLs ever leave your device.
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="editorial-card space-y-4 p-6">
          <div className="flex items-center gap-2">
            <Lock size={15} style={{ color: "var(--accent-sage)" }} />
            <h3 className="font-serif text-xl font-medium">Allowed vs. Rejected Fields</h3>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 text-xs">
            <div
              className="rounded-xl border p-4"
              style={{ borderColor: "var(--border-hairline)", backgroundColor: "var(--bg-subtle)" }}
            >
              <p className="font-semibold" style={{ color: "var(--accent-sage)" }}>
                Allowed (Bucketed)
              </p>
              <ul className="mt-2.5 space-y-1 font-mono text-[11px]" style={{ color: "var(--text-muted)" }}>
                <li>device_type</li>
                <li>ts_bucket (minute)</li>
                <li>app_category (7 coarse)</li>
                <li>switch_count</li>
                <li>duration_sec</li>
                <li>is_night / incognito_flag</li>
                <li>mood_tap / event_tag</li>
              </ul>
            </div>
            <div
              className="rounded-xl border p-4"
              style={{ borderColor: "var(--border-hairline)", backgroundColor: "var(--bg-subtle)" }}
            >
              <p className="font-semibold" style={{ color: "var(--accent-rose)" }}>
                Blocked (HTTP 422)
              </p>
              <ul className="mt-2.5 space-y-1 font-mono text-[11px]" style={{ color: "var(--text-muted)" }}>
                <li>url / raw_url</li>
                <li>title / page_title</li>
                <li>domain / hostname</li>
                <li>query / search_query</li>
                <li>screenshot</li>
                <li>keystroke / clipboard</li>
                <li>message_content</li>
              </ul>
            </div>
          </div>
        </div>

        <div className="editorial-card flex flex-col justify-between space-y-5 p-6">
          <div>
            <h3 className="font-serif text-xl font-medium">Your Data Controls</h3>
            <p className="mt-1.5 text-xs leading-relaxed" style={{ color: "var(--text-muted)" }}>
              Export every stored telemetry bucket, Agent Harness trace, and Small Win as clean JSON
              — or permanently erase your connected database in one click.
            </p>
          </div>

          <div className="space-y-3">
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={handleExport}
                className="inline-flex items-center gap-2 rounded-lg border px-4 py-2 text-xs font-medium transition"
                style={{
                  borderColor: "var(--accent-slate)",
                  backgroundColor: "var(--accent-slate-soft)",
                  color: "var(--accent-slate)",
                }}
              >
                <Download size={14} />
                Export JSON
              </button>

              {!confirmWipe ? (
                <button
                  type="button"
                  onClick={() => setConfirmWipe(true)}
                  className="inline-flex items-center gap-2 rounded-lg border px-4 py-2 text-xs font-medium transition"
                  style={{
                    borderColor: "var(--accent-rose)",
                    backgroundColor: "var(--accent-rose-soft)",
                    color: "var(--accent-rose)",
                  }}
                >
                  <Trash2 size={14} />
                  Delete All Data
                </button>
              ) : (
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={handleWipe}
                    className="rounded-lg px-3.5 py-2 text-xs font-semibold text-white"
                    style={{ backgroundColor: "var(--accent-rose)" }}
                  >
                    Confirm Wipe
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmWipe(false)}
                    className="rounded-lg border px-3 py-2 text-xs font-medium"
                    style={{ borderColor: "var(--border-hairline)", color: "var(--text-muted)" }}
                  >
                    Cancel
                  </button>
                </div>
              )}
            </div>

            {status && (
              <p className="font-mono text-xs" style={{ color: "var(--accent-sage)" }}>
                {status}
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
