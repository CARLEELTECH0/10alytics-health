# 10Alytics Global Hackathon 2026 — Health Track

**Challenge:** Healthcare Capacity, Supplies and Waste.
**SDG alignment:** SDG 3 (Good Health and Well-being) and SDG 12 (Responsible
Consumption and Production).

**Team entry:** *Recovery Leverage Engine* — a prescriptive analytics system that
separates unavoidable pandemic shock from controllable recovery shortfall, then
optimises where capacity and waste interventions are worth the most.

---

## Why this is not another dashboard

Almost every team will build a descriptive dashboard of the 2018–2024 health
data. A dashboard answers *"what happened?"* This project answers three harder
questions:

1. **What fraction of the deterioration was unavoidable?** We decompose each
   country's change into a *common shock* shared by all 32 countries and a
   *country-specific residual*. Only the residual is arguably actionable.
2. **Is a country actually behind, or just different?** We benchmark each country
   against **structurally matched peers** using *external reference data*
   (income, age structure, urbanisation, spend) rather than raw league tables.
3. **Where does the next dollar do the most good?** A constrained allocation
   algorithm distributes a fixed budget across recovery levers to maximise
   recovered patient capacity and minimise avoidable waste and CO₂e.

## Repository layout

```
data/          challenge CSVs as supplied (synthetic; see provenance below)
external/      external reference data + SOURCES.md (every value cited)
src/           analysis + application code
  data.py          DuckDB star schema over the challenge files
  metrics.py       scorecard, avoidable-waste model, story cuts
  external.py      external reference data loader (live fetch + cached snapshot)
  algorithms.py    decomposition, peer matching, change-point, forecast, allocation
  app.py           Streamlit web application
  report.py        generated analytical report
out/           generated artefacts (git-ignored)
```

## Data provenance

| Source | Supplied by | Notes |
|---|---|---|
| `country.csv`, `date.csv`, `health_system.csv`, `workforce.csv`, `fact_health_performance.csv` | 10Alytics hackathon pack | **Synthetic.** Simulated for this training challenge; does not report the real performance of any country or health system. Country reference attributes are from public sources. |
| External reference indicators | World Bank, WHO, OECD, Health Care Without Harm/Arup | See `external/SOURCES.md` — each value carries source, URL, year and retrieval date. |

## Status

- [x] Data profiling and schema validation
- [x] Shock decomposition (common vs country-specific)
- [ ] External reference layer with citations
- [ ] Peer-matched benchmarking
- [ ] Constrained allocation optimiser
- [ ] Streamlit application
- [ ] Analytical report

## Running locally

```bash
python3 -m venv .venv
./.venv/bin/pip install pandas duckdb plotly streamlit requests
./.venv/bin/python src/data.py          # build the DuckDB star schema
./.venv/bin/streamlit run src/app.py    # launch the app
```
