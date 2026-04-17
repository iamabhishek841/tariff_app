# Electricity Tariff Comparison App

This project is a fresh multi-page Streamlit application for an academic electricity tariff comparison study.
It compares supplier tariffs against DAM and Settlement/Wholesale reference models with configurable margin scenarios, using half-hourly demand generated from profile JSON patterns.

## What The App Does

- Accepts tariff Excel, DAM CSV, Settlement CSV, and multiple profile JSON files.
- Validates schema quality and parsing status for all inputs.
- Expands profile monthly weekday/weekend half-hour patterns into full-year demand.
- Applies supplier tariffs fairly to the same demand baseline.
- Builds benchmark options:
  - `DAM + margin`
  - `Settlement + margin`
- Ranks options and provides KPI/benchmark views.
- Provides a dedicated market analytics page for market and consumption inspection.
- Exports combined summary as CSV and Excel, plus selected profile detail CSV.

## Expected Inputs

- Tariff workbook: `Tarrifs_validated_Final.xlsx` (uses sheet `Validated Data`)
- DAM prices: `dam.csv`
- Settlement/wholesale prices: `Settlement.csv`
- Profiles: one or more `*_profile.json` files

If uploads are not provided, the app uses default files in the project folder when available.

## Run Locally

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Start the app:

```bash
streamlit run app.py
```

## Page Overview

- `app.py`  
  Landing page with workflow and session status.

- `pages/1_Run_Comparison.py`  
  Upload/default source selection, validation, run execution, and exports.

- `pages/2_Tariff_Results.py`  
  Ranked tariff dashboard with KPIs, filters, benchmark views, and result export.

- `pages/3_Market_Analytics.py`  
  Date/day-type filtered market and demand analytics over the one-year timeline.

## Architecture

- `core/` contains business logic and data processing engines.
- `ui/` contains visual styles, reusable components, and Plotly chart builders.

