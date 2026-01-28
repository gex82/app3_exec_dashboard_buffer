# Original AI Agent Prompt

You are a senior full-stack engineer. Build a local-first Flask web app called:

  app3_exec_dashboard_bufferlab

use the folder on my Desktop and scaffold the full app in that folder, similar to how app2 was structured and run. The app must be production-quality in UX and code readability. It must reuse the exact Accenture-inspired dark theme style of app2 (same CSS variables, nav patterns, card system, typography, Chart.js defaults). We will use this as a differentiator against competitors.

IMPORTANT CONSTRAINTS
- Max 3 tabs/pages in the UI (not more).
- The app must be executive-ready: not busy, not empty; MECE layout.
- Must be interactive: filters/toggles, tooltips, scenario/policy selection, and exports.
- Must run fully locally with synthetic data out of the box.
- Do NOT reference “spares/services”; out of scope.
- Planning grain is REGION x Month/Quarter (not site-pegged by default), but UI may optionally allow drill-down if a “site_id” exists in the data.
- Deliverables must align to SOW: current state diagnostic, strategy/design, operating model, cost/benefit.

========================================================
1) TECH STACK (match app2 style)
========================================================
- Flask + Jinja templates, Chart.js (CDN), Font Awesome (CDN).
- Use polars (preferred) or pandas for dataframes.
- Keep CSS in templates/base.html exactly like app2 (copy it). Use the same design tokens:
  --accent-purple, --bg-primary, --bg-card, etc.
- Use the same UI components:
  - top fixed nav
  - metric cards (4 across on desktop)
  - filter bar with select-inputs
  - grid-2 and grid-4 layouts
  - toast notifications
- App should run on port 5003 by default: http://127.0.0.1:5003

========================================================
2) INFORMATION ARCHITECTURE (3 tabs only)
========================================================
Rename BufferLab logo subtitle to: “Exec”

Nav tabs (3 max):
1) Decision Pack (route: /)
2) Segments & Models (route: /segments)
3) Scenarios & Frontier (route: /scenarios)

Each tab must have:
- a clear title + 1 subtitle line
- a filter bar (region, time bucket, scenario set/policy)
- KPI cards on top (4 cards)
- 2–3 charts max per page
- at most one detailed table per page (with pagination or “top N”)

========================================================
3) TAB REQUIREMENTS
========================================================

TAB 1: Decision Pack (Finance-ready dashboard)
Purpose: Answer “What’s the decision + trade-off + max exposure + controls?”

Top filter bar:
- Region (All / each region)
- Time bucket type toggle: Month / Quarter
- Time bucket range (start/end)
- Scenario selector (baseline/power_up/constraint_tightened/transition_shift)
- Policy posture selector (Conservative / Balanced / Aggressive)
- Button: Export “Finance Pack” (JSON + CSV)

KPI cards (4):
- Committed Coverage % (committed supplied / committed demand)
- Upside Capture (racks or capacity units captured under scenario)
- Buffer Spend $ (virtual premium + physical holding)
- Max Exposure $ (worst-case or P95 exposure, configurable)

Charts (2–3):
1) Stacked bar: Committed vs Expected vs Upside demand coverage (by time bucket)
2) Frontier preview: Buffer $ vs Upside Capture (single selected scenario) with bubble size=Exposure
3) Gauge/donut: Exposure Used vs Exposure Cap + status badge (Green/Yellow/Red)

Table (1):
- Loss profile table (Best/Base/Worst):
  - Scenario
  - Exposure$
  - SalvageRate (weighted)
  - WriteDown$
  - Notes (short)

Governance panel (compact card):
- Exposure cap: value and status
- ORI (orphan risk indicator): yes/no
- LSCD compliance: ok/violated (if transition parts exist)
- “Exceptions requiring approval”: count + list (top 5)

TAB 2: Segments & Models
Purpose: Show segmentation logic + which math applies per segment (client asked “how does it work?”).

