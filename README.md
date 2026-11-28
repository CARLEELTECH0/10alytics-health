# MEDINE — Predictive Healthcare Liquidity & Dispatch Network

**10Alytics Global Hackathon 2026 · Track 1: Health · SDG 3 & SDG 12**

Challenge: *Healthcare Capacity, Supplies and Waste.* MEDINE is a prescriptive
analytics system for a regional health authority that (1) separates the
unavoidable pandemic shock from the controllable, country-specific shortfall,
(2) models supply availability where no stock data exists, (3) prices the spend
required to close the gaps, and (4) shows where capacity should go.

> **Every other dashboard shows you what is already wasted. MEDINE shows you what
> is about to be wasted, and where to send it.**

---

## The four required areas, and how each is answered

| Brief area | What MEDINE does | Where |
|---|---|---|
| **Capacity** | Decompose each country's change into a *common shock* and a *country-specific residual*; benchmark only against structurally matched peers | `src/algorithms.py` |
| **Supply availability** | Model a demand index and a capacity index per region; the gap is the supply-stress proxy (labelled *modelled*) | `metrics.supply_pressure` |
| **Wastage and procurement** | Avoidable bed-days against income-cohort best practice; procurement = cost to close the modelled gap, ranked | `metrics.waste`, `metrics.procurement_priorities` |
| **Environmental impact** | Two cited NHS emission factors (37.9 / 89.5 kgCO2e per bed-day) applied by ward intensity | `external/reference_factors.json` |

## Why this is not another dashboard

1. **What was unavoidable?** ED 4-hour compliance fell a common **−10.72 points**
   in every country. Ranking on that fall measures the pandemic, not the health
   system. Country declines actually span −17.8 to −6.6 points; that **spread** is
   the actionable part.
2. **Behind, or just different?** Against structurally matched peers (World Bank /
   WHO covariates), 11 of 32 countries trail on emergency care and 13 of 32 on
   elective waiting — and the two verdicts disagree for 22 countries.
3. **Where does the next dollar do the most?** A greedy marginal-return allocator
   turns a budget into a costed, line-by-line intervention plan.

## Repository layout

```
data/          challenge CSVs as supplied (synthetic) + external_indicators.csv
external/      reference_factors.json + SOURCES.md — every outside value cited
src/
  data.py          DuckDB star schema over the challenge files
  metrics.py       scorecard, waste model, supply/procurement/dispatch layer
  external.py      World Bank / WHO Indicators API loader (live + cached)
  algorithms.py    decomposition, peer matching, change-point, anomaly,
                   breach forecast, budget allocation, redistribution
  pipeline.py      end-to-end runner -> out/ (single source of truth)
  app.py           Streamlit application (6 pages)
  report.py        generates docs/REPORT.md from the same bundle
  probe_decompose.py  standalone shock-decomposition probe
out/           generated artefacts (git-ignored)
docs/          PROJECT_BRIEF.md, REPORT.md, DATA_DICTIONARY.md
```

## Quickstart

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt

./.venv/bin/python src/pipeline.py      # analysis -> out/ (writes analysis.pkl)
./.venv/bin/python src/report.py        # -> docs/REPORT.md + out/headline.json
./.venv/bin/streamlit run src/app.py    # -> live app
```

The app needs no manual build step: if `out/analysis.pkl` is missing it rebuilds
it from `data/` on first load, so a fresh clone and a fresh deploy both boot
from the data alone.

## Deploy

`Dockerfile` and `render.yaml` are included, so the app deploys as a container
with no code changes. The container exposes 8501 and health-checks
`/_stcore/health`; the bundle builds on first request.

## Data provenance

| Source | Notes |
|---|---|
| `country.csv`, `date.csv`, `health_system.csv`, `workforce.csv`, `fact_health_performance.csv` | 10Alytics hackathon pack. **Synthetic** — simulated for this challenge; it does not report the real performance of any country or health system. Country reference attributes are drawn from public sources. |
| External reference indicators | World Bank / WHO Indicators API (live pull, cached). See `external/SOURCES.md` — every value carries source, URL, year and retrieval date. |
| Emission factors | NHS Sustainable Development Unit / ERM-CSPM, *Inpatient Bed Day Module*, Oct 2015, pp. 15–16. |

**Synthetic data notice.** Every figure in this project is modelled from the
synthetic dataset above and is **not** real-world evidence. External reference
values are real and cited.

## Methods (all assumptions written in code)

1. Shock decomposition — group mean(pre) vs mean(post); common = median change.
2. Peer matching — k-NN (k=6) on z-scored structural covariates (GDP logged).
3. Peer benchmark — own value vs matched-peer mean, in peer standard deviations.
4. Change-point detection — exact binary segmentation (SSE reduction ≥ 25%).
5. Recovery-from-peak — each region's own post-peak trajectory.
6. Anomaly scan — robust MAD z-score, threshold 4.5 with a +5% relative guard.
7. Breach-risk forecast — OLS trend + normal tail probability.
8. Budget allocation — greedy marginal return, geometric diminishing returns.
9. Supply index — demand vs capacity composite (z-score → min-max 0–100).
10. Redistribution — within-country and cross-country (same income group) pairing.

## Limitations (stated before you ask)

- **The dataset is synthetic** — not real evidence.
- **Supply availability is modelled, not measured.** No stock records exist in the pack.
- **No procurement or cost-of-goods data.** Procurement is the cost to close a modelled gap.
- **No environmental columns.** Carbon is a model on published factors, reported as a range.
- **ICU beds are inferred** at 5% of total beds; exposed as a slider, not a constant.
- **Allocation uses observational elasticities, not trial effects** — a prioritisation heuristic.

## Status

- [x] Data layer (DuckDB star schema) + metric layer
- [x] Shock decomposition, external data layer with citations
- [x] Peer-matched benchmarking
- [x] Supply-availability, procurement and dispatch layer
- [x] Six algorithms + constrained allocation optimiser
- [x] Streamlit application (6 pages)
- [x] Generated analytical report (`docs/REPORT.md`)
- [x] Slides deck (`slides/`) and demo assets

---

*Team entry: MEDINE. Built for the 10Alytics Global Hackathon 2026.*
