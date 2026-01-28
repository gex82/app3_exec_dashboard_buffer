# app3_exec_dashboard_bufferlab - Implementation Plan

## Overview

Build a production-quality Flask web application for executive buffer strategy decision-making. The app provides a finance-ready dashboard with scenario analysis, segmentation logic, and policy frontier evaluation.

## Key Constraints

- **3 Tabs Only**: Decision Pack, Segments & Models, Scenarios & Frontier
- **Accenture Dark Theme**: Reuse exact CSS from app2
- **Local-First**: All data synthetic, runs fully offline
- **Port 5003**: Default http://127.0.0.1:5003
- **Planning Grain**: REGION × Month/Quarter (not site-pegged)

---

## Proposed Changes

### Project Structure

```
app3_exec_dashboard_buffer/
├── app.py                      # Flask entry point
├── requirements.txt            # Dependencies
├── README.md                   # Setup & demo walkthrough
├── data/
│   ├── synth/                  # Generated synthetic CSVs
│   └── README.md               # Data dictionary
├── scripts/
│   └── generate_synth_data.py  # Synthetic data generator
├── src/
│   └── bufferlab_exec/
│       ├── __init__.py
│       ├── config.py           # App configuration
│       ├── data_loader.py      # CSV/Polars loader
│       ├── data_contract.py    # Schema validation
│       ├── metrics.py          # Core metric calculations
│       ├── segmentation.py     # Item segmentation logic
│       ├── buffer_models.py    # Buffer recommendations
│       ├── scenario_engine.py  # Scenario comparison
│       └── policy_engine.py    # Policy frontier evaluation
└── templates/
    ├── base.html               # Accenture theme (from app2)
    ├── index.html              # Tab 1: Decision Pack
    ├── segments.html           # Tab 2: Segments & Models
    └── scenarios.html          # Tab 3: Scenarios & Frontier
```

---

### Component 1: Synthetic Data Generator

#### [NEW] [generate_synth_data.py](file:///c:/Users/ely.x.colon/OneDrive%20-%20Accenture/Desktop/app3_exec_dashboard_buffer/scripts/generate_synth_data.py)

Generates 10 CSV files with realistic data:

| File | Description |
|------|-------------|
| `capacity_demand.csv` | 6 regions × 18 months + 6 quarters, committed/expected/upside |
| `constraints.csv` | 4 scenarios: baseline, power_up, constraint_tightened, transition_shift |
| `translation_factors.csv` | Capacity to racks/subassemblies conversion |
| `item_master.csv` | ~250 items (GPU/Callan/FEN) with risk attributes |
| `lifecycle.csv` | Transition dates and LSCD for ~15% of items |
| `requirements.csv` | Derived demand-to-item quantities |
| `policies.csv` | 3 policies × 3 segments = 9 configurations |
| `pbc.csv` | Probability of build completion by region/time |
| `virtual_pricing.csv` | Premium/fee for virtual buffer options |

**Edge cases intentionally included:**
- Region with exposure > cap under aggressive policy (red status)
- LSCD violation scenario for transition items
- Power_up scenario with significant upside capture jump
- High vs low salvage rate impact on write-down

---

### Component 2: Analytics Engine

#### [NEW] [metrics.py](file:///c:/Users/ely.x.colon/OneDrive%20-%20Accenture/Desktop/app3_exec_dashboard_buffer/src/bufferlab_exec/metrics.py)

Core metrics dictionary with canonical names:
- `committed_coverage_pct`, `upside_capture_pct`
- `buffer_virtual_cost_usd`, `buffer_physical_cost_usd`, `buffer_total_cost_usd`
- `exposure_usd`, `max_exposure_usd`, `write_down_usd`
- `exposure_cap_usd`, `exposure_status` (green/yellow/red)
- `ori_flag`, `lscd_violation_flag`

#### [NEW] [segmentation.py](file:///c:/Users/ely.x.colon/OneDrive%20-%20Accenture/Desktop/app3_exec_dashboard_buffer/src/bufferlab_exec/segmentation.py)

Decision tree logic:
```
LTCR → UVR → Fungibility → Square-set critical → Segment (Low/Med/High)
```

#### [NEW] [buffer_models.py](file:///c:/Users/ely.x.colon/OneDrive%20-%20Accenture/Desktop/app3_exec_dashboard_buffer/src/bufferlab_exec/buffer_models.py)

Three models by segment:
- **Low**: Service-level safety stock (SS + ROP)
- **Medium**: SS + square-set guardrail (`max(SS_qty, guardrail_qty)`)
- **High**: Exposure-managed, commit-gated, virtual-first

