# ADR-003: Bounded AI Agent Harness & Policy Gate

- **Status:** Accepted
- **Context:** Letting an LLM planner freely invoke tools or forward raw state risks prompt-injection exfiltration, infinite loops, and alert spam.
- **Decision:** Wrap every planner (`DeterministicRulePlanner` default or `OptionalOpenAICompatPlanner`) inside `AgentHarness`:
  1. **Strict allowlist** (`score_risk_window`, `get_recent_pattern`, `send_calm_nudge`, `suggest_small_win`).
  2. **Pre-state & pre-tool privacy scan** rejecting forbidden keys (`url`, `title`, `domain`, etc.).
  3. **Budget guardrails:** `max_steps=6`, `max_tool_calls=4`, `max_alerts_per_day=4`, `cooldown_minutes=45`.
  4. **Full millisecond trace log** persisted to SQLite WAL and verified against 5 adversarial checks in `replay_eval.py`.
