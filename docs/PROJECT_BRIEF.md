# MEDINE — Project Brief

**Predictive Healthcare Liquidity & Dispatch Network**

*10Alytics Global Hackathon 2026 · Track 1: Health · SDG 3 (Good Health) & SDG 12 (Responsible Consumption)*

---

## 1. One line

> **Every other dashboard shows you what is already wasted. MEDINE shows you what is
> about to be wasted, and where to send it.**

## 2. The problem

A regional health authority comes out of the pandemic with a worse emergency
department, an elective waiting list that never cleared, a burnt-out workforce,
regions that cannot absorb demand sitting next to regions with idle capacity, and
a board asking one question:

**"Why are we still behind, and what do we do about it?"**

The dataset describes 32 countries and 212 health regions across 28 quarters. It
proves the damage. It does not answer the board's question. Neither does a chart.

## 3. The insight that makes this different

I tested the data before designing anything. That test produced the whole design:

| Metric | Pre-pandemic → post-pandemic | Cross-country spread |
|---|---|---|
| ED 4-hour compliance | fell a **common −10.72 points**; country declines span −17.8 to −6.6 | residual SD 2.7 pts |
| Elective wait | recovered in Norway (−0.02 wks), fell apart in France (+7.81 wks) | SD 2.0 wks |

The dataset bundles **two different things** together:

- a **shared shock** that hit all 32 countries (nobody controlled it), and
- a **country-specific residual** that separates the recovered from the stuck
  (this is where management action lives).

Almost every team will average those together, build a league table, rank one
country worst, and stop. MEDINE separates them first. That single move is the
competitive edge.

One trap to avoid: because the common shock is a constant added to every
country, "share of cross-country variance explained by the shock" is always
exactly 100% — it is a tautology, not a finding. The honest descriptor is the
**spread of the residuals** (SD 2.7 pts on ED care), and it is what the report
and app both publish.

## 4. What MEDINE does — the four required areas

### Capacity — separate the unavoidable from the fixable
Subtract each country's common shock from its own change. What remains is its
residual: the part attributable to how *that* system responded. A raw −13-point
fall is not actionable; a +7-point residual is.

### Supply availability — demand versus the capacity to serve it
The pack has **no stock, batch or inventory columns**, so supply is modelled
honestly instead of faked. For every one of the 212 regions MEDINE builds two
composite indices from columns that *do* exist — a **demand index**
(respiratory illness + cardiovascular + diabetes + cancer) and a **capacity
index** (ICU headroom + ED throughput + beds + clinicians per 1,000). The gap
between them, `coverage_gap`, is the modelled proxy for supply stress. Every
output is labelled *modelled*, never *measured*.

### Procurement — the spend required to close the gap
Because there are no purchase records, procurement is framed as the **cost to
close the supply gap**, at one stated unit cost, not invented invoices.
`est_cost_usd = (population/1,000) × coverage_gap × unit_cost`. The output is a
ranked procurement priority list: where each dollar buys the most coverage.

### Wastage and environmental impact — a documented model
No environmental columns exist. Waste is modelled as avoidable bed-days against
each country's income-cohort best practice (15th percentile, global fallback for
small cohorts), with an explicit **addressable fraction of 0.50**, annualised.
Carbon uses **two real, cited NHS factors** — 37.9 kgCO2e per low-intensity
(general ward) bed-day and 89.5 kgCO2e high-intensity (ICU) — so a waiting-list
bed-day is never priced the same as an ICU bed-day.

### Dispatch — MEDINE's core idea, on real columns
Within each country, the most supply-stressed region is matched to the most idle
region with spare capacity. The transfer is the smaller of the stressed region's
unmet demand and the idle region's headroom. This is a **coordination
recommendation**, computed from observed demand and capacity — not a transfer
order. A human decides. Nothing moves on its own.

## 5. Prescription, not description

A constrained allocation algorithm takes the authority's budget and distributes
it across levers — nursing hours, beds, discharge pathways — to maximise patients
served while cutting avoidable bed-days, cost and CO2e. The board moves a slider
and the plan changes.

Ranking countries is descriptive. **This is prescriptive.**