Filter bar:
- Region
- Category (GPU IT rack / Callan/HXU / FEN)
- Segment (Low/Med/High E&O)
- Toggle: “Show Transition Overlay”
- Toggle: “Show Virtual vs Physical Recommendations”

KPI cards (4):
- # Items in Low / Medium / High (use two cards: Low, High) + “Transition-tagged items”
- % Portfolio value in High risk
- Total Virtual Buffer $ (reservations/options)
- Total Physical Buffer $ (on-hand)

Main content:
A) Segmentation decision tree visual (static SVG or HTML stepper) showing:
- LTCR → UVR → Fungibility → Square-set critical → segment assignment
B) Model-by-segment summary cards (3 cards):
- Low: service-level safety stock model
- Medium: safety stock + square-set guardrail
- High: exposure-managed, commit-gated, virtual-first; physical last
Each card includes:
- 1–2 equations (render as formatted text)
- default controls (cap, commit gate, PBC threshold)
- typical buffer lever

Charts (2):
1) Bar chart: Segment counts by category
2) Heatmap-ish table (simple): recommended buffer lever (virtual/physical) by segment x scenario

Table (1):
- “Segmented Items” table (top 200 rows with paging):
  - item_id, category, segment, lead_time_weeks, unit_cost, fungibility_score, square_set_critical, constrained_flag, transition_active
  - recommended_virtual_qty, recommended_physical_qty
  - tooltips explaining fields

TAB 3: Scenarios & Frontier
Purpose: Show scenario compare and trade-off surface, and let execs pick a policy posture.

Filters:
- Region
- Scenario set multi-select (up to 3)
- Policy posture selector (Conservative/Balanced/Aggressive)
- Exposure objective toggle: Worst-case / P95
- Toggle: include transition penalty yes/no

KPI cards (4):
- Delta Upside Capture vs baseline
- Delta Buffer $ vs baseline
- Delta Max Exposure $ vs baseline
- “Recommended policy” label (based on chosen objective)

Charts (2–3):
1) Scenario compare table + small bar chart: coverage, buffer$, exposure for scenarios A/B/C
2) Frontier scatter:
   - X=Buffer$, Y=Upside capture, bubble size=Exposure, point color=policy posture
   - Hover tooltip includes: policy, exposure, coverage, notes
3) Waterfall: exposure decomposition (inventory value, salvage offsets, penalty multipliers)

Table (1):
- “Policy Option Evaluation” table (top 10 policy candidates):
  - posture, virtual_qty_factor, physical_qty_factor, commit_gate_weeks, exposure_cap, coverage%, upside, exposure$
  - highlight recommended row

========================================================
4) ANALYTICS LOGIC (must be transparent + explainable)
========================================================

Define these core metrics (use these exact names in code; one canonical dictionary):
- committed_demand_units
- expected_demand_units
- upside_demand_units
- committed_supply_units
- upside_supply_units
- committed_coverage_pct = committed_supply_units / committed_demand_units
- upside_capture_pct = upside_supply_units / upside_demand_units
- buffer_virtual_cost_usd
- buffer_physical_cost_usd
- buffer_total_cost_usd = virtual + physical
- exposure_usd (scenario)
- max_exposure_usd (policy): worst-case max across scenarios OR P95, based on toggle
- write_down_usd (scenario): exposure_usd * (1 - salvage_rate_weighted)
- exposure_cap_usd (policy)
- exposure_status = green/yellow/red based on % of cap (<=80%, 80–100%, >100%)
- ori_flag (orphan risk indicator) – simplified: true if high-risk physical qty exists without commit gate satisfaction
- lscd_violation_flag – true if physical buffer recommended post LSCD window for transition items

Models by segment:
- Low risk: service-level safety stock (use simplified SS and ROP to produce recommended_physical_qty).
- Medium risk: same as low + minimum square-set availability guardrail:
  recommended_physical_qty = max(SS_qty, guardrail_qty)
