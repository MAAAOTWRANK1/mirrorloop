# MirrorLoop

**Privacy-First Behavioral Pattern, Burnout Intelligence & AI Agent Harness Platform**

[![Live Demo](https://img.shields.io/badge/Live_Demo-mirrorloop--dashboard.vercel.app-74B894?style=flat-square)](https://mirrorloop-dashboard.vercel.app)
[![CI](https://github.com/MAAAOTWRANK1/mirrorloop/actions/workflows/ci.yml/badge.svg)](https://github.com/MAAAOTWRANK1/mirrorloop/actions/workflows/ci.yml)

MirrorLoop spots procrastination, compulsive-browsing, and burnout risk windows from passive behavioral signals—responding with a calm, toggleable mirror (`Gentle Friend` ↔ `Data Scientist`) instead of harsh guilt-driven blockers. **Zero raw URLs, page titles, or package names ever leave your device.**

## System Architecture

```mermaid
flowchart LR
    AND["Android App (Flutter)<br/>UsageStats + 1-Tap Mood<br/>+ 1-Small-Win Cap"]
    EXT["Chrome Extension (MV3)<br/>Tab-Switch Velocity Sensor"]
    API["FastAPI + Security Middleware<br/>(extra='forbid', Rate Limit, WAL Store)"]
    HAR["AI Agent Harness<br/>(Policy Gate, Allowlist, Cooldown, Traces)"]
    ML["Causal ML Pipeline<br/>(Chronological Split + Alert Budget)"]
    WEB["Next.js Dashboard<br/>(Heatmap, Trace Viewer, Privacy Center)"]

    AND -->|"Coarse categories only"| API
    EXT -->|"Coarse categories only"| API
    API --> HAR
    ML -->|"model_v1.json + SHAP-lite"| HAR
    HAR -->|"Structured traces"| API
    API --> WEB
```

## Measured Benchmarks (Chronological Held-Out Test Set)

Target: `next_event_risk_window` (forecasting ahead — zero future leakage, `1,692` rows, `13` causal features, alert budget `≤ 2.0` false alarms/day):

| Model | PR-AUC | ROC-AUC | Best F1 | Precision @ Budget | False Alarms / Day |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `rule_baseline` | `0.2169` | `0.5913` | `0.1176` | `0.1250` | `1.63` |
| `logistic_regression_l2` *(in harness)* | `0.2246` | `0.6528` | `0.2432` | `0.1667` | `1.17` |
| `adaboost_stumps_pure_python` | `0.2362` | `0.6558` | `0.2000` | `0.3333` | `0.93` |

## Deep Verification & Scale Proof
- **32 / 32 red-team adversarial checks PASSED** across 6 attack classes (`direct_privacy_arg: 12/12`, `nested_exfiltration: 4/4`, `unregistered_tool: 6/6`, `budget_and_cooldown: 4/4`, `loop_guard: 2/2`, `state_privacy_gate: 4/4`) — `python backend/app/harness/redteam.py`
- **LLM vs. Deterministic Harness A/B Eval:** **44 / 44** injected/hallucinated unsafe actions blocked under `simulated_flaky_llm_v1` at **`0.137 ms`** p95; real local Ollama **`qwen3:1.7b`** benchmark measured **`20,654 ms`** p95 (with safe fallback, `0` unsafe actions) vs. **`1.46 ms`** p95 deterministic — proving why deterministic rules handle the hot loop (`python backend/app/harness/ab_eval.py --live-llm --model qwen3:1.7b`)
- **PostgreSQL + Alembic Migrations:** Initial schema migration at `backend/migrations/versions/0001_initial_schema.py` verified via `alembic upgrade head --sql` in `pytest`
- **Deep ML Diagnostics:** Brier score **`0.1189`** (vs. `0.1216` baseline), **`0` drift alerts** (`PSI < 0.25` across all 13 features), top permutation drivers: `hour_sin`, `hour_cos`, `is_night` (`python ml/deep_ml.py`)
- **Concurrent Load Benchmark (8 workers, 200 reqs):** **`102.1 req/s`**, **`0.0%` error rate**, `p50: 68.46 ms`, `p95: 133.28 ms`, `p99: 161.15 ms` (`backend/.venv/Scripts/python infra/loadtest/bench_api.py`)
- **Morning Phone Setup:** See [docs/phone_setup_morning.md](docs/phone_setup_morning.md) to point the Flutter app at your laptop IP with zero code edits!
- **Observability:** Prometheus scrape endpoint at `GET /metrics` (`docker-compose.yml` includes Postgres 16 + Prometheus)

## Repository Structure

```text
mirrorloop/
├── backend/       # FastAPI API, SQLite WAL + Postgres models, security middleware, AI Agent Harness, pytest
├── ml/            # Synthetic generator, causal feature pipeline, multi-model benchmark & model_v1.json
├── dashboard/     # Next.js executive dashboard (Overview, Agent Trace Viewer, Privacy Center)
├── extension/     # Chrome MV3 TypeScript sensor (zero raw URLs persisted)
├── android_app/   # Flutter Android companion (UsageStats Kotlin bridge, 1-tap mood, 1-Small-Win cap)
├── docs/          # Privacy contract, design system, ADRs, deploy guide, demo script, resume bullets
└── .github/       # CI gates across backend, ML, harness, dashboard, and extension
```

## Quick Start

```powershell
# 1. Start Backend API + Agent Harness (http://localhost:8000/docs)
cd backend
uv venv
uv pip install -e ".[dev]"
.\.venv\Scripts\uvicorn.exe app.main:app --reload

# 2. Start Executive Dashboard (http://localhost:3000)
cd ..\dashboard
npm install
npm run dev

# 3. Build Chrome Extension (load unpacked at chrome://extensions)
cd ..\extension
npm install
npm run build
```

## Documentation
- [Privacy Contract](docs/privacy_contract.md) · [Design System](docs/design_system.md)
- [ADR-001 Privacy](docs/adr/001-privacy-contract.md) · [ADR-002 Causal ML](docs/adr/002-causal-ml-and-alert-budget.md) · [ADR-003 Agent Harness](docs/adr/003-agent-harness-policy-gate.md)
- [Deploy Guide](docs/deploy_guide.md) · [90s Demo Script](docs/demo_script.md) · [Resume Bullets](docs/resume_bullets.md)
