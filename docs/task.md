# app3_exec_dashboard_bufferlab - Build Task

## Overview
Build a production-quality Flask web app with Accenture-inspired dark theme for executive buffer strategy dashboard.

## Tasks

### Phase 1: Project Scaffold
- [x] Explore app2 structure and styling
- [x] Create directory structure for app3
- [x] Create base.html with Accenture dark theme (copied from app2)
- [x] Create requirements.txt
- [ ] Create README.md with setup instructions

### Phase 2: Synthetic Data Generator
- [x] Create `scripts/generate_synth_data.py`
- [x] Generate all 10 CSV files:
  - [x] capacity_demand.csv (regions x time buckets)
  - [x] constraints.csv (4 scenarios)
  - [x] translation_factors.csv
  - [x] item_master.csv (~250 items)
  - [x] lifecycle.csv (transitions/LSCD)
  - [x] requirements.csv (demand-to-item)
  - [x] policies.csv (3 policies x 3 segments)
  - [x] pbc.csv (probability of build completion)
  - [x] virtual_pricing.csv
- [x] Create data/README.md documenting files

### Phase 3: Analytics Engine
- [x] Create `src/bufferlab_exec/` package
- [x] Implement core metrics calculation
- [x] Implement segmentation logic (Low/Med/High)
- [ ] Implement buffer models per segment
- [ ] Implement scenario comparison logic
- [ ] Implement exposure/write-down calculations
- [ ] Implement policy frontier evaluation

### Phase 4: Flask App Routes
- [ ] Create app.py with Flask setup
- [ ] Implement `/` - Decision Pack tab
- [ ] Implement `/segments` - Segments & Models tab
- [ ] Implement `/scenarios` - Scenarios & Frontier tab
- [ ] Implement export endpoints:
  - [ ] /export/finance-pack.json
  - [ ] /export/finance-pack.csv
  - [ ] /export/policy-eval.csv
  - [ ] /export/segmentation.csv

### Phase 5: Templates
- [ ] Create base.html (Accenture theme)
- [ ] Create index.html (Decision Pack)
- [ ] Create segments.html (Segments & Models)
- [ ] Create scenarios.html (Scenarios & Frontier)

### Phase 6: Testing & Polish
- [ ] Verify all charts render correctly
- [ ] Test filter interactions
- [ ] Test export functionality
- [ ] Add tooltips and empty states
- [ ] Validate data contract
