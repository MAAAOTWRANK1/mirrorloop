# MirrorLoop Design System (v2 — Warm Editorial)

**Aesthetic:** Warm Editorial inspired by **Arc & Notion** — calm paper light, soft warm obsidian night (**default on first load**), editorial serif headlines paired with crisp sans UI and tabular monospace data. Zero generic dark-blue neon clones, zero punishment red.

---

## 1. Color Tokens

| Token | Soft Night *(Default)* | Warm Paper *(Light)* | Semantic Purpose |
| :--- | :--- | :--- | :--- |
| `--bg-canvas` | `#141311` | `#F7F4EE` | App / page canvas |
| `--bg-surface` | `#1C1A17` | `#FFFDF9` | Primary cards, sidebar, modals |
| `--bg-subtle` | `#25221E` | `#F0EBE1` | Hover rows, active pills, inset code blocks |
| `--border-hairline` | `#2F2B25` | `#E4DDD0` | Subtle 1px dividers and card strokes |
| `--text-primary` | `#EFECE6` | `#1F1C18` | Headlines, KPI numbers, active labels |
| `--text-muted` | `#9C9386` | `#6E665C` | Metadata, helper text, axis labels |
| `--accent-sage` | `#74B894` | `#3D7A5A` | Focus, steady windows, safe tool executions |
| `--accent-terracotta` | `#E5986B` | `#C86D3B` | Elevated risk, mild drift, warning alerts |
| `--accent-rose` | `#E07C8A` | `#B84758` | High risk window, Policy Gate blocks |
| `--accent-slate` | `#8CA8C4` | `#4A6580` | ML checks, policy inspection, secondary chart series |

## 2. Typography Pairing
- **Display / Editorial Headlines:** `Newsreader` (fallback: `Georgia, serif`)
- **UI Sans:** `Inter` (system sans fallback)
- **Metrics, Timestamps & Traces:** `JetBrains Mono` with `font-variant-numeric: tabular-nums`

## 3. Surfaces
1. **Next.js Dashboard:** Persistent left sidebar + sticky command top bar + 4 focused views (**Overview**, **Models & Calibration**, **Trace Inspector** split-pane, **Privacy Center**). Uses `recharts` + `lucide-react` + `localStorage` theme persistence.
2. **Android Companion (`android_app/`):** Soft Night default + Paper toggle, editorial serif greeting & Calm Mirror quote card (italic serif in *Gentle*, crisp mono in *Data*), 24-hour tonal timeline, 1-tap mood pills, 1-Small-Win card, and recovery sheet.
3. **Chrome Extension Popup (`extension/`):** Matching Soft Night / Warm Paper tokens, serif `MirrorLoop` wordmark, crisp monospace counters, sage/terracotta/rose risk pill, and collapsible `X-API-Key` config row.
