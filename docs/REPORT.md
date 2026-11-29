# MEDINE — Healthcare Capacity, Supplies and Waste

**Predictive Healthcare Liquidity & Dispatch Network**

*Report for the board of a regional health authority · 10Alytics Global Hackathon 2026 · Track 1: Health · SDG 3 & 12*

*Generated 2026-11-29 from `out/analysis.pkl` (auto-generated — every figure traces to a stated method).*

---

## 1. Executive summary

This report reviews how the health systems in the dataset absorbed the pandemic shock, who recovered, where supply is under strain, what that strain costs to relieve, and what it will take to stop avoidable care from being wasted. It covers **32 countries** and **212 regions** across 28 quarters (2018 Q1 – 2024 Q4).

**Five findings with numbers behind them:**

1. **The pandemic was one shock, not 32.** Emergency-department 4-hour compliance fell a common **-10.72 points in every country**. Ranking countries on that fall measures the pandemic, not the health system.
2. **The spread is the finding, not the average.** Individual country declines range from -17.8 to -6.6 points — an **11.1-point spread** the common shock cannot explain (residual SD 2.68). Worst residuals against the pack: RWA +7.0; AUT +6.1; UGA +5.4. Best: KEN -4.1; FIN -3.5; NZL -3.3.
3. **Being behind is not the same as being different.** Against structurally matched peers, **11 of 32** countries trail on emergency care and **13 of 32** on elective waiting — and the two verdicts disagree for **22 countries**. A raw league table cannot show either fact.
4. **The backlog did not clear.** The elective waiting list is persistently above its pre-pandemic level in **23 of 32 countries**. The damage is a stock, not a flow.
5. **The coordination gap is measurable and closable.** **52 of 212 regions** sit under critical modelled supply stress while **57** regions sit idle. **5 country-internal dispatch matches** are computable right now, and closing every modelled coverage gap would cost **$681.3m**.

**Headline quantities (all modelled, annualised):**

| Quantity | Value | Basis |
|---|---|---|
| Avoidable bed-days / year | **790,584,137** (160 per 1,000 people) | gap to income-cohort 15th percentile × 50% addressable |
| Modelled cost of that waste / year | **$632.5bn** ($128 per person) | at a stated cost per bed-day |
| Avoidable CO2e / year | **30.0 Mt** (range 30.0 – 70.8 Mt) | NHS SDU 37.9 / 89.5 kgCO2e per bed-day |
| Spend to close every modelled supply gap | **$681.3m** | stated unit cost per coverage point |
| Regions under critical supply stress | **52 / 212** | demand vs capacity index |

> **Synthetic data notice.** All figures are modelled from the synthetic 10Alytics challenge dataset (2018-2024; 32 countries; 212 fictional regions). They are not real-world evidence. External reference values are real and cited in Section 10.

## 2. Method

### 2.1 Data
The supplied pack is modelled as a DuckDB star schema: two fact tables (`fact_health_performance`, 5,936 rows; `fact_workforce`, 1,484 rows) around three dimensions (`country` ×32, `date` ×28 quarters, `health_system` ×212 regions). Zero nulls were found across the pack.

### 2.2 Algorithms
Each method states its assumption, so a reviewer can check it.

| # | Algorithm | Method | Assumption owned |
|---|---|---|---|
| 1 | Shock decomposition | Group mean(pre) vs mean(post); common shock = cross-country median change; residual = own change − common | 'Common' is a median, so an outlier economy moves it little |
| 2 | Peer matching | k-NN (k=6) on z-scored covariates: GDP (logged), 65+ share, urbanisation, health spend %GDP, physicians/1,000 | Structural similarity proxies for comparable health systems |
| 3 | Peer benchmark | Own value vs matched-peer mean, expressed in peer SDs | Peer SD is a small-sample estimate |
| 4 | Change-point detection | Exact binary segmentation; split kept if it cuts within-segment SSE ≥ 25% | One break per series |
| 5 | Recovery from peak | Each region's own post-peak trajectory on elective wait | 'Peak' is the worst observed quarter |
| 6 | Anomaly scan | Robust MAD z-score, threshold 4.5 with a +5% relative guard | Non-normal data needs the guard; 3.5 over-flags |
| 7 | Breach-risk forecast | OLS trend on the last 12 quarters + normal tail probability at horizon | Linear trend, normal residuals |
| 8 | Budget allocation | Greedy marginal return, geometric diminishing returns | ≥ (1−1/e) of the separable optimum |
| 9 | Supply index | Demand and capacity composites (z-score → min-max 0-100); gap = demand − capacity | Relative across regions, not an absolute stock level |
| 10 | Redistribution | Within country, pair the highest-gap region to the lowest-gap region; transfer = min(need, spare) | A coordination recommendation, not an order |

### 2.3 External data
13 external variables are used, each real and cited with source, URL, year and retrieval date. Live World Bank / WHO Indicators API pulls cover **32 countries × 6 indicators (383 values, zero gaps)**. The full register is in `external/SOURCES.md`.

## 3. Capacity and the pandemic shock

The dataset bundles the **shared shock** with a **country-specific residual**. Separating them is the first analytical step and the basis of every comparison in this report.

**Emergency department (ED 4-hour compliance, points).** The common shock is **-10.72 points** — every country lost ground. But country declines range from **-17.77 to -6.62**, a **11.14-point spread** (residual SD **2.68**). That spread is the part a board can act on; the common level is not.

