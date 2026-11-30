# MEDINE — Predictive Healthcare Liquidity & Dispatch Network

**10Alytics Global Hackathon 2026 · Health track · _Healthcare Capacity, Supplies and Waste_ · SDG 3 + SDG 12**

[![Hackathon](https://img.shields.io/badge/10Alytics-Global%20Hackathon%202026-0f766e)](https://github.com/CARLEELTECH0/10alytics-health)
[![Track](https://img.shields.io/badge/track-Health-0891b2)](https://github.com/CARLEELTECH0/10alytics-health)
[![Challenge](https://img.shields.io/badge/challenge-Healthcare%20Capacity%2C%20Supplies%20and%20Waste-0284c7)](https://github.com/CARLEELTECH0/10alytics-health)
[![SDG 3](https://img.shields.io/badge/SDG-3%20Good%20Health-4c9a2a)](https://sdgs.un.org/goals/goal3)
[![SDG 12](https://img.shields.io/badge/SDG-12%20Responsible%20Consumption-1a7f64)](https://sdgs.un.org/goals/goal12)
[![Python](https://img.shields.io/badge/Python-3.12-3776ab)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.67.0-ff4b4b)](https://streamlit.io/)
[![DuckDB](https://img.shields.io/badge/DuckDB-2.0.1-fff000)](https://duckdb.org/)
[![Tests](https://img.shields.io/badge/tests-pytest-0a9396)](tests/)
[![Repo](https://img.shields.io/badge/repo-public-111827)](https://github.com/CARLEELTECH0/10alytics-health)
[![License](https://img.shields.io/badge/license-unspecified-lightgrey)](#license)

> **Every dashboard shows what is already wasted. MEDINE shows what is about to be wasted, and where to send it.**

MEDINE is a **predictive healthcare liquidity and dispatch network**, not another dashboard. On a synthetic 32-country / 212-region health dataset, it separates the shock every country shared from the residual each country can act on, finds capacity that exists but sits in the wrong place, prices supply gaps and avoidable waste, scans medicine stock against expiry, routes time-critical **organs & biologics** within cold-ischemia hours (ABO-compatible + air/drone leg), and emits an **order**: **accept / dispatch / request supply**. It does not stop at telling a board what happened; it produces the transfer order a stores team can execute.

## The wedge

Hospitals do not mainly have a shortage problem. They have a **placement** problem. A region can be critically short of capacity while another region in the same income group has idle beds, nurses or stock. MEDINE's wedge is to turn that misplacement into a costed, auditable dispatch order instead of a recommendation to "build more".

**Decision spine (all modelled; see Data honesty):**

| Signal | Value | What it means |
|---|---:|---|
| Regions under critical modelled supply stress | **52 / 212** | `stress_band == Critical` in `src/network.py` / `metrics.supply_pressure` |
| Idle regions with spare capacity | **57** | `stress_band == Idle` |
| Countries holding both a critical and an idle region | **0** | No single country can fix this alone; movement must cross region or border |
| Spend to close every modelled supply gap | **USD 681,297,509.59** | **USD 681.3m**, `procurement_to_close_usd` |
| Annual avoidable cost, modelled | **USD 632,467,309,600** | **USD 632.5bn**, `avoidable_cost_usd` |
| Gap closure as share of avoidable cost | **0.108%** | `681.3m / 632.5bn` |
| Modelled dispatch pairings | **24** | **5 domestic** + **19 cross-border**; note headline `dispatch_matches == 5` for domestic `metrics.redistribution_matches`, with `cross_country_dispatch` adding 19 |

**Problem table**

| Problem | MEDINE number |
|---|---:|
| Critical regions | **52** |
| Idle regions | **57** |
| Countries holding both | **0** |
| Annual avoidable cost, modelled | **USD 632.5bn** |
| Country scope | **32 countries** |
| Region scope | **212 regions** |
| Population scope | **4.93bn** |

## Live links

Public site is hosted on Vercel (zero-watermark) at `https://medine-10alytics-health.vercel.app` (mirrored in `docs/`).

| Deliverable | Link |
|---|---|
| **Site (Vercel)** | <https://medine-10alytics-health.vercel.app> |
| **App (Vercel)** (`/app.html`) | <https://medine-10alytics-health.vercel.app/app.html> |
| **Deck PDF** | <https://medine-10alytics-health.vercel.app/MEDINE_deck.pdf> · repo source `slides/MEDINE_deck.pdf` |
| **Pitch Video (faces + B-roll)** | `video/medine_pitch.mp4` (69.4s, 9.26 MB) |
| **Demo Video (narrated motion)** | <https://medine-10alytics-health.vercel.app/media/medine_demo.mp4> · repo source `video/medine_demo.mp4` · copy `video/VIDEO_PACKAGE.md` |
| **Report** | <https://github.com/CARLEELTECH0/10alytics-health/blob/main/docs/REPORT.md> · source `docs/REPORT.md` |
| **Submission pack** | `SUBMISSION.md` |
| **Public repo** | <https://github.com/CARLEELTECH0/10alytics-health> |

## DETECT → PRICE → ROUTE → PROVE

**DETECT — find the capacity and stock signal.**
`src/data.py` builds a DuckDB star schema (`v_perf`, `v_workforce`); `src/metrics.py` computes demand/capacity, coverage gap, stress bands, persistent backlog and workforce trends; `src/algorithms.py` detects shock/residual structure, peer-relative underperformance, change points, anomalies and breach risk; `src/inventory.py` computes stranded stock; `src/network.py` computes `capacity_radar`, `radar_matches`, `doctor_network` and `stock_bundle`. Regions are the planning unit, not countries, because the misplacement is regional.

**PRICE — turn signal into cost and budget.**
`metrics.waste`, `metrics.waste_totals`, `metrics.procurement_priorities` price avoidable bed-days and modelled gap-closing cost; `inventory.waste_risk` prices stranded batches; `src/algorithms.py::allocate_budget` spends a fixed budget greedily on marginal return; `src/external.py` supplies real, cited World Bank/WHO covariates and NHS Sustainable Development Unit emission factors. Outputs are modelled prioritisation, not fabricated invoices or causal guarantees.

**ROUTE — produce the order, not a dashboard.**
`src/network.py::radar_matches` pairs stressed regions with idle regions; `metrics.redistribution_matches` emits domestic pairings; `metrics.cross_country_dispatch` emits cross-border pairings in the same World Bank income group; `inventory.demand_signal`, `inventory.rescue_matches` route rescuable stock to highest `pull_z` in the same clinical family; `network.doctor_network` matches clinician shift requests; `src/service.py::to_orders` writes a 15-column transfer-order contract and `src/service.py::serve` exposes `/orders` and `/stranded`. The product emits **accept / dispatch / request supply**, never silently moves stock.

**PROVE — make every number re-derivable.**
`src/proof.py` emits P1/P1b/P2/P3/P4/P5/P6 into `bundle["proof"]`; `src/pipeline.py` writes `out/analysis.pkl`, `out/transfer_orders.csv`, `out/waste_totals.json`, `out/proof_claims.csv`; `src/report.py` writes `docs/REPORT.md` + `out/headline.json`; `tests/` re-reads `out/analysis.pkl`, `out/headline.json`, `data/inventory_ledger.csv`. **`out/` is gitignored**, and the pickle needs `sys.path.insert(0, "src")` before loading.

## Architecture

```text
data/
  country.csv date.csv health_system.csv workforce.csv
  fact_health_performance.csv external_indicators.csv   # six supplied synthetic CSVs
  inventory_ledger.csv                                  # checked-in fixture: 967 batches, 16 meds, 212 regions
  external/reference_factors.json                        # real cited emission factors + defaults
        |
        v
src/data.py                    DuckDB star schema -> v_perf / v_workforce
src/external.py                World Bank / WHO indicators + cached reference factors
        |
        v
src/metrics.py                 scorecard, supply pressure, waste, procurement, dispatch
src/algorithms.py              decomposition, peers, change-point, anomaly, breach, allocation
src/ml.py                      scikit-learn HistGradientBoosting + RandomForest elective-wait model
src/inventory.py               FEFO waste risk, demand_signal, rescue_matches
src/network.py                 capacity_radar, radar_matches, doctor_network, stock_bundle
        |
        v
src/pipeline.py                single entry point -> out/analysis.pkl + CSV/JSON artefacts
src/proof.py                   P1 P1b P2 P3 P4 P5 P6 charge sheet
src/service.py                 read_ledger, to_orders, serve; REQUIRED/EXPIRY_KEYS; ENGINE=medine/1.0
        |
        +--> src/app.py        Streamlit console
        +--> src/report.py     docs/REPORT.md + out/headline.json
        +--> site/app.py       public site app
        +--> site/build.py     builds docs/ from site + slides + video
        +--> slides/deck.html  title slide: Team MEDINE + members
        +--> slides/build_deck.py  12-page deck builder -> slides/deck.html + slides/MEDINE_deck.pdf
        +--> slides/mkpdf.py   render slides/deck.html -> slides/MEDINE_deck.pdf
```

Real modules are named above. `src/service.py` imports `data`, `inventory`, `network`; `src/pipeline.py` imports `algorithms`, `data`, `external`, `inventory`, `metrics`, `ml`, `network`, `proof`, `service`. The verified module list names `src/data.py`, `src/metrics.py`, `src/algorithms.py`, `src/ml.py`, `src/proof.py`, `src/inventory.py`, `src/network.py`, `src/service.py`, `src/pipeline.py`, `src/app.py`, `site/app.py`, `site/build.py`, `slides/build_deck.py`. `src/report.py`, `src/external.py`, `slides/mkpdf.py` are also real.

## Algorithms

Each method states its real procedure and what it does **not** claim.

1. **Peer benchmarking.** `algorithms.peer_match` z-scores structural covariates (`PEER_COVARIATES`: GDP per capita, 65+ share, urbanisation, health spend %GDP, physicians per 1,000; GDP is logged first) and matches each country to its k=6 nearest peers in Euclidean standardised space. `algorithms.peer_benchmark` compares a country to its matched-peer mean, reports gap in native units and peer z-score, and marks `Behind peers` / `In line with peers` / `Ahead of peers`; being behind is not the same as being different. It is structural comparability, not causal explanation.

2. **Shock / residual decomposition.** `algorithms.shock_decomposition` computes per-country `delta = mean(post) - mean(pre)`, sets `common_shock` to the cross-country **median** change, and defines `residual` so positive always means worse-than-the-pack after sign correction. Median, not mean, prevents outliers from moving the reference. ED 4-hour compliance shock is **-10.72 pts**, residual SD **2.68**, residual range **-4.09..+7.05** in `out/`, while verified P5 says shock **-10.72**, residual **2.68**. The common shock is a benchmarking device, not a causal claim.

3. **Z-scored pull index.** `inventory.demand_signal` works per **region**, not country, and per **clinical family**: `level_z` z-scores recent four-quarter level against all regions in the same family; `surge_z` z-scores recent four-quarter change against the previous four quarters, also within family; **`pull_z = level_z + surge_z`**. `inventory.rescue_matches` routes only `pull_z > 0`, same clinical family, same country first, then same income group; universal items can route to highest pull anywhere. Regions are the planning unit because the problem is regional misplacement; families make cancer and respiratory rates comparable as rankings, not raw units.

4. **Greedy + budget-constrained allocation.** `algorithms.allocate_budget` takes `Lever`s, splits each recoverable gap into equal increments, buys the increment with highest marginal patients-served-per-dollar while budget remains, applies geometric diminishing returns (`diminishing=0.85`), scales gaps by population, returns `AllocationResult(spend, patients_served, bed_days_avoided, co2e_tonnes_avoided, chosen, unspent)`. `metrics.procurement_priorities` separately ranks gap-closing procurement by coverage bought per dollar. Greedy is explainable and at least (1 - 1/e) of separable optimum; `effect_per_unit` is observational association, not trial effect.

5. **FEFO 45-day horizon + 7-day safety buffer.** `inventory.waste_risk` computes `cover_days`, `stranded_qty = max(qty - daily_use * max(days_to_expiry,0), 0)`, `stranded_usd`, `expired`, `at_risk`, `rescuable`, `risk_band`, with **`HORIZON_DAYS = 45`** and at-risk inside 45 days; **`SAFETY_DAYS = 7`** in `service`; **rescuable requires `at_risk` and `days_to_expiry >= 7`**; `service.to_orders` sets **`must_move_by = expiry_date - 7 days`**, priority CRITICAL <=14 days, HIGH <=30, NORMAL otherwise; `inventory.search_stock` sorts expiry ascending, the FEFO rescue order. Already expired batches are `Expired`, not silently netted out.

Additional real methods in `src/algorithms.py`: `recovery_change_points` exact binary segmentation keeping splits that cut within-segment SSE by >=25%; `recovery_from_peak` OLS recovery slope after each region's worst quarter; `anomaly_scan` robust MAD z threshold 4.5 with >=5% relative guard after 8-quarter history; `forecast_breach_risk` OLS trend on last 12 quarters + normal tail probability at horizon. `src/network.py` capacity radar uses modelled coverage gap and same-income-group destination preference; doctor matching fills shift requests from off-duty clinicians. None of these is presented as causal proof.

## MEDINE headline numbers

All numbers below are **modelled**, annualised or fixture outputs, not real-world measurements. Source fields are in `out/headline.json`, `out/waste_totals.json`, `out/proof_claims.csv`, `bundle["proof"]`, `src/proof.py`.

| Number | Value |
|---|---:|
| Product | **MEDINE = Predictive Healthcare Liquidity & Dispatch Network** |
| Countries / regions / population | **32 / 212 / 4.93bn** |
| Synthetic panel | **2018-2024, 28 quarters**; fact_health_performance n=5,936; fact_workforce n=1,484 |
| ED shock | **-10.72 pts** |
| Residual SD | **2.68** |
| Critical / idle / both | **52 / 57 / 0** |
| Persistent backlog | **23 / 32 countries** |
| Domestic dispatch | **5** |
| Cross-border dispatch | **19** |
| Total modelled pairings | **24** |
| Procurement to close gap | **USD 681,297,509.59** = **USD 681.3m** |
| Avoidable bed-days / year | **790,584,137** (also rendered 790.6M / 791M in prose/proof strings) |
| Avoidable cost / year | **USD 632,467,309,600** = **USD 632.5bn** |
| 0.108% | **681,297,509.59 / 632,467,309,600** |
| CO2e / year, NHS SDU 37.9 kgCO2e/bed-day | **29,963,138.8 t** |
| CO2e / year, range, NHS SDU 37.9-89.5 kgCO2e/bed-day | **29,963,138.8-70,757,280.3 t** = **30.0-70.8 Mt** |
| P1 money vs readmission | **r=-0.049, n=5936, 0.2% variation** |
| P1b money vs elective wait | **r=-0.316** |
| P4 vacancy vs burnout | **r=+0.580, n=1484** |
| P5 ED shock / residual | **-10.72 / 2.68** |
| P6 waste | **790,584,137 / USD 632,467,309,600 / 29,963,138.8-70,757,280.3 t CO2e** |

### PROOF P1-P6

`bundle["proof"]`, with `sys.path.insert(0, "src")`, columns `id, headline, value, source, column, method, sdg_target, verdict, target_label`.

| id | Claim | Number |
|---|---|---|
| P1 | Money does not buy outcomes | r=-0.049, n=5,936, 0.2% readmission variation |
| P1b | Money does not buy access either | r=-0.316 |
| P2 | Capacity exists but sits in wrong place | 52 Critical, 57 Idle, 0 countries hold both |
| P3 | Output bought, not delivered | 23/32 persistent backlog; median +3.23 weeks above pre-pandemic, worst +7.81 |
| P4 | Workforce consumed faster than produced | r=+0.580 vacancy vs burnout, n=1,484 |
| P5 | Universal shock, national failure | common shock -10.72 pts, residual SD 2.68 |
| P6 | Annual waste bill | 790,584,137 bed-days; USD 632,467,309,600; 29,963,138.8-70,757,280.3 t CO2e |

## Inventory, stock, clinicians, service

**Checked-in fixture** `data/inventory_ledger.csv`; not one of the six supplied challenge files. Synthetic inventory on real 212 regions; swap feed, keep engine. `inventory.AS_OF = 2026-11-28`; absolute expiry dates.

- **967 batches**, **16 meds**, **212 regions**.
- `risk_band` from `inventory.waste_risk`: **724 Healthy / 111 At risk / 63 Critical / 69 Expired**.
- no negative `qty`; `qty` min observed 49 in this fixture; expiry parses as dates.
- **At risk** total **174 batches / USD 456,690.63**.
- **Expired** total **69 batches / USD 889,563.66**.
- **Rescuable** total **148 batches / USD 378,688.10**.
- **Pharmacy channels**: hospital pharmacy **486 batches / 105,831 units / 84 expiring <=45d / USD 344,563 exposed**; community pharmacy **481 batches / 45,357 units / 93 expiring <=45d / USD 234,468 exposed**; total shelf value **USD 5.35m**. `slides/build_deck.py` names `HOSPITAL_SHELF` / `COMMUNITY_SHELF` with `batches, units, at_risk, value`. `site/app.py` splits `area_type` into hospital vs community. These are modelled, not real shelf totals.
- **Clinicians**: total **9,893,946**; off duty **4,157,538**; shifts **747,925**; **10 -> 10**; **31 shifts**; **45-min**; shifts fill **9,893,946 total / 4,157,538 off-duty**. `src/network.py::doctor_network`.
- **Drone order example**: `B171-FIL-11` **Filgrastim 300mcg**, **2,346 vials**, **9 days**, **USD 75,072**, **TR-R03 -> TR-R01**, **41 min**.
- Unit costs are public list-price approximations, not invoices.

**Service** `src/service.py`, `ENGINE="medine/1.0"`, `REQUIRED=("item","system_id","qty","daily_use")`, `EXPIRY_KEYS=("expiry_date","days_to_expiry")`, `HORIZON_DAYS=45`, `SAFETY_DAYS=7`, `MEDINE_LEDGER`. Minimal **5-column contract** `item,system_id,qty,daily_use,expiry_date`; `expiry_date` can be replaced by `days_to_expiry`. Unknown region metadata is joined from `v_perf`; unknown items remain `universal` with zero cost visible, not silently invented. `service.to_orders` emits `order_id,batch_id,item,unit,qty,from_region,from_country,to_region,to_country,days_to_expiry,must_move_by,value_usd,need_score,route,priority`. `/orders`, `/stranded`, `/health`, `/radar`, `/doctors`.

## Run

**Python 3.12 in this checkout; `requirements.txt` pins streamlit==1.67.0, pandas==3.1.1, numpy==2.5.5, duckdb==2.0.1, plotly==7.2.0, requests==2.34.2, tabulate==0.10.0. `pytest` is not in runtime requirements.**

Generic after activating venv:

```bash
python -m venv .venv
pip install -r requirements.txt
python -m pip install pytest
python src/pipeline.py
python -m pytest tests -q
streamlit run src/app.py
python src/service.py --serve 8000
```

Explicit venv in this repo (the command required by CI is `./.venv/bin/python -m pytest tests -q`):

```bash
python -m venv .venv
./.venv/bin/pip install -r requirements.txt
./.venv/bin/python -m pip install pytest
./.venv/bin/python src/pipeline.py
./.venv/bin/python -m pytest tests -q
./.venv/bin/streamlit run src/app.py
./.venv/bin/python src/service.py --serve 8000
```

Windows venv activation is `.venv\Scripts\activate`; Unix is `source .venv/bin/activate`. On a fresh clone, `out/` is generated by `python src/pipeline.py`; `out/headline.json` is a generated artifact (written by `src/report.py` in this checkout; see note in `SUBMISSION.md` if your pipeline does not emit it). Do not edit `src/` to make tests pass.

### Pipeline

```bash
python src/pipeline.py
```

Writes `out/analysis.pkl`, `out/transfer_orders.csv`, `out/waste_totals.json`, `out/proof_claims.csv`, `out/stock_risk.csv`, `out/stock_matches.csv`, `out/doctor_requests.csv`, `out/doctor_matches.csv`, `out/doctor_curve.csv`, `out/doctor_shifts.csv`. `src/pipeline.py` itself does **not** write `out/headline.json` in source; `src/report.py` writes `out/headline.json`. **Source note / reported src issue:** user brief says pipeline outputs `out/{analysis.pkl,headline.json,transfer_orders.csv}`, but checked-in `src/pipeline.py` only writes `analysis.pkl` + `transfer_orders.csv`; checked-in `out/headline.json` exists and `src/report.py` writes it. No `src/` edit is made. `src/pipeline.py` does **not** edit `docs/REPORT.md`; `src/report.py` regenerates `docs/REPORT.md`; `src/report.py` is **not** needed to run tests on an existing `out/`. `out/` is gitignored.

### Streamlit app

```bash
streamlit run src/app.py
```

The app rebuilds `out/analysis.pkl` if missing. Public console link `/app.html` is the generated site app; local Streamlit is `src/app.py`.

### Dispatch service

```bash
python src/service.py --serve 8000
```

Curl examples:

```bash
curl -s localhost:8000/health | python -m json.tool
curl -s localhost:8000/orders?limit=5 | python -m json.tool
curl -s "localhost:8000/stranded?horizon=45" | python -m json.tool
curl -s localhost:8000/radar | python -m json.tool
curl -s localhost:8000/doctors | python -m json.tool
```

Real stock export:

```bash
MEDINE_LEDGER=/path/to/export.csv python src/service.py --serve 8000
python src/service.py --export
```

Minimal `export.csv`:

```csv
item,system_id,qty,daily_use,expiry_date
Insulin glargine 100IU,101,768,17.0,2026-12-05
```

Or use `days_to_expiry` instead of `expiry_date`. Missing `item`, `system_id`, `qty`, `daily_use`, or expiry `expiry_date`/`days_to_expiry` fails loudly. `REQUIRED` does **not** include expiry; `EXPIRY_KEYS` does.

### Tests

```bash
python -m pytest tests -q
# in this checkout:
./.venv/bin/python -m pytest tests -q
```

`tests/conftest.py` `bundle` fixture inserts `src` on `sys.path`, loads `out/analysis.pkl` once, skips with a clear message if `out/analysis.pkl` is absent. `tests/pytest.ini` `testpaths=tests`. Tests: `test_proofs.py`, `test_headline.py`, `test_inventory.py`, `test_allocation.py`, `test_service.py`. Do not edit `src/`. Any test that cannot be satisfied without editing `src/` is marked `@pytest.mark.xfail(strict=False)` with a comment. First run `python src/pipeline.py` if artifacts are missing. **`out/headline.json` is generated separately; in this checkout it is present; `src/report.py` writes it; `src/pipeline.py` does not overwrite it.** If you clean `out/`, generate headline before testing or let `test_headline.py` skip when absent.

### Regenerate site / slides / report (not required for docs-only work)

```bash
python src/report.py                         # -> docs/REPORT.md + out/headline.json
python site/build.py                         # -> docs/
python slides/build_deck.py                  # build 12-page deck + slides/MEDINE_deck.pdf
python slides/mkpdf.py                       # render slides/deck.html -> slides/MEDINE_deck.pdf
```

No `git` commands are required.

## Data honesty

- **Synthetic dataset.** The six supplied challenge CSVs are synthetic for 10Alytics; **32 countries, 212 fictional regions, 2018-2024, 28 quarters, 4.93bn population, 5,936 + 1,484 rows**. Country reference attributes are drawn from public sources, but performance is simulated. Nothing here is real-world evidence about any named country or health system.
- **No inventory / expiry / roster in supplied files.** The six supplied files have **no inventory, batch, expiry, procurement, cost-of-goods, environmental, or clinician-roster columns**. Inventory and expiry use a **checked-in synthetic fixture** `data/inventory_ledger.csv`, not hidden columns. Clinician shifts are **modelled**. Waste, carbon, procurement, supply stress, coverage gap, `pull_z`, rescue, dispatch, doctor matching, P6, USD 681.3m, USD 632.5bn, 790,584,137, CO2e, drone example, pharmacy/community totals are **models, never real-world evidence**.
- **Inventory fixture honesty.** `inventory.py` says challenge data has no inventory/batch/expiry; engine is real code, ledger is checked-in fixture generated from real 212 regions + clinical profiles, swap feed keep engine; unit costs are list-price approximations not invoices; unknown items `universal` zero cost visible.
- **Peer / procurement honesty.** Peer covariates are real World Bank/WHO values but structural similarity is not causal; `external/SOURCES.md`; P1 says money does not buy outcomes; procurement is cost to close modelled gap, not fabricated invoices; no trial effects; observational elasticities in `allocate_budget` are prioritisation heuristics.
- **Waste / carbon honesty.** Avoidable waste is modelled excess over income-cohort best practice 15th percentile with 50% addressable fraction, annualised; no procurement/environmental columns; CO2e uses real cited NHS SDU / ERM-CSPM *Inpatient Bed Day Module* Oct 2015 factors **37.9 kgCO2e low-intensity / 89.5 kgCO2e high-intensity per bed-day**, range 30.0-70.8 Mt; procurement waste Scope 3 not measured; ICU beds inferred at 5% total beds, exposed not constant.
- **Service honesty.** Nothing dispatched silently; recommendations require human accept/dispatch; `must_move_by` expiry -7 days; synthetic ledger not live pharmacy; `MEDINE_LEDGER` swap is only difference between demo and deployment.
- **Outputs.** `out/` gitignored; report synthetic footer; external factors real and cited; P6 modelled not real-world evidence.

## Team

**Team Hackermon** — 400-level students at Lagos State University of Science and Technology (LASUSTECH) with skills split across AI, machine learning, software engineering, and hardware:

- **Famakinwa Adedeji** (Team Lead)
- **Jimoh Khalilulah Olamilekan**
- **Oniyide Jesutofunmi Emmanuel**

Deck title slide renders `Famakinwa Adedeji · Jimoh Khalilulah · Oniyide Josutofunmi`. No other member names are added.

## Hackathon

**10Alytics Global Hackathon 2026**, **Health track** (Track 1: Health), challenge **_Healthcare Capacity, Supplies and Waste_**, **SDG 3 + SDG 12**. MEDINE = **Predictive Healthcare Liquidity & Dispatch Network**. Public repo `https://github.com/CARLEELTECH0/10alytics-health`; live `https://medine-10alytics-health.vercel.app/`. Submission pack `SUBMISSION.md`; demo `video/VIDEO_PACKAGE.md`. Voting 30 Nov - 4 Dec.

## License

**No `LICENSE` file is present in this checkout, and no open-source license is granted by this README.** The repo is public for hackathon viewing; do not infer MIT/Apache rights. Add a `LICENSE` before reuse. `docs/REPORT.md` states synthetic-data notice; external factors are real and cited, not relicensed. (If a license is later added, this section should name it.)

## How to cite

If MEDINE helps your work, cite the project, not the synthetic dataset as real evidence. Keep the synthetic-data notice.

```bibtex
@misc{medine2026,
  title        = {MEDINE: Predictive Healthcare Liquidity \& Dispatch Network},
  author       = {{Team MEDINE: Famakinwa Adedeji and Jimoh Khalilulah and Oniyide Josutofunmi}},
  year         = {2026},
  note         = {10Alytics Global Hackathon 2026, Health track, Healthcare Capacity, Supplies and Waste; SDG 3 + SDG 12; synthetic data, modelled figures not real-world evidence},
  howpublished = {\url{https://github.com/CARLEELTECH0/10alytics-health}},
  url          = {https://medine-10alytics-health.vercel.app/}
}
```

Cite `docs/REPORT.md`, `out/proof_claims.csv`, `out/headline.json`, `out/transfer_orders.csv`, `data/`, `external/SOURCES.md`, `slides/MEDINE_deck.pdf`, `video/VIDEO_PACKAGE.md`. For figures, cite the proof id P1/P1b/P2/P3/P4/P5/P6 and method. For external factors, cite original World Bank/WHO/NHS sources. No DOI is claimed.

---

*Team MEDINE · 10Alytics Global Hackathon 2026 · synthetic data, modelled not real evidence.*