- High risk: exposure-managed:
  recommended_virtual_qty based on upside need and scenario weight
  recommended_physical_qty is minimal and only within commit gate (time fence)
  exposure_usd computed and capped by policy.

Transition overlay:
- If transition_active and LSCD approaching, apply penalty multiplier to exposure and reduce recommended physical qty; prohibit physical after LSCD.

========================================================
5) SYNTHETIC BUT REALISTIC DATA GENERATION (REQUIRED)
========================================================
This is mandatory. The app must ship with a script that generates a full synthetic dataset that lights up every feature and visual.

Create:
- scripts/generate_synth_data.py
- data/synth/ (output CSVs)
- data/README.md describing each file and columns

Running:
  python scripts/generate_synth_data.py --out data/synth --seed 42

The synthetic dataset must include:
A) Regions and time buckets
- Regions: 6 (e.g., East US, West US, Central US, North Europe, UK South, APAC)
- Time buckets:
  - 18 months (monthly) starting next month
  - 6 quarters (quarterly) covering same span
- Provide both granularities so the month/quarter toggle is meaningful.

B) Capacity demand tiers (region/time)
File: capacity_demand.csv
Columns:
- region, bucket_type (month|quarter), bucket_start_date
- committed_units, expected_units, upside_units
Generation rules:
- Committed is stable with moderate trend (+1–3% per bucket)
- Expected >= committed; upside adds 5–25% spikes in some regions
- Include 2 “shock” buckets where upside spikes +40% to demonstrate stressed scenarios

C) Constraint scenarios (region/time)
File: constraints.csv
Columns:
- scenario_id (baseline|power_up|constraint_tightened|transition_shift)
- region, bucket_type, bucket_start_date
- power_mw_delta_pct, supply_delta_pct, demand_delta_pct
Rules:
- baseline: 0/0/0
- power_up: +20% power, +10% supply, +0% demand
- constraint_tightened: -20% power, -20% supply, +20% demand
- transition_shift: +0% power, -10% supply on high-risk categories, +0% demand, plus tighter LSCD (see lifecycle)

D) Equipment translation (capacity → racks → subassemblies)
File: translation_factors.csv
Columns:
- region (optional), capacity_unit_name, cap_per_rack, mw_per_rack, mor_per_rack, callan_per_rack, fen_per_rack
Rules:
- cap_per_rack set so committed demand translates to 200–2000 racks/quarter depending on region
- mor_per_rack should reflect ratio like 1 MOR per 20 racks (0.05) in at least one scenario; vary by region slightly

E) Item master (components)
File: item_master.csv
Columns:
- item_id, category (GPU|Callan|FEN), subcategory, unit_cost_usd, lead_time_weeks
- fungibility_score (0–1), constrained_flag (0/1)
- square_set_critical (0/1), salvage_rate (0–1)
Generation rules:
- Create ~250 items total:
  - 90 GPU, 80 Callan, 80 FEN
- Lead time distribution:
  - low-risk: 2–6 weeks
  - medium-risk: 6–16 weeks
  - high-risk: 16–40 weeks
- Unit cost distribution:
  - low-risk: $50–$500
  - medium-risk: $500–$5,000
  - high-risk: $5,000–$150,000
- Fungibility:
  - low-risk: 0.7–1.0
  - medium-risk: 0.3–0.7
  - high-risk: 0.0–0.3
- Constrained_flag true for ~25% of items, concentrated in high-risk
- square_set_critical true for ~40% of items, concentrated in high-risk + some medium
- salvage_rate:
  - low-risk: 0.7–0.95
  - medium-risk: 0.4–0.7
  - high-risk: 0.05–0.4

F) Lifecycle / transitions (subset)
File: lifecycle.csv
Columns:
- item_id, transition_start_date, transition_end_date, lscd_date, eol_date
Rules:
- Tag ~15% of items as transition-active during part of the horizon
- Ensure at least 10 high-risk items have LSCD within the time horizon so LSCD compliance visuals light up
- transition_shift scenario should compress the transition window (earlier LSCD by 1–2 buckets)