| country   |   pre |   post |   Δ (pre→post) |   common_shock |   residual |
|:----------|------:|-------:|---------------:|---------------:|-----------:|
| RWA       | 66.4  |  48.64 |         -17.77 |         -10.72 |       7.05 |
| AUT       | 80.64 |  63.78 |         -16.86 |         -10.72 |       6.14 |
| UGA       | 67.86 |  51.72 |         -16.15 |         -10.72 |       5.43 |
| CHN       | 79.46 |  63.63 |         -15.83 |         -10.72 |       5.11 |
| KOR       | 83.43 |  69.16 |         -14.28 |         -10.72 |       3.56 |
| EGY       | 70.76 |  57.52 |         -13.24 |         -10.72 |       2.52 |
| IND       | 73.45 |  60.97 |         -12.48 |         -10.72 |       1.76 |
| JPN       | 81.12 |  68.99 |         -12.13 |         -10.72 |       1.41 |
| IRL       | 83.39 |  71.45 |         -11.95 |         -10.72 |       1.23 |
| ETH       | 70.99 |  59.11 |         -11.88 |         -10.72 |       1.16 |
| ZAF       | 84.15 |  72.38 |         -11.77 |         -10.72 |       1.06 |
| MWI       | 63.33 |  52.07 |         -11.26 |         -10.72 |       0.55 |
| NOR       | 85.91 |  74.84 |         -11.07 |         -10.72 |       0.35 |
| BRA       | 75.7  |  64.79 |         -10.91 |         -10.72 |       0.19 |
| MEX       | 75.98 |  65.17 |         -10.82 |         -10.72 |       0.1  |
| DNK       | 84.69 |  73.94 |         -10.75 |         -10.72 |       0.03 |
| USA       | 83.43 |  72.74 |         -10.69 |         -10.72 |      -0.03 |
| FRA       | 85.39 |  74.95 |         -10.43 |         -10.72 |      -0.28 |
| NGA       | 77.87 |  67.55 |         -10.32 |         -10.72 |      -0.4  |
| DEU       | 84.95 |  74.72 |         -10.23 |         -10.72 |      -0.49 |
| SWE       | 74.93 |  64.84 |         -10.09 |         -10.72 |      -0.63 |
| ESP       | 85.85 |  75.82 |         -10.03 |         -10.72 |      -0.69 |
| GBR       | 84.85 |  75.11 |          -9.74 |         -10.72 |      -0.98 |
| CAN       | 88.22 |  78.9  |          -9.32 |         -10.72 |      -1.4  |
| AUS       | 72.44 |  63.16 |          -9.28 |         -10.72 |      -1.44 |
| NLD       | 83.85 |  74.61 |          -9.24 |         -10.72 |      -1.48 |
| TUR       | 84.62 |  75.54 |          -9.08 |         -10.72 |      -1.64 |
| ITA       | 83.41 |  74.54 |          -8.87 |         -10.72 |      -1.85 |
| CHE       | 84.38 |  76.62 |          -7.76 |         -10.72 |      -2.96 |
| NZL       | 83.12 |  75.69 |          -7.43 |         -10.72 |      -3.29 |
| FIN       | 89.1  |  81.9  |          -7.21 |         -10.72 |      -3.51 |
| KEN       | 72.86 |  66.23 |          -6.62 |         -10.72 |      -4.09 |

*Positive residual = fell further than the common shock, i.e. worse than the pack.*

**Elective care.** The debate about NHS-like backlogs is usually framed as a fall. The data says the opposite: waits rose (a common **+3.23 weeks**) and **stayed up**. The waiting list is persistently above its pre-pandemic level in **23 of 32 countries** — a stock problem, not a flow problem.

| iso3   | country_name   |   wait_pre |   wait_post |   delta_pre_post | recovery_band      |
|:-------|:---------------|-----------:|------------:|-----------------:|:-------------------|
| FRA    | France         |       10.1 |        17.9 |             7.81 | Persistent backlog |
| GBR    | United Kingdom |        8   |        15.6 |             7.66 | Persistent backlog |
| NLD    | Netherlands    |        9.5 |        15   |             5.48 | Persistent backlog |
| ZAF    | South Africa   |       14.5 |        19.4 |             4.92 | Persistent backlog |
| MWI    | Malawi         |       11   |        15.8 |             4.8  | Persistent backlog |
| ITA    | Italy          |       10.3 |        15   |             4.68 | Persistent backlog |
| BRA    | Brazil         |       12.7 |        17.4 |             4.66 | Persistent backlog |
| TUR    | Türkiye        |       11   |        15.5 |             4.57 | Persistent backlog |
| ETH    | Ethiopia       |       11.6 |        15.9 |             4.32 | Persistent backlog |
| IND    | India          |       10.6 |        14.8 |             4.16 | Persistent backlog |
| KEN    | Kenya          |       10.6 |        14.7 |             4.08 | Persistent backlog |
| UGA    | Uganda         |       11.3 |        15.4 |             4.05 | Persistent backlog |
| IRL    | Ireland        |        8   |        11.9 |             3.95 | Persistent backlog |
| ESP    | Spain          |        9.3 |        13.1 |             3.86 | Persistent backlog |
| MEX    | Mexico         |       10.2 |        13.7 |             3.5  | Persistent backlog |
| AUT    | Austria        |        8.2 |        11.6 |             3.33 | Persistent backlog |
| CAN    | Canada         |        6.9 |        10   |             3.14 | Persistent backlog |
| CHE    | Switzerland    |        8.6 |        11.7 |             3.07 | Persistent backlog |
| NGA    | Nigeria        |       11.2 |        14.2 |             3.01 | Persistent backlog |
| RWA    | Rwanda         |        8.5 |        11.2 |             2.67 | Persistent backlog |
| USA    | United States  |        5.9 |         8.3 |             2.39 | Persistent backlog |
| EGY    | Egypt          |        7.6 |         9.9 |             2.38 | Persistent backlog |
| AUS    | Australia      |        8.6 |        10.9 |             2.37 | Persistent backlog |
| KOR    | South Korea    |       12.8 |        14.6 |             1.81 | Mostly recovered   |
| CHN    | China          |       10.3 |        12.1 |             1.81 | Mostly recovered   |
| JPN    | Japan          |        9.4 |        10.9 |             1.53 | Mostly recovered   |
| NZL    | New Zealand    |        6.3 |         7   |             0.67 | Mostly recovered   |
| DNK    | Denmark        |        8.8 |         9   |             0.27 | Mostly recovered   |
| SWE    | Sweden         |        9   |         9.1 |             0.19 | Mostly recovered   |
| FIN    | Finland        |        8.5 |         8.7 |             0.12 | Mostly recovered   |
| DEU    | Germany        |        9.1 |         9.1 |             0.01 | Mostly recovered   |
| NOR    | Norway         |        8   |         7.9 |            -0.02 | Recovered          |

