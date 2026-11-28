# External Data Sources

Every value used from outside the 10Alytics challenge pack is listed here with its
source, so any figure in the application or report can be traced to a citable
origin.

Two categories:

- **Live indicators** — pulled programmatically from the World Bank Indicators API
  and cached to `data/external_indicators.csv`. Each cached row stores the
  indicator code, reference year, source URL and retrieval date.
- **Reference constants** — published factors that are not country-specific.
  Curated in `reference_factors.json`, cited below.

---

## 1. Live indicators (World Bank Indicators API)

Fetched by `src/external.py`. Baseline values are taken from the last
pre-pandemic year (2019) so that structural comparison is not contaminated by
pandemic-era spending spikes.

| Variable | World Bank indicator | Source | Reference URL |
|---|---|---|---|
| GDP per capita | `NY.GDP.PCAP.CD` | World Bank, World Development Indicators | https://data.worldbank.org/indicator/NY.GDP.PCAP.CD |
| Population aged 65+ | `SP.POP.65UP.TO.ZS` | World Bank, World Development Indicators | https://data.worldbank.org/indicator/SP.POP.65UP.TO.ZS |
| Health expenditure (% GDP) | `SH.XPD.CHEX.GD.ZS` | World Bank / WHO Global Health Expenditure Database | https://data.worldbank.org/indicator/SH.XPD.CHEX.GD.ZS |
| Physicians per 1,000 | `SH.MED.PHYS.ZS` | WHO Global Health Workforce Statistics | https://data.worldbank.org/indicator/SH.MED.PHYS.ZS |
| Urban population share | `SP.URB.TOTL.IN.ZS` | World Bank, World Development Indicators | https://data.worldbank.org/indicator/SP.URB.TOTL.IN.ZS |
| CO₂e per capita | `EN.GHG.CO2.PC.CE.AR5` | World Bank WDI (EDGAR) | https://data.worldbank.org/indicator/EN.GHG.CO2.PC.CE.AR5 |

API: `https://api.worldbank.org/v2/country/{iso3}/indicator/{code}`

**Why these six.** They are the structural covariates that legitimately explain
why health systems differ before any pandemic: wealth, age structure, how the
system is funded, workforce density, settlement pattern, and baseline emissions
intensity. They are used only to build *matched peer groups* — never as
explanations of performance, which would be circular.

---

## 2. Reference constants

### 2.1 Emissions per inpatient bed-day

The single most important external input to the waste model, because the
challenge dataset contains no environmental columns at all.

| Factor | Value | Unit | Intensity |
|---|---|---|---|
| Low-intensity bed-day | **37.9** | kgCO₂e per bed-day | Dependency Level 0–1 |
| High-intensity bed-day | **89.5** | kgCO₂e per bed-day | Dependency Level 2–3 (organ support) |

**Source:** ERM, for the Coalition for Sustainable Pharmaceuticals and Medical
Devices (CSPM), *Care Pathways: Guidance on Appraising Sustainability —
Inpatient Bed Day Module*, NHS Sustainable Development Unit, October 2015
(p.15 low-intensity, p.16 high-intensity).
[PDF](https://networks.sustainablehealthcare.org.uk/sites/default/files/resources/4._Sustainable_Care_Pathways_Guidance_-_Inpatient_Bed_Day_Module_-_Oct_2015.pdf)

**What is in the figure.** Consumables including food, equipment, medical gases,
travel, energy, water and waste. High-intensity wards are dominated by energy
(≈68% of the footprint). Pharmaceuticals and capital goods are explicitly
excluded by the source.

**How we use it.** Avoidable waiting-list bed-days are costed at the
low-intensity factor; ICU bed-days above the safe occupancy ceiling are costed at
the high-intensity factor. The 2.36× ratio between them is the defensible part of
the pairing.

**Honest limits.** This is UK 2013/14 activity data. It is applied uniformly
across 32 countries, which will overstate emissions in lower-income systems and
understate them where the grid is dirtier. It is presented as a sensitivity
parameter, with the headline reported as a range, not a point estimate.

### 2.2 Emissions per bed-day, cross-check

The Centre for Sustainable Healthcare's *Protecting resources, promoting value:
a doctor's guide to cutting waste in clinical care* (Table 2) reports an adult
mental health inpatient bed-day at **£430 financial cost and 97 kgCO₂e
environmental cost**. This is used as an independent order-of-magnitude check on
the CSPM figures, not as the primary factor.
[PDF](https://networks.sustainablehealthcare.org.uk/sites/default/files/resources/Promoting%20value%20FINAL.pdf)

### 2.3 Sector scale and accounting

| Item | Value | Source |
|---|---|---|
| Health care share of global net GHG emissions | 4.4% | Health Care Without Harm & Arup, *Health Care's Climate Footprint*, 2019 ([PDF](https://noharm-global.org/sites/default/files/documents-files/5961/HealthCaresClimateFootprint_092319.pdf)) |
| GHG accounting framework (Scope 1/2/3) | — | GHG Protocol Corporate Standard ([link](https://ghgprotocol.org/corporate-standard)) |

The GHG Protocol reference supports the argument that **procurement and supply
chain (Scope 3) is the largest category omitted by this dataset** — which is why
the waste model is explicitly framed as covering avoidable *care delivery*, not
procurement.

### 2.4 Modelling defaults (not measurements)

| Parameter | Default | Basis |
|---|---|---|
| Cost per bed-day | 800 USD | OECD *Health at a Glance* hospital expenditure, converted and rounded |
| ICU share of total beds | 5% | WHO surge-capacity guidance; typical range 3–8% |
| Admissions per capita per year | 0.15 | Order-of-magnitude default for acute admissions |
| Best-practice 30-day readmission | 10% | Common OECD benchmark floor |
| Best-practice average length of stay | 6.0 days | OECD comparable-systems floor |

Every one of these is exposed as an adjustable control in the application. None
is presented as a measured fact about any country.

---

## 3. Sourcing rules applied throughout

1. **No invented columns.** If the dataset cannot support a metric, the metric is
   derived from a stated model and labelled as such.
2. **No silent assumptions.** Every assumption is a named variable with a
   default, surfaced in the UI and listed here.
3. **Direction of causality is respected.** External variables are used to build
   comparison groups, not to explain performance. Using GDP to explain a
   recovery gap would be circular reasoning dressed as insight.
4. **Unavailable is left unavailable.** Missing indicator values are shown as
   gaps and the affected analysis is flagged, never imputed silently.
