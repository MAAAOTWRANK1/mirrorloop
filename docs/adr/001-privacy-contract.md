# ADR-001: Privacy-First Telemetry Contract (Zero Raw URLs)

- **Status:** Accepted
- **Context:** MirrorLoop observes sensitive habits (late-night browsing, incognito sessions, emotional moods). Sending raw URLs, page titles, or package names to a server creates severe privacy risk and destroys user trust.
- **Decision:**
  1. Map raw Android package names (`PackageCategoryMapper`) and browser URLs (`categorizeUrl`) strictly **on-device / in-memory** into 7 coarse categories (`coding`, `study`, `browser`, `social`, `video`, `chat`, `other`).
  2. Enforce `ConfigDict(extra="forbid")` on FastAPI request schemas (`HTTP 422`) and recursive forbidden-key blocking inside the Agent Harness `PolicyGate`.
  3. Default every public demo to synthetic telemetry (`ml/generate_synthetic.py`).
- **Consequences:** Slightly coarser behavioral features, dramatically higher trust, clean portfolio demoability, and zero accidental PII/URL leakage.