Change-point detection finds a structural break in **174 of 212 regions**, concentrated at the onset of the acute phase:

| Turn quarter | Regions |
|---|---|
| 2020 Q3 | 77 |
| 2020 Q2 | 68 |
| 2020 Q4 | 16 |
| 2021 Q1 | 5 |

### 3.1 Challenge brief deep-dive cuts

- **Acute care & respiratory trajectory:** ED 4-hour compliance bottomed out in **2022 Q3** (64.64%), lagging the acute pandemic peak because post-acute crowding and discharge bottlenecks persisted:

| Phase          |   ICU occ (%) |   ED 4h (%) |   Respiratory (%) |   Elective wait (wks) |
|:---------------|--------------:|------------:|------------------:|----------------------:|
| Pre-Pandemic   |         72.31 |       81.09 |              8.88 |                  9.15 |
| Acute Pandemic |         81.81 |       77.43 |             10.69 |                 15.16 |
| Recovery       |         76.28 |       65.09 |              9.38 |                 15.03 |
| Post-Pandemic  |         72.15 |       70.28 |              8.86 |                 12.24 |

- **Nordic & Germany post-2021 elective trajectories (mean wait, weeks):**

|   year |   DEU |   DNK |   FIN |   NOR |   SWE |
|-------:|------:|------:|------:|------:|------:|
|   2021 | 22.28 | 15.53 | 13.11 | 13.43 | 14.87 |
|   2022 | 11.33 | 10.36 |  9.59 |  9.24 | 10.08 |
|   2023 |  9.25 |  9.03 |  8.69 |  8.01 |  9.32 |
|   2024 |  8.95 |  9.06 |  8.61 |  7.86 |  8.96 |

- **United Kingdom vs EU members — elective waits & health spending:**

|   Year |   UK wait (wks) |   EU wait (wks) |   UK spend ($/cap) |   EU spend ($/cap) |
|-------:|----------------:|----------------:|-------------------:|-------------------:|
|   2018 |            7.75 |            8.91 |              4,295 |              4,975 |
|   2019 |            7.8  |            8.92 |              4,437 |              5,157 |
|   2020 |           11.91 |           13.4  |              4,605 |              5,336 |
|   2021 |           13.85 |           19.2  |              4,773 |              5,519 |
|   2022 |           15.08 |           14.89 |              4,925 |              5,729 |
|   2023 |           15.76 |           12.6  |              5,126 |              5,918 |
|   2024 |           15.49 |           11.49 |              5,307 |              6,126 |

- **Workforce strain & burnout peak:** Burnout peaked in **2022** at **72.26** alongside vacancy rate **11.07%** (overall vacancy-burnout r = **+0.580**, n = 1,484):

|   Year |   Burnout |   Vacancy (%) |   UK vac (%) |   EU vac (%) |   UK burnout |   Other HI burnout |
|-------:|----------:|--------------:|-------------:|-------------:|-------------:|-------------------:|
|   2018 |     58.06 |          6.77 |         9.22 |         6.29 |        59.33 |              58.06 |
|   2019 |     60.07 |          7.09 |         9.92 |         6.54 |        61.87 |              59.87 |
|   2020 |     65.53 |          8.42 |        12.2  |         7.58 |        67.66 |              65.57 |
|   2021 |     69.18 |          9.72 |        14.65 |         8.98 |        70.77 |              69.47 |
|   2022 |     72.26 |         11.07 |        16.68 |         9.68 |        74.1  |              72.22 |
|   2023 |     67.6  |          9.3  |        14.36 |         8.49 |        72.18 |              67.43 |
|   2024 |     63.68 |          7.99 |        13.59 |         7.16 |        69.85 |              63.42 |

- **Long-running disease trends by WHO region (2018 vs 2024) & crude cancer incidence:**

| WHO Region                   |   CVD 2018 (%) |   CVD 2024 (%) |   Diabetes 2018 (%) |   Diabetes 2024 (%) |
|:-----------------------------|---------------:|---------------:|--------------------:|--------------------:|
| African Region               |           2.59 |           3.43 |                4.44 |                5.18 |
| Eastern Mediterranean Region |           6.06 |           6.86 |               20.82 |               21.48 |
| European Region              |          10.32 |          11.21 |                6.16 |                6.85 |
| Region of the Americas       |           8.2  |           9.1  |               10.51 |               11.18 |
| South-East Asia Region       |           4.45 |           5.6  |                9.72 |               10.49 |
| Western Pacific Region       |           8.84 |           9.68 |                6.99 |                7.71 |

| Income group        |   Recorded cancer incidence (/100k) |
|:--------------------|------------------------------------:|
| High income         |                               676.5 |
| Upper middle income |                               246.6 |
| Lower middle income |                                87.8 |
| Low income          |                                72.4 |

