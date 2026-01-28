# BufferLab Exec Dashboard (User Guide)

This guide explains what the BufferLab Exec Dashboard does and how to use it. It is written for business users (not developers).

---

## What This App Is

BufferLab Exec is an executive dashboard for planning inventory buffer strategy for data center build programs (e.g., GPU racks, cooling components, and front-end networking). It helps you answer:

- Are we covered for committed demand?
- How much upside can we capture under different scenarios?
- What does it cost to carry buffer (virtual and physical)?
- What is the financial exposure (capital at risk) and is it within governance limits?

Everything runs locally using synthetic data by default (no external systems required).

---

## How To Navigate (3 Tabs)

The dashboard has three tabs (top navigation):

1) **Decision Pack**  
   Executive summary of coverage, upside, buffer spend, exposure, and governance flags.

2) **Segments & Models**  
   Explains the segmentation logic (why items are considered low/medium/high risk) and shows the buffer approach used per segment.

3) **Scenarios & Frontier**  
   Compares scenarios and policy postures, and visualizes the trade-off frontier between cost, upside, and exposure.

---

## Key Concepts (Plain English)

### Region and Time Buckets
- Planning is done at **Region x Month/Quarter**.
- You can switch time granularity using the **Time Bucket** filter:
  - **Month**: more detail
  - **Quarter**: executive roll-up

### Scenarios (What-if Conditions)
Scenarios represent different operating conditions that affect supply/demand balance:
- **baseline**: steady-state assumptions
- **power_up**: supply capacity improves (e.g., more power available)
- **constraint_tightened**: supply becomes tighter while demand increases
- **transition_shift**: lifecycle transitions occur earlier (increases risk/penalties for some items)

### Policy Posture (How Aggressive the Buffer Strategy Is)
Policy posture controls the buffer approach (more virtual vs more physical, commit gates, and exposure caps):
- **conservative**: tighter governance, more virtual-first behavior, lower risk tolerance
- **balanced**: middle ground
- **aggressive**: more physical bias and higher risk tolerance

---

## Tab 1: Decision Pack (How To Read It)

### Filters
Use the filter bar to choose:
- **Region**
- **Time Bucket** (month/quarter)
- **Start / End** (optional horizon range)
- **Scenario**
- **Policy**
- **Exposure Objective**:
  - **P95**: a “likely high” exposure view (not the absolute worst case)
  - **Worst-case**: the maximum exposure across scenarios for the selected policy (more conservative)

### KPI Cards
- **Committed Coverage %**  
  How well planned supply covers committed demand (higher is better).

- **Upside Capture %**  
  How much potential upside demand can be served.

- **Buffer Spend $**  
  Total cost associated with buffer position (virtual + physical).

- **Max Exposure $**  
  Capital at risk. This is compared to the policy’s exposure cap and classified as:
  - **Green**: comfortably within cap
  - **Yellow**: approaching cap
  - **Red**: exceeds cap (approval likely required)

### Charts
- **Demand Coverage by Bucket**  
  Shows committed demand and incremental expected/upside by time bucket.

- **Frontier Preview**  
  Shows policy trade-offs between buffer cost and upside capture, with a dashed frontier curve.

- **Exposure Used vs Cap**  
  A single-ring gauge with center text indicating whether exposure is within cap.

### Loss Profile Table (Best / Base / Worst)
Provides a simple view of:
- exposure and expected write-down under different scenarios
- notes explaining why the scenario behaves the way it does

### Governance Panel
Quick executive controls:
- exposure cap amount and status
- ORI / LSCD compliance flags
- exceptions list (items that typically require review/approval)

---

## Tab 2: Segments & Models (Explainability)

This tab answers: **“How does the system decide what buffer mechanism to use?”**

### Segmentation Decision Tree
Shows a visual decision flow that assigns items into:
- **Low Risk**: typically safe to cover with physical buffer
- **Medium Risk (Hybrid)**: blend of virtual and physical controls
- **High Risk**: virtual-first, strict governance, physical only inside commit gates

The callout indicates transition behavior:
- If an item is transition-active, the dashboard applies lifecycle constraints (LSCD overlay) that restrict physical recommendations after certain dates.

### Buffer Models by Segment
Shows the simplified logic per segment (high-level, explainable math) so the dashboard is audit-friendly.

### Segment Counts by Category
Shows how many items are low/medium/high risk within each category (GPU, Callan, FEN).

### Segmented Items Table
Top items (limited for performance) with key attributes and recommended quantities.

Tip: Use the toggles to show/hide recommended virtual vs physical quantities.

---

## Tab 3: Scenarios & Frontier (Decision Support)

This tab answers: **“Which scenario and policy posture is the best trade-off?”**

### Scenario Set (Compare Up to 3)
Choose multiple scenarios and compare:
- coverage
- buffer spend
- max exposure
- governance status

### Frontier Scatter
Policy points plotted on:
- X axis: buffer cost
- Y axis: upside capture
With a dashed frontier curve connecting policies by cost order.

### Exposure Waterfall
Breaks exposure into:
- gross exposure
- salvage offset
- net exposure (write-down)

### Policy Option Evaluation
Table ranking policies with:
- virtual and physical factors
- commit gate weeks
- exposure cap
- coverage, upside, and max exposure
The recommended row is highlighted.

---

## Exports (Finance-Friendly Outputs)

You can export the current view for offline sharing and review:
- **Finance Pack CSV / JSON** (Decision Pack)
- **Segmentation CSV** (Segments & Models)
- **Policy Eval CSV** (Scenarios & Frontier)

Exports respect your current filters.

---

## Typical Workflow (Recommended)

1) Start on **Decision Pack**
   - Pick a region, month/quarter, scenario, and policy posture.
   - Check **coverage**, **upside**, and **exposure status**.

2) If exposure is yellow/red, open **Scenarios & Frontier**
   - Compare scenarios and adjust policy posture.
   - Use the frontier curve to choose a better trade-off.

3) For explainability and item-level context, open **Segments & Models**
   - Review segmentation and how buffer recommendations change by segment.
   - Export segmentation for review.

4) Export outputs for a decision review meeting
   - Use CSV for finance/ops review.
   - Use JSON for internal analytics pack or downstream tooling.

---

## Acronyms (Quick Reference)

The UI includes hover footnotes for many acronyms. Here are the most common:

- **BOM**: Bill of Materials (parts list / ratios translating racks to components)
- **LTCR**: Lead Time Coverage Ratio (lead time relative to the firm horizon; segmentation feature)
- **UVR**: Unit Value Ratio (unit cost relative to platform BOM cost; segmentation feature)
- **LSCD**: Last Safe Commit Date (latest date to commit/release parts before transition risk spikes)
- **PBC**: Probability of Build Completion (likelihood a build proceeds; gates physical buffer release)
- **ORI**: Orphan Risk Indicator (flag for stranded/orphan inventory risk)

---

## Troubleshooting (Non-Technical)

### "Data not loaded" or empty charts
Go to **Diagnostics** (gear icon in the top nav) and click **Load Synthetic Data**.

### A page looks blank after changing filters
Try:
- resetting the page filters (Reset button)
- switching from Quarter to Month (or vice versa)
- choosing a different region

---

## What This App Does Not Do

- It is not a real-time integration to inventory systems (it ships with synthetic data by design).
- It does not plan at site-level by default (primary grain is Region x Month/Quarter).