## 6. Who it is for

A **regional health authority board** making procurement, capacity and
sustainability decisions. Every finding carries a number and a stated method,
because the brief demands it and because a board will not act on anything else.

## 7. Why it beats a dashboard

| | A dashboard | MEDINE |
|---|---|---|
| Question | What happened? | What is still fixable, and where? |
| Comparison | Raw league table | Structurally matched peers |
| Output | A chart | A ranked, costed intervention plan |
| Supply | Not addressed | Demand-vs-capacity index, labelled modelled |
| Procurement | Missing | Cost-to-close-gap priority list |
| Waste | Not addressed | Bed-days → USD → kgCO2e, cited factors |
| Environment | Missing | Per-bed-day carbon, differentiated by intensity |
| Method | Implied | Stated in the interface and the report |

## 8. Deliverables

Each has a different job, so each carries a different slice of one story.

| Deliverable | Its job | Must carry |
|---|---|---|
| **Report** | The graded analytical artefact | Executive summary, quantified findings, method notes, recommendations, references |
| **Live demo** | Wins the room | Scorecard, peer view, procurement list, dispatch board, budget slider |
| **Video** | Wins public votes 30 Nov–4 Dec | ~2 min, the insight up front, the app visibly working |
| **Slides** | Structures the pitch | Problem → insight → demo → impact → limits |

**Voting:** 1,000 points per voter across 1–3 teams. The video and app link are
what travel. The report wins the judges; the video clears the shortlist.

## 9. Under the hood

**Data.** The supplied pack as a DuckDB star schema: `fact_health_performance`
(5,936 rows) and `fact_workforce` (1,484) around `country`, `date` and
`health_system` (212 regions) dimensions. Zero nulls, verified.

**External data.** Every outside value cited with source, URL, year and retrieval
date in `external/SOURCES.md`. Live World Bank / WHO Indicators API: 32 countries
× 6 indicators, 383 values, zero gaps.

**Algorithms** (`src/algorithms.py` + `src/metrics.py`), each with assumptions
written down:

1. Shock decomposition — common shock vs country residual
2. Peer matching — k-NN on z-scored structural covariates (GDP logged)
3. Change-point detection — exact binary segmentation
4. Recovery-from-peak — each region's own post-peak trajectory
5. Anomaly scan — robust MAD z-scores (4.5 threshold, +5% relative guard)
6. Breach-risk forecasting — OLS trend with normal tail probability
7. Budget allocation — greedy marginal return with diminishing returns
8. Supply index — demand-vs-capacity composite (z-scored, min-max scaled)
9. Redistribution — region pairing, stressed to idle, within country

## 10. Honest limitations

Owned before a judge finds them. This is also exactly what the brief asks for:
*"a clear statement of how you measured it."*

1. **The dataset is synthetic.** Simulated for this training challenge. Stated on
   every output.
2. **Supply availability is modelled, not measured.** No stock records exist in
   this pack. The index is relative across the 212 regions, not an absolute
   stock level.
3. **No procurement or cost-of-goods data.** Procurement is the cost to close a
   modelled gap, not reconciled invoices.
4. **No environmental columns.** Carbon is a model on published emission factors,
   applied uniformly, reported as a range.
5. **ICU beds are inferred** at 5% of total beds. Every ICU figure inherits it —
   so it is a slider, not a constant.
6. **Allocation uses observational elasticities, not trial effects.** A
   prioritisation heuristic; it ranks options, it does not promise outcomes.

## 11. Phase 2 concept (labelled, not shipped)

The drug-expiry alerting and drone-resupply screens are **concept art** for a
future phase where the authority's own inventory and logistics feeds are
connected. They are watermarked as concept and carry no claim on this dataset,
which contains no inventory fields.

## 12. Build plan to submission

**28 Nov (evening)** — data layer, algorithms, external data, supply/procurement
layer, Streamlit app ✅

**29 Nov** — report, slides, record the demo video, polish the repo.

**30 Nov** — submit, launch the voting push.

**Team of three, natural split:** (1) data and algorithms, (2) app and video,
(3) report and pitch. This brief is the shared source of truth so all three
stories stay one story.