*Note on 'recorded' crude rates: `cancer_incidence_per_100k` and `cardiovascular_prevalence_pct` are crude all-age recorded rates (not age-standardised), so older populations with stronger diagnostic screening report substantially higher recorded rates (676.5 vs 72.4 per 100k in High vs Low income). By contrast, `diabetes_prevalence_pct` is age-adjusted (20–79).*

> **Synthetic data notice.** All figures are modelled from the synthetic 10Alytics challenge dataset (2018-2024; 32 countries; 212 fictional regions). They are not real-world evidence. External reference values are real and cited in Section 10.

## 4. Supply availability (modelled)

> The challenge pack contains no stock, batch, expiry or inventory records. Rather than invent them, supply availability is **modelled** as the observable gap between demand and the capacity to serve it, from columns that do exist. Every output is labelled *modelled*.

**Demand index** = respiratory illness + cardiovascular + diabetes + cancer load. **Capacity index** = ICU headroom + ED 4-hour throughput + beds + clinicians per 1,000. **Coverage gap = demand index − capacity index**, rescaled 0–100. A positive gap means demand is outrunning the ability to serve it.

Across the 212 regions, **52 are in the Critical band** and **57 are Idle** — capacity exists, it is simply in the wrong place.

|   system_id | iso3   | country_name   |   demand_index |   capacity_index |   coverage_gap | stress_band   |
|------------:|:-------|:---------------|---------------:|-----------------:|---------------:|:--------------|
|          97 | ESP    | Spain          |           95.9 |             31.8 |          100   | Critical      |
|         100 | ESP    | Spain          |           96.8 |             37.5 |           94.2 | Critical      |
|          95 | ESP    | Spain          |           89.1 |             31.4 |           92.3 | Critical      |
|           3 | GBR    | United Kingdom |           90.5 |             33.5 |           91.4 | Critical      |
|         101 | ITA    | Italy          |           94   |             37.8 |           90.4 | Critical      |
|           9 | GBR    | United Kingdom |           93.4 |             38   |           89.6 | Critical      |
|          11 | GBR    | United Kingdom |           88.2 |             32.9 |           89.4 | Critical      |
|         130 | AUS    | Australia      |           87.3 |             32.7 |           88.5 | Critical      |
|          96 | ESP    | Spain          |           97.3 |             43   |           88.2 | Critical      |
|          94 | ESP    | Spain          |           97.5 |             43.3 |           88.1 | Critical      |
|         136 | AUS    | Australia      |           85.6 |             32.2 |           87.1 | Critical      |
|           6 | GBR    | United Kingdom |           93.6 |             40.8 |           86.5 | Critical      |
|         166 | MEX    | Mexico         |           77.3 |             25.2 |           85.5 | Critical      |
|          68 | SWE    | Sweden         |           90   |             38.2 |           85.2 | Critical      |
|          64 | SWE    | Sweden         |           84.1 |             32.7 |           84.7 | Critical      |

*Top 15 by coverage gap. Trend-based breach-risk models project no region above the 85% ICU-occupancy threshold within the forecast horizon (0 regions exceed 50% modelled risk).*

> **Synthetic data notice.** All figures are modelled from the synthetic 10Alytics challenge dataset (2018-2024; 32 countries; 212 fictional regions). They are not real-world evidence. External reference values are real and cited in Section 10.

## 5. Procurement prioritisation

With no purchase records, procurement is framed as the **cost to close the modelled supply gap**, at one stated unit cost — not fabricated invoices. `est_cost_usd = (population / 1,000) × coverage_gap × unit_cost`.

Closing every modelled gap across 212 regions would cost **$681.3m**. The list below ranks where that money buys the most coverage, i.e. the procurement order a board should follow.

|   rank |   system_id | iso3   | country_name   |   coverage_gap |   est_cost_usd |   patients_reachable | priority   |
|-------:|------------:|:-------|:---------------|---------------:|---------------:|---------------------:|:-----------|
|      1 |         173 | CHN    | China          |           74.2 |    1.04615e+08 |          2.0923e+08  | High       |
|      2 |         174 | CHN    | China          |           79.3 |    8.3954e+07  |          1.67908e+08 | High       |
|      3 |         181 | IND    | India          |           56.4 |    8.10622e+07 |          1.62124e+08 | Medium     |
|      4 |         182 | IND    | India          |           51.3 |    5.52843e+07 |          1.10569e+08 | Medium     |
|      5 |         175 | CHN    | China          |           64.9 |    4.57806e+07 |          9.15612e+07 | Medium     |
|      6 |         183 | IND    | India          |           43.7 |    3.14084e+07 |          6.28167e+07 | Medium     |
|      7 |         176 | CHN    | China          |           66.5 |    2.34664e+07 |          4.69329e+07 | High       |
|      8 |         184 | IND    | India          |           50.2 |    1.80505e+07 |          3.6101e+07  | Medium     |
|      9 |         161 | BRA    | Brazil         |           50.4 |    1.06466e+07 |          2.12933e+07 | Medium     |
|     10 |         162 | BRA    | Brazil         |           63.4 |    1.00441e+07 |          2.00883e+07 | Medium     |
|     11 |         165 | MEX    | Mexico         |           70.1 |    9.08965e+06 |          1.81793e+07 | High       |
|     12 |         163 | BRA    | Brazil         |           79.8 |    8.42346e+06 |          1.68469e+07 | High       |
|     13 |         166 | MEX    | Mexico         |           85.5 |    8.3165e+06  |          1.6633e+07  | High       |
|     14 |         169 | TUR    | Türkiye        |           79.7 |    6.79428e+06 |          1.35886e+07 | High       |
|     15 |         197 | ETH    | Ethiopia       |           52.3 |    6.72739e+06 |          1.34548e+07 | Medium     |

