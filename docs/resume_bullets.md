# Resume Bullets (Verified Numbers)

**MirrorLoop — Privacy-First Behavioral Pattern & AI Agent Harness Platform**
*Python (FastAPI) · TypeScript (Next.js, Chrome MV3) · Flutter (Android) · SQLite WAL / PostgreSQL · ML · Docker*

- Built **MirrorLoop**, a cross-device behavioral-analytics platform (Android `UsageStats` companion, Chrome MV3 extension, `FastAPI` backend, `Next.js` dashboard) that maps app/domain activity on-device so **zero raw URLs, page titles, or package names** leave the client.
- Engineered a bounded **AI Agent Harness** (`observe → plan → policy_check → tool_call → complete`) with strict tool allowlisting, recursive privacy-key blocking, cooldown/daily alert budgets, and structured trace persistence — passing **32/32 red-team adversarial tests** across 6 attack classes (catching a real loop-guard bug) and blocking **44/44 unsafe actions** in a flaky-LLM A/B eval at **`0.167 ms` p95 latency**.
- Built a causal temporal ML pipeline (`1,692` rows, `13` features, strict chronological split) with **Brier calibration (`0.1189` vs. `0.1216` baseline)**, **PSI drift monitoring (`0` drift alerts)**, and **permutation importance**, improving held-out **ROC-AUC from `0.5913` to `0.6558`** and boosting alert-budget precision (`≤ 2.0` FP/day) from **`0.1250` to `0.3333`** at **`0.93` false alarms/day**.
- Added **Prometheus `/metrics`**, privacy-safe structured JSON logs, SQLite WAL persistence with right-to-wipe/export endpoints, rate limiting, and CI gates across backend, ML, red-team, dashboard, and Chrome extension — sustaining **`102.1 req/s`** (`0.0%` error rate, **`133.28 ms` p95**) across 8 concurrent workers.
