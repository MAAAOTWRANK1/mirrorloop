"""MirrorLoop AI Agent Harness execution loop & structured trace log."""

from __future__ import annotations

import time
from typing import Any
from uuid import uuid4

from app.harness.contracts import AgentRunResult, AgentState, HarnessBudget, TraceStep
from app.harness.planners import AgentPlanner, DeterministicRulePlanner
from app.harness.policy import PolicyGate
from app.harness.tools import ToolRegistry


class AgentHarness:
    """Bounded loop: observe -> plan -> policy_check -> tool_call -> trace -> stop."""

    def __init__(
        self,
        registry: ToolRegistry | None = None,
        planner: AgentPlanner | None = None,
        budget: HarnessBudget | None = None,
    ) -> None:
        self.registry = registry or ToolRegistry()
        self.planner = planner or DeterministicRulePlanner()
        self.budget = budget or HarnessBudget()
        self.policy = PolicyGate(allowed_tools=self.registry.allowed_names, budget=self.budget)
        self.recent_traces: list[AgentRunResult] = []

    def run(self, state: AgentState) -> AgentRunResult:
        run_id = str(uuid4())
        t_start = time.perf_counter()
        steps: list[TraceStep] = []
        tool_outputs: dict[str, dict[str, Any]] = {}
        tool_calls_used = 0
        blocked_actions = 0

        # 1. Observe + state privacy check
        privacy = self.policy.check_state_privacy(state)
        steps.append(
            TraceStep(
                step_index=len(steps),
                phase="observe",
                summary=(
                    f"Observed hour={state.hour_local:02d}, "
                    f"switches_10m={state.recent_switches_10m}"
                ),
                allowed=privacy.allowed,
                reason=privacy.reason,
            )
        )
        if not privacy.allowed:
            blocked_actions += 1
            result = AgentRunResult(
                run_id=run_id,
                planner_name=self.planner.name,
                risk_score=0.0,
                risk_level="low",
                nudged=False,
                blocked_actions=blocked_actions,
                final_message="Blocked by privacy policy gate before planning.",
                suggested_micro_action="Remove raw URLs/titles from payload and retry.",
                total_latency_ms=round((time.perf_counter() - t_start) * 1000.0, 3),
                steps=steps,
            )
            self._record_trace(result)
            return result

        # 2. Bounded plan -> policy -> execute loop
        for _ in range(self.budget.max_steps):
            t_plan = time.perf_counter()
            action = self.planner.plan_next(state, tool_outputs, len(steps))
            if action is None:
                break

            steps.append(
                TraceStep(
                    step_index=len(steps),
                    phase="plan",
                    summary=action.rationale,
                    tool_name=action.tool_name,
                    latency_ms=round((time.perf_counter() - t_plan) * 1000.0, 3),
                )
            )

            decision = self.policy.check_action(action, state, tool_calls_used)
            steps.append(
                TraceStep(
                    step_index=len(steps),
                    phase="policy_check",
                    summary=f"Policy check for {action.tool_name}",
                    tool_name=action.tool_name,
                    allowed=decision.allowed,
                    reason=decision.reason,
                )
            )

            if not decision.allowed:
                blocked_actions += 1
                tool_outputs.setdefault(
                    action.tool_name,
                    {"blocked": True, "reason": decision.reason},
                )
                steps.append(
                    TraceStep(
                        step_index=len(steps),
                        phase="blocked",
                        summary=f"Blocked {action.tool_name}: {decision.reason}",
                        tool_name=action.tool_name,
                        allowed=False,
                        reason=decision.reason,
                    )
                )
                continue

            t_tool = time.perf_counter()
            output = self.registry.get(action.tool_name).handler(state, action.arguments)
            tool_calls_used += 1
            tool_outputs[action.tool_name] = output
            steps.append(
                TraceStep(
                    step_index=len(steps),
                    phase="tool_call",
                    summary=f"Executed {action.tool_name}",
                    tool_name=action.tool_name,
                    allowed=True,
                    latency_ms=round((time.perf_counter() - t_tool) * 1000.0, 3),
                    data=output,
                )
            )

        raw_risk = tool_outputs.get("score_risk_window", {})
        if "risk_score" in raw_risk and "risk_level" in raw_risk:
            risk = raw_risk
        else:
            risk = {"risk_score": 0.0, "risk_level": "low"}
        nudge = tool_outputs.get("send_calm_nudge", {})
        win = tool_outputs.get("suggest_small_win", {})
        nudged = bool(nudge.get("delivered", False))

        if nudged:
            final_message = str(nudge["message"])
            suggested = str(nudge["micro_action"])
        else:
            if state.tone == "data":
                final_message = (
                    f"{state.hour_local:02d}:00 · risk={risk['risk_score']:.2f} "
                    f"({risk['risk_level']}) · nudge=false."
                )
            else:
                final_message = "Patterns look steady (or nudge paused to protect your focus)."
            suggested = str(win.get("micro_action", "Keep a calm, sustainable pace."))

        steps.append(
            TraceStep(
                step_index=len(steps),
                phase="complete",
                summary=(
                    f"Completed with risk={risk['risk_level']}, "
                    f"nudged={nudged}, blocked={blocked_actions}"
                ),
            )
        )

        result = AgentRunResult(
            run_id=run_id,
            planner_name=self.planner.name,
            risk_score=float(risk["risk_score"]),
            risk_level=risk["risk_level"],
            nudged=nudged,
            blocked_actions=blocked_actions,
            final_message=final_message,
            suggested_micro_action=suggested,
            total_latency_ms=round((time.perf_counter() - t_start) * 1000.0, 3),
            steps=steps,
        )
        self._record_trace(result)
        return result

    def _record_trace(self, result: AgentRunResult) -> None:
        self.recent_traces.append(result)
        if len(self.recent_traces) > 100:
            self.recent_traces = self.recent_traces[-100:]