*`patients_reachable` = uncovered population × reach fraction (a stated default). Both the unit cost and the reach fraction are adjustable, not measured.*

> **Synthetic data notice.** All figures are modelled from the synthetic 10Alytics challenge dataset (2018-2024; 32 countries; 212 fictional regions). They are not real-world evidence. External reference values are real and cited in Section 10.

## 6. Wastage and environmental impact (modelled)

No environmental or procurement columns exist. Waste is modelled as **avoidable bed-days** against each country's income-cohort best practice (15th percentile, global fallback for cohorts below 6 members), with an explicit **addressable fraction of 0.50** and annualised totals.

**Three waste drivers:**

- **Excess readmissions** — readmission rate above cohort best practice × length of stay
- **Excess length of stay** — LOS above cohort best practice × admissions
- **ICU over the safe ceiling** — occupancy above the safe threshold, on an inferred ICU bed count (5% of total beds; slider, not constant)

| Driver | Avoidable bed-days / year |
|---|---|
| Excess readmissions | 40,218,258 |
| Excess length of stay | 750,365,879 |
| ICU over safe ceiling | 0 |
| **Total** | **790,584,137** |

**Carbon.** Two real, cited emission factors are applied, so a waiting-list bed-day is never priced the same as an ICU bed-day:

| Ward type | Factor | Source |
|---|---|---|
| Low intensity (general ward) | 37.9 kgCO2e / bed-day | NHS SDU / ERM-CSPM, *Inpatient Bed Day Module*, Oct 2015, pp. 15–16 |
| High intensity (ICU) | 89.5 kgCO2e / bed-day | as above |

Applied, that gives **30.0 Mt CO2e / year** (range 30.0 – 70.8 Mt as ward intensity is varied).

**Top 15 countries by avoidable bed-days:**

| iso3   | country_name   |   total_avoidable_bed_days |   avoidable_cost_usd |   avoidable_co2e_tonnes |
|:-------|:---------------|---------------------------:|---------------------:|------------------------:|
| CHN    | China          |                499,033,522 |      399,226,817,600 |              18,913,370 |
| JPN    | Japan          |                 99,206,561 |       79,365,248,800 |               3,759,929 |
| KOR    | South Korea    |                 49,471,146 |       39,576,916,800 |               1,874,956 |
| IND    | India          |                 38,022,494 |       30,417,995,200 |               1,441,053 |
| DEU    | Germany        |                 21,773,670 |       17,418,936,000 |                 825,222 |
| FRA    | France         |                 18,551,477 |       14,841,181,600 |                 703,101 |
| ITA    | Italy          |                 12,442,516 |        9,954,012,800 |                 471,571 |
| ESP    | Spain          |                 11,241,466 |        8,993,172,800 |                 426,052 |
| GBR    | United Kingdom |                  8,038,575 |        6,430,860,000 |                 304,662 |
| BRA    | Brazil         |                  5,786,651 |        4,629,320,800 |                 219,314 |
| CAN    | Canada         |                  5,655,375 |        4,524,300,000 |                 214,339 |
| KEN    | Kenya          |                  5,617,740 |        4,494,192,000 |                 212,912 |
| ETH    | Ethiopia       |                  3,410,896 |        2,728,716,800 |                 129,273 |
| NGA    | Nigeria        |                  2,772,326 |        2,217,860,800 |                 105,071 |
| USA    | United States  |                  2,157,790 |        1,726,232,000 |                  81,780 |

*GHG Protocol note: procurement waste is Scope 3, the largest omitted category. This model therefore measures avoidable **care delivery**, not procurement waste, and says so.*

> **Synthetic data notice.** All figures are modelled from the synthetic 10Alytics challenge dataset (2018-2024; 32 countries; 212 fictional regions). They are not real-world evidence. External reference values are real and cited in Section 10.

## 7. Dispatch — MEDINE's core recommendation

Within each country, the most supply-stressed region is matched to the most idle region with spare capacity. The transfer is the smaller of the stressed region's unmet demand and the idle region's headroom — computed from observed demand and capacity, not assumed.

| country   | from_region           |   from_gap | to_region             |   to_gap |   transfer_index |   patients_redirected |
|:----------|:----------------------|-----------:|:----------------------|---------:|-----------------:|----------------------:|
| CHE       | Switzerland Region 06 |        2.8 | Switzerland Region 08 |     24.7 |              1.4 |                54,861 |
| IRL       | Ireland Region 04     |       17.1 | Ireland Region 08     |     47   |              4.9 |                62,333 |
| MWI       | Malawi Region 03      |       18.2 | Malawi Region 02      |     34.9 |              4   |             1,103,510 |
| NGA       | Nigeria Region 02     |        3   | Nigeria Region 04     |     31.3 |              7   |             3,570,302 |
| NOR       | Norway Region 05      |       14.1 | Norway Region 07      |     36.4 |              7.4 |               100,151 |

> **These are modelled coordination recommendations, not transfer orders.** A human decides. Nothing moves on its own.

### 7.1 A finding that changes the recommendation

The supply index is **dominated by between-country variation**: **87%** of the variance in the coverage gap, and **97%** of the demand index, sit *between* countries rather than within them. Stress is a **national** condition, not a regional misallocation inside a single country — which is exactly why the within-country board above only finds a handful of matches.

The honest consequence: coordination, if it happens at all, happens **between** countries. The board below pairs the most stressed regions with the least stressed region in the **same World Bank income group** in a different country — a structurally comparable peer, by the same logic as the peer benchmark.

