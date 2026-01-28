# BufferLab Exec Dashboard

Executive decision dashboard for buffer strategy trade-offs across regions and time buckets. Built with Flask, Jinja, Polars, and Chart.js using the Accenture dark theme.

## Setup

```bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
```

## Generate Synthetic Data

```bash
python scripts/generate_synth_data.py --out data/synth --seed 42
```

## Run the App

```bash
python app.py
```

Open http://127.0.0.1:5003

## Demo Walkthrough

1) **Red exposure cap**  
   - Go to Scenarios & Frontier, choose `constraint_tightened` and policy `aggressive`.  
   - Exposure should exceed cap for at least one region.

2) **LSCD violation prevention**  
   - Go to Segments & Models and toggle Transition Overlay on.  
   - Set a later bucket end date to see LSCD compliance effects.

3) **Power-up upside capture jump**  
   - Compare `baseline` vs `power_up` scenarios in Scenarios & Frontier.  
   - Upside capture should increase for power_up.

4) **Frontier movement**  
   - Toggle policy postures and observe the frontier bubble shift.

## Data Dictionary

See `data/README.md` for the full schema and definitions.