G) Demand-to-item requirements (derived, but persisted for speed)
File: requirements.csv
Columns:
- region, bucket_type, bucket_start_date
- item_id, required_qty_committed, required_qty_upside
Rules:
- Compute using racks from translation_factors and a per-rack usage rate per item:
  - high critical items have higher qty_per_rack and create visible blockers/exposure
- Ensure some items are “shared” across categories to enable “shared_component” tag behavior

H) Policies and caps (policy options for evaluation)
File: policies.csv
Columns:
- policy_id (conservative|balanced|aggressive)
- segment (low|medium|high)
- virtual_qty_factor, physical_qty_factor
- commit_gate_weeks
- pbc_threshold
- exposure_cap_usd
Rules:
- Conservative: higher virtual, low physical, strict cap
- Balanced: medium virtual, medium physical, medium cap
- Aggressive: lower virtual, higher physical, looser cap
- Include at least 3 policies x 3 segments = 9 rows

I) Probability of build completion (PBC) proxy
File: pbc.csv
Columns:
- region, bucket_type, bucket_start_date
- pbc_committed (0–1), pbc_upside (0–1)
Rules:
- committed PBC higher (0.8–0.98), upside PBC lower (0.3–0.8)
- constraint_tightened scenario reduces PBC for high-risk items in affected buckets

J) Virtual buffer pricing (reservation/option costs)
File: virtual_pricing.csv
Columns:
- item_id, option_premium_pct, reservation_fee_usd_per_unit
Rules:
- high-risk items have meaningful premiums (2–8%); low-risk minimal (0–1%)

Data generation must intentionally include edge cases to demonstrate UI:
- At least one region where exposure exceeds cap under aggressive policy (red status)
- At least one transition item where LSCD violation would occur unless policy restricts physical buffer
- At least one region where power_up scenario materially increases upside capture
- At least one case where high salvage_rate reduces write-down meaningfully (best case) and another where low salvage makes worst case severe

========================================================
6) APP DATA LOADING
========================================================
- Add a “Load Synthetic Data” button in Settings or Diagnostics that:
  - runs the generator (or validates files exist)
  - loads CSVs into memory (or duckdb) for fast querying
- Build a lightweight data-contract validator:
  - confirms required files/columns
  - shows errors in a diagnostics panel (reuse app2 pattern)

========================================================
7) EXPORTS (executive-friendly)
========================================================
Provide export endpoints:
- /export/finance-pack.json (current filters)
- /export/finance-pack.csv (summary rows)
- /export/policy-eval.csv (policy evaluation table)
- /export/segmentation.csv (segmented items)

========================================================
8) README + RUN INSTRUCTIONS
========================================================
- requirements.txt
- README.md with:
  - create venv, pip install -r requirements.txt
  - python scripts/generate_synth_data.py --out data/synth --seed 42
  - python app.py
- Include a “Demo Walkthrough” section showing which filters to select to see:
  - red exposure cap
  - LSCD violation prevention
  - power_up upside capture jump
  - policy frontier movement

========================================================
9) QUALITY BAR (non-negotiable)
========================================================
- UI must match app2 dark theme (reuse base.html style system).
- No more than 3 tabs.
- Every chart has:
  - legend or label
  - hover tooltips
  - empty state messaging
- All tables are paginated or limited to top N with “download CSV” option.
- Code is organized: src/ for analytics logic, templates/ for pages, scripts/ for data gen.
- No hard-coded assumptions that contradict the scope (no services/spares).
- Include comments and docstrings; include type hints where reasonable.

DELIVER THE COMPLETE APP3 FOLDER ON MY DESKTOP WITH ALL CODE, TEMPLATES, SYNTH DATA GENERATOR, AND README.