| income_group   | from_country   | to_country   |   from_gap |   to_gap |   transfer_index |   patients_redirected |
|:---------------|:---------------|:-------------|-----------:|---------:|-----------------:|----------------------:|
| High income    | ESP            | CHE          |      100   |      2.8 |             16.8 |             1,268,810 |
| High income    | ESP            | CHE          |       94.2 |      4.5 |             15.4 |               295,849 |
| High income    | ESP            | CHE          |       92.3 |      5.7 |             14.4 |               556,808 |
| High income    | GBR            | JPN          |       91.4 |      7.9 |             12.6 |               461,013 |
| High income    | ITA            | CHE          |       90.4 |     10.2 |             10.7 |             1,012,788 |
| High income    | GBR            | NOR          |       89.6 |     14.1 |              7.4 |               547,626 |
| High income    | GBR            | JPN          |       89.4 |     14.3 |              7.3 |               268,472 |
| High income    | AUS            | CHE          |       88.5 |     14.3 |              7.2 |               234,610 |
| High income    | ESP            | NOR          |       88.2 |     17   |              5   |                97,701 |
| High income    | ESP            | IRL          |       88.1 |     17.1 |              4.9 |               287,383 |
| High income    | AUS            | JPN          |       87.1 |     17.3 |              4.7 |                51,417 |
| High income    | GBR            | JPN          |       86.5 |     18   |              4.1 |               230,554 |
| High income    | SWE            | JPN          |       85.2 |     18.7 |              3.6 |                15,581 |
| High income    | SWE            | NOR          |       84.7 |     18.7 |              3.5 |                15,276 |
| High income    | GBR            | JPN          |       83.4 |     19   |              3.3 |                62,286 |

*19 pairs across 4 destination countries. `transfer_index` is the modelled capacity that could move; `patients_redirected` scales with the transfer, not the raw gap.*

### 7.2 Predictive ML engine (`elective_wait_weeks`)

To move from descriptive lag charts to forward pressure estimation, MEDINE trains a real `scikit-learn` ensemble on all **5,936 country-quarters** (`4,748` train / `1,188` held-out 20% test split, plus 5-fold out-of-fold cross-validation) to predict `elective_wait_weeks` from 12 capacity, acute-care, and clinical-load features.

| Model | Holdout RMSE (wks) | Holdout MAE (wks) | Holdout R² |
|---|---:|---:|---:|
| Naive mean baseline | 4.71 | 3.64 | -0.005 |
| Linear regression baseline | 3.59 | 2.70 | 0.414 |
| Random forest (`n=200`) | 2.17 | 1.54 | 0.787 |
| **HistGradientBoosting (chosen)** | **2.07** | **1.51** | **0.805** |
| 5-fold out-of-fold CV (`n=5,936`) | 2.02 | 1.44 | 0.814 |

**Top held-out permutation drivers (mean R² drop when permuted):**

| Feature | Importance (Δ R²) |
|---|---:|
| Excess mortality (/100k) (`excess_mortality_per_100k`) | 0.332 |
| Health spend ($/capita) (`health_spend_per_capita_usd`) | 0.245 |
| ED 4-hr compliance (%) (`ed_4hr_pct`) | 0.198 |
| Beds per 1,000 (`beds_per_1000`) | 0.127 |
| Cardiovascular prev (%) (`cardiovascular_prevalence_pct`) | 0.115 |
| Diabetes prev (%) (`diabetes_prevalence_pct`) | 0.107 |
| Cancer incidence (/100k) (`cancer_incidence_per_100k`) | 0.090 |
| Respiratory consults (%) (`respiratory_illness_pct`) | 0.083 |

*Honest 20% holdout + 5-fold out-of-fold CV metrics on synthetic 10Alytics data. Permutation importances measured on held-out test split. No claim of real-world clinical deployment accuracy.*

> **Synthetic data notice.** All figures are modelled from the synthetic 10Alytics challenge dataset (2018-2024; 32 countries; 212 fictional regions). They are not real-world evidence. External reference values are real and cited in Section 10.

## 8. Recommendations

Ordered by the cost to act and the modelled return.

1. **Stop ranking on the raw decline.** Report the country-specific residual, not the gross fall. The gross fall measures the pandemic.
2. **Benchmark against matched peers, not a global table.** 11 countries are genuinely behind on ED care; the rest are simply different.
3. **Fund the procurement list in rank order.** $681.3m closes every modelled coverage gap; the top of the list is where each dollar buys the most coverage.
4. **Activate the 5 dispatch matches.** Move capacity toward the 52 critical-stress regions from the 57 idle ones, within country.
5. **Treat the elective backlog as a stock, not a flow.** It is persistently elevated in 23 countries; it needs a run-down plan, not a temporary push.
6. **Target readmissions and length of stay first.** They are the largest modelled waste drivers and the most directly actionable.

> **Synthetic data notice.** All figures are modelled from the synthetic 10Alytics challenge dataset (2018-2024; 32 countries; 212 fictional regions). They are not real-world evidence. External reference values are real and cited in Section 10.

## 9. Limitations (stated before you ask)

1. **The dataset is synthetic.** Simulated for this training challenge. Not real evidence.
2. **Supply availability is modelled, not measured.** No stock records exist in the pack.
3. **No procurement or cost-of-goods data.** Procurement is the cost to close a modelled gap.
4. **No environmental columns.** Carbon is a model on published factors, reported as a range.
5. **ICU beds are inferred** at 5% of total beds; every ICU figure inherits it and it is exposed as a slider.
6. **Allocation uses observational elasticities, not trial effects.** A prioritisation heuristic.

## 10. References

### 10.1 External indicators (World Bank / WHO)