#### [NEW] [scenario_engine.py](file:///c:/Users/ely.x.colon/OneDrive%20-%20Accenture/Desktop/app3_exec_dashboard_buffer/src/bufferlab_exec/scenario_engine.py)

Applies constraint deltas (power, supply, demand) per scenario.

#### [NEW] [policy_engine.py](file:///c:/Users/ely.x.colon/OneDrive%20-%20Accenture/Desktop/app3_exec_dashboard_buffer/src/bufferlab_exec/policy_engine.py)

Evaluates policy frontier (Buffer$ vs Upside vs Exposure).

---

### Component 3: Flask Application

#### [NEW] [app.py](file:///c:/Users/ely.x.colon/OneDrive%20-%20Accenture/Desktop/app3_exec_dashboard_buffer/app.py)

**Routes:**

| Route | Tab | Purpose |
|-------|-----|---------|
| `/` | Decision Pack | Finance-ready dashboard with KPIs, charts, governance |
| `/segments` | Segments & Models | Segmentation logic and buffer model explanations |
| `/scenarios` | Scenarios & Frontier | Scenario comparison and policy frontier |
| `/export/finance-pack.json` | - | Export current view as JSON |
| `/export/finance-pack.csv` | - | Export summary as CSV |
| `/export/policy-eval.csv` | - | Export policy evaluation table |
| `/export/segmentation.csv` | - | Export segmented items |

---

### Component 4: Templates (Accenture Dark Theme)

#### [NEW] [base.html](file:///c:/Users/ely.x.colon/OneDrive%20-%20Accenture/Desktop/app3_exec_dashboard_buffer/templates/base.html)

Copied from app2 with modifications:
- Logo subtitle: "Exec"
- 3 nav tabs only
- Same CSS variables, components, Chart.js defaults

#### [NEW] [index.html](file:///c:/Users/ely.x.colon/OneDrive%20-%20Accenture/Desktop/app3_exec_dashboard_buffer/templates/index.html) - Decision Pack

**Filter Bar:**
- Region (All/each)
- Time bucket toggle (Month/Quarter)
- Time range (start/end)
- Scenario selector
- Policy posture (Conservative/Balanced/Aggressive)
- Export button

**KPI Cards (4):**
1. Committed Coverage %
2. Upside Capture
3. Buffer Spend $
4. Max Exposure $

**Charts (2-3):**
1. Stacked bar: Coverage by time bucket
2. Frontier preview scatter
3. Exposure gauge/donut

**Table (1):** Loss profile (Best/Base/Worst)

**Governance Panel:** Exposure cap status, ORI, LSCD compliance, exceptions

#### [NEW] [segments.html](file:///c:/Users/ely.x.colon/OneDrive%20-%20Accenture/Desktop/app3_exec_dashboard_buffer/templates/segments.html) - Segments & Models

**Filter Bar:** Region, Category, Segment, Transition overlay toggle, Virtual/Physical toggle

**KPI Cards (4):** Low count, High count, % High value, Virtual buffer $

**Main Content:**
- Decision tree visualization (HTML stepper)
- Model-by-segment cards with equations
- Segment counts bar chart
- Buffer lever heatmap table

**Table (1):** Segmented items (top 200, paginated)

#### [NEW] [scenarios.html](file:///c:/Users/ely.x.colon/OneDrive%20-%20Accenture/Desktop/app3_exec_dashboard_buffer/templates/scenarios.html) - Scenarios & Frontier

**Filter Bar:** Region, Scenario multi-select (up to 3), Policy posture, Exposure objective toggle, Transition penalty toggle

**KPI Cards (4):** Delta Upside, Delta Buffer$, Delta Exposure, Recommended policy

**Charts (2-3):**
1. Scenario compare table + bar
2. Frontier scatter (X=Buffer$, Y=Upside, size=Exposure)
3. Exposure waterfall

**Table (1):** Policy option evaluation (top 10)

---

## Verification Plan

### Automated Tests
```bash
# Generate synthetic data
python scripts/generate_synth_data.py --out data/synth --seed 42

# Run application
python app.py

# Verify data files exist
ls data/synth/*.csv | wc -l  # Should be 10
```

### Browser Verification
1. Load http://127.0.0.1:5003
2. Verify all 3 tabs render with data
3. Test filters update charts dynamically
4. Test export buttons download files
5. Verify edge cases render:
   - Red exposure cap status
   - LSCD violation warning
   - Power_up upside capture delta

### Demo Walkthrough
1. **Red Exposure**: Select "Aggressive" policy + "constraint_tightened" scenario → exposure exceeds cap
2. **LSCD Violation**: Filter to transition items → see compliance warning
3. **Power-Up Uplift**: Compare baseline vs power_up → see upside capture jump
4. **Frontier Movement**: Toggle policies → watch Pareto frontier shift
