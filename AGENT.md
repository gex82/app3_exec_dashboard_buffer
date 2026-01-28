# BufferLab Exec - AI Agent Guide (AGENT.md)

## Purpose
This document provides context and constraints for AI agents working on the **app3_exec_dashboard_bufferlab** project. It ensures that any modifications or new features align with the executive decision-making scope, Accenture dark theme aesthetics, and local-first synthetic data architecture.

## 1. Project Identity & Scope
- **Core Value**: Executive-ready buffer strategy "Decision Pack" dashboard.
- **Key Focus**: Trade-offs between **Buffer Cost**, **Upside Capture**, and **Financial Exposure**.
- **Scope Restriction**: NEVER reference "spares" or "services". Focus remains on REGION x Month/Quarter planning.
- **Tech Stack**: Flask, Jinja2, Polars, Chart.js, Font Awesome.

## 2. Design System (Accenture Dark Theme)
All UI modifications must adhere to the design tokens in `templates/base.html`:
- **Colors**: `--bg-primary: #0D0D0D`, `--accent-purple: #A100FF`, `--bg-card: #1E1E1E`.
- **Layout**: Max 3 tabs. Use `grid-2`, `grid-4`, and standard metric cards.
- **Animations**: Use `animate-fade-in` and `animate-slide-in` for premium feel.
- **Logo**: Logo subtitle must always be "Exec".

## 3. Information Architecture (3 Tab Limit)
1. **Decision Pack (`/`)**: High-level financial summary, exposure status, and Loss Profile.
2. **Segments & Models (`/segments`)**: Explainable AI view showing segmentation logic and math.
3. **Scenarios & Frontier (`/scenarios`)**: Comparative analysis and Pareto frontier selection.

## 4. Analytics Data Contract
Maintain the canonical metric names in `src/bufferlab_exec/metrics.py`:
- `committed_coverage_pct`: Supply/Demand for committed.
- `upside_capture_pct`: Supply/Demand for upside.
- `exposure_usd`: Financial value at risk.
- `write_down_usd`: Exposure adjusted by salvage rate.
- `exposure_status`: green (<=80% cap), yellow (80-100%), red (>100%).

## 5. Synthetic Data Management
- Data is generated via `scripts/generate_synth_data.py`. 
- New features requiring data changes MUST update the generator script rather than hardcoding data.
- The app must work fully offline; no external API dependencies except CDNs for Chart.js and Font Awesome.

## 6. Logic Rules for Agents
- **Segmentation**: LTCR -> UVR -> Fungibility -> Square-set critical.
- **Transition Overlay**: If `transition_active` is true, apply exposure penalty and reducerecommended physical qty post `lscd_date`.
- **Policy Evaluation**: Always compare against the three default policy postures: Conservative, Balanced, Aggressive.

## 7. Quality Mantras
- **"Executives don't like busy"**: Keep whitespace meaningful.
- **"Explainable Math"**: If a number appears, the user should be able to see the logic in the Segments tab.
- **"Finance Ready"**: Every dashboard view should be exportable (JSON/CSV).