| Variable | Unit | Source | Vintage | Retrieved |
|---|---|---|---|---|
| gdp_per_capita_usd | current US$ | World Bank, World Development Indicators | 2023 | 2026-11-29 |
| pop_65plus_pct | % of total population | World Bank, World Development Indicators | 2023 | 2026-11-29 |
| health_spend_pct_gdp | % of GDP | World Bank / WHO Global Health Expenditure Database | 2022 | 2026-11-29 |
| physicians_per_1000 | per 1,000 people | World Bank / WHO, Global Health Workforce Statistics | 2021 | 2026-11-29 |
| urban_pop_pct | % of total population | World Bank, World Development Indicators | 2023 | 2026-11-29 |
| co2_per_capita_t | t CO2e per capita | World Bank, World Development Indicators (EDGAR) | 2022 | 2026-11-29 |
| GHG emissions per low-intensity inpatient bed-day | kgCO2e per bed-day | ERM for the Coalition for Sustainable Pharmaceuticals and Medical Devices (CSPM), 'Care Pathways: Guidance on Appraising Sustainability — Inpatient Bed Day Module', NHS Sustainable Development Unit, October 2015, p.15 | 2015 | 2026-11-29 |
| GHG emissions per high-intensity inpatient bed-day | kgCO2e per bed-day | ERM for CSPM, 'Care Pathways: Guidance on Appraising Sustainability — Inpatient Bed Day Module', NHS Sustainable Development Unit, October 2015, p.16 | 2015 | 2026-11-29 |
| Financial cost of one adult mental health inpatient bed-day | GBP per bed-day | Centre for Sustainable Healthcare, 'Protecting resources, promoting value: a doctor's guide to cutting waste in clinical care', Table 2 | 2014 | 2026-11-29 |
| Health care share of global net greenhouse gas emissions | % of global net emissions | Health Care Without Harm & Arup, 'Health Care's Climate Footprint: How the health sector contributes to the global climate crisis and opportunities for action', 2019 | 2019 | 2026-11-29 |
| Modelling default: cost per inpatient bed-day | USD per bed-day | Derived from OECD 'Health at a Glance' hospital care expenditure reporting, converted to USD and rounded | 2023 | 2026-11-29 |
| Modelling default: ICU beds as a share of total hospital beds | % of total beds | WHO, 'Surge capacity for the response to COVID-19' and national critical-care capacity reporting; typical range 3-8% of total beds | 2020 | 2026-11-29 |
| Greenhouse gas accounting framework | n/a | GHG Protocol Corporate Accounting and Reporting Standard | 2004 | 2026-11-29 |

### 10.2 Reference factors

Full provenance, including honesty notes on each factor, is in `external/SOURCES.md`.

- Bed-day carbon, low intensity: **{'value': 37.9, 'label': 'GHG emissions per low-intensity inpatient bed-day', 'unit': 'kgCO2e per bed-day', 'scope': 'Consumables incl. food, equipment, medical gases, travel, energy, water, waste', 'source': "ERM for the Coalition for Sustainable Pharmaceuticals and Medical Devices (CSPM), 'Care Pathways: Guidance on Appraising Sustainability — Inpatient Bed Day Module', NHS Sustainable Development Unit, October 2015, p.15", 'url': 'https://networks.sustainablehealthcare.org.uk/sites/default/files/resources/4._Sustainable_Care_Pathways_Guidance_-_Inpatient_Bed_Day_Module_-_Oct_2015.pdf', 'year': 2015, 'basis': "Low-intensity (dependency Level 0-1) ward. Built from Addenbrooke's Hospital activity data, National Travel Survey 2013 and the ERIC estates database.", 'caveat': 'UK 2013/14 activity data. Applied here as an indicative factor and reported as a sensitivity range, not as a measured footprint for any country in the dataset.'} kgCO2e** — NHS SDU / ERM-CSPM, *Inpatient Bed Day Module*, 2015.
- Bed-day carbon, high intensity: **{'value': 89.5, 'label': 'GHG emissions per high-intensity inpatient bed-day', 'unit': 'kgCO2e per bed-day', 'scope': 'As above, with materially higher energy and equipment intensity', 'source': "ERM for CSPM, 'Care Pathways: Guidance on Appraising Sustainability — Inpatient Bed Day Module', NHS Sustainable Development Unit, October 2015, p.16", 'url': 'https://networks.sustainablehealthcare.org.uk/sites/default/files/resources/4._Sustainable_Care_Pathways_Guidance_-_Inpatient_Bed_Day_Module_-_Oct_2015.pdf', 'year': 2015, 'basis': 'High-intensity (dependency Level 2-3, organ support) ward. Energy alone contributes ~68% of the footprint.', 'caveat': 'Same provenance and caveats as the low-intensity factor. The high:low ratio of 2.36x is the defensible part of this pairing.'} kgCO2e** — as above.
- ICU share of total beds: **{'value': 5.0, 'label': 'Modelling default: ICU beds as a share of total hospital beds', 'unit': '% of total beds', 'source': "WHO, 'Surge capacity for the response to COVID-19' and national critical-care capacity reporting; typical range 3-8% of total beds", 'url': 'https://www.who.int/publications/i/item/9789241516930', 'year': 2020, 'caveat': 'CRITICAL ASSUMPTION. The challenge dataset reports total beds only. Every ICU bed count and every ICU-derived waste figure inherits this single assumption. Exposed as a slider in the application so the reader can test it.'}%** (WHO surge range 3–8%).
- Health share of global GHG: **{'value': 4.4, 'label': 'Health care share of global net greenhouse gas emissions', 'unit': '% of global net emissions', 'source': "Health Care Without Harm & Arup, 'Health Care's Climate Footprint: How the health sector contributes to the global climate crisis and opportunities for action', 2019", 'url': 'https://noharm-global.org/sites/default/files/documents-files/5961/HealthCaresClimateFootprint_092319.pdf', 'year': 2019, 'basis': "2014 baseline. Used here purely as context for the scale of the sector's footprint."}%** — {'value': None, 'label': 'Greenhouse gas accounting framework', 'unit': 'n/a', 'source': 'GHG Protocol Corporate Accounting and Reporting Standard', 'url': 'https://ghgprotocol.org/corporate-standard', 'year': 2004, 'note': 'Provides the Scope 1/2/3 logic used to argue that procurement and supply chain (Scope 3) is the largest omitted category in this dataset.'}.

## Appendix A — Resilience scorecard (all 32 countries)

|   rank | iso3   | country_name   | income_group        |   resilience_index |   access_score |   backlog_score |   workforce_score |   outcome_score | band     |
|-------:|:-------|:---------------|:--------------------|-------------------:|---------------:|----------------:|------------------:|----------------:|:---------|
|      1 | FIN    | Finland        | High income         |               83.9 |          100   |            98.2 |              84.7 |            40.7 | Strong   |
|      2 | NZL    | New Zealand    | High income         |               82.3 |           95.5 |            88.7 |              64.7 |            76.6 | Strong   |
|      3 | DNK    | Denmark        | High income         |               76.2 |           75.4 |            96.5 |              83.5 |            43.2 | Strong   |
|      4 | NOR    | Norway         | High income         |               76.1 |           74.3 |           100   |              82.8 |            40.6 | Strong   |
|      5 | CHE    | Switzerland    | High income         |               75.8 |           94.1 |            62.8 |              84.1 |            54.1 | Strong   |
|      6 | DEU    | Germany        | High income         |               71   |           78.8 |            99.6 |              57.4 |            40.6 | Strong   |
|      7 | MEX    | Mexico         | Upper middle income |               70.8 |           67.1 |            64.1 |              58.7 |           100   | Strong   |
|      8 | ZAF    | South Africa   | Upper middle income |               67.7 |           68.4 |            64.6 |              60.8 |            79.3 | Strong   |
|      9 | TUR    | Türkiye        | Upper middle income |               67.3 |           85.9 |            56.4 |              54.5 |            68.9 | Strong   |
|     10 | ESP    | Spain          | High income         |               66.3 |           80.7 |            56.5 |              72.4 |            49.1 | Strong   |
|     11 | SWE    | Sweden         | High income         |               65.8 |           71.2 |            97.5 |              38.9 |            51.6 | Moderate |
|     12 | KOR    | South Korea    | High income         |               65.5 |           51.7 |            85   |             100   |            18.7 | Moderate |
|     13 | CAN    | Canada         | High income         |               65.4 |           86.7 |            52.4 |              63.1 |            52.2 | Moderate |
|     14 | AUS    | Australia      | High income         |               64.7 |           74.7 |            71   |              66.6 |            39.3 | Moderate |
|     15 | NGA    | Nigeria        | Lower middle income |               64.5 |           72.3 |            71.9 |              77.1 |            28.1 | Moderate |
|     16 | KEN    | Kenya          | Lower middle income |               64.4 |           94.6 |            59.9 |              77.6 |             8.3 | Moderate |
|     17 | ITA    | Italy          | High income         |               63.1 |           86.4 |            52.7 |              76.1 |            24.8 | Moderate |
|     18 | USA    | United States  | High income         |               63.1 |           74.7 |            57.9 |              60.8 |            55   | Moderate |
|     19 | JPN    | Japan          | High income         |               59.9 |           63.2 |            82.8 |              72.3 |            10.8 | Moderate |
|     20 | IRL    | Ireland        | High income         |               58.2 |           66.6 |            48.3 |              69.6 |            43.9 | Moderate |
|     21 | BRA    | Brazil         | Upper middle income |               58   |           66.1 |            61.6 |              60.4 |            38.4 | Moderate |
|     22 | NLD    | Netherlands    | High income         |               57.9 |           84.3 |            39.8 |              71   |            24.4 | Moderate |
|     23 | ETH    | Ethiopia       | Low income          |               57.6 |           53.7 |            61   |              72.8 |            40.4 | Moderate |
|     24 | FRA    | France         | High income         |               55.2 |           77.9 |            19.4 |              55.5 |            65.6 | Moderate |
|     25 | IND    | India          | Lower middle income |               52.8 |           52.3 |            59   |              38.6 |            63.8 | Moderate |
|     26 | MWI    | Malawi         | Low income          |               50.9 |           48   |            54.3 |              44.3 |            59.1 | Moderate |
|     27 | AUT    | Austria        | High income         |               50.9 |           31.3 |            57.9 |              74.1 |            42.5 | Moderate |
|     28 | EGY    | Egypt          | Lower middle income |               49.7 |           43.1 |            67   |              44.7 |            44.2 | Moderate |
|     29 | RWA    | Rwanda         | Low income          |               38.7 |            0   |            67.1 |              51.3 |            45.3 | Moderate |
|     30 | CHN    | China          | Upper middle income |               38   |           36.6 |            81.4 |              26.8 |             0   | Moderate |
|     31 | UGA    | Uganda         | Low income          |               34.9 |           15.9 |            62.7 |              34.4 |            29.4 | Moderate |
|     32 | GBR    | United Kingdom | High income         |               31.2 |           81.8 |             0   |               0   |            33.4 | Fragile  |

> **Synthetic data notice.** All figures are modelled from the synthetic 10Alytics challenge dataset (2018-2024; 32 countries; 212 fictional regions). They are not real-world evidence. External reference values are real and cited in Section 10.
