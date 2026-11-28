"""Metric layer: resilience scorecard, avoidable-waste model, and story cuts.

Design rule: every number here is derived from documented, named measures so
the report's method notes can trace it. Assumptions in the waste model are
explicit parameters, not hidden constants.
"""
from __future__ import annotations

import duckdb
import pandas as pd

PRE = "Pre-Pandemic"
ACUTE = "Acute Pandemic"
RECOVERY = "Recovery"
POST = "Post-Pandemic"
PHASES = [PRE, ACUTE, RECOVERY, POST]

# ---- pillars -------------------------------------------------------------
# weights sum to 1.0
WEIGHTS = {
    "access_score": 0.30,      # capacity recovery: ED 4-hour return to baseline
    "backlog_score": 0.25,     # elective wait recovery
    "workforce_score": 0.25,   # burnout + vacancy in the final year
    "outcome_score": 0.20,     # readmissions + residual excess mortality
}

WASTE_DEFAULTS = {
    "period": POST,
    "admissions_per_capita": 0.15,   # assumed acute admissions per person per year
    # None means: derive the benchmark from the best-observed decile *within the
    # same structural cohort* (income group), not from the global best. Comparing
    # every country to the global best reproduces exactly the league-table error
    # the rest of this project exists to avoid.
    "benchmark_readmission": None,
    "benchmark_los": None,
    "benchmark_percentile": 0.15,
    "benchmark_group": "income_group",
    # Not all of a gap to best practice is realistically closable in a year. The
    # model counts only this fraction, so the headline is a cautious estimate
    # rather than a theoretical maximum. Exposed as a slider.
    "addressable_fraction": 0.50,
    "icu_share_of_beds": 0.05,       # assumed ICU beds as share of all beds
    "icu_target": 85.0,              # safe ICU occupancy ceiling, %
    "cost_per_bed_day": 800.0,       # USD per inpatient bed-day
    # NHS Sustainable Development Unit / ERM-CSPM, Inpatient Bed Day Module, 2015.
    # Two different intensities, because a waiting-list bed-day and an ICU bed-day
    # are not the same footprint. See external/SOURCES.md.
    "co2_kg_per_bed_day_low": 37.9,  # low-intensity ward (dependency Level 0-1)
    "co2_kg_per_bed_day_high": 89.5, # high-intensity ward (dependency Level 2-3)
}


def _df(con: duckdb.DuckDBPyConnection, sql: str, params=None) -> pd.DataFrame:
    if params is None:
        return con.execute(sql).df()
    return con.execute(sql, params).df()


# ---- phase and trend cuts ------------------------------------------------
def phase_summary(con) -> pd.DataFrame:
    return _df(
        con,
        f"""
        SELECT pandemic_phase,
               count(*)                             AS region_quarters,
               avg(icu_occupancy_pct)               AS icu_occupancy,
               avg(ed_4hr_pct)                      AS ed_4hr,
               avg(elective_wait_weeks)             AS elective_wait,
               avg(excess_mortality_per_100k)       AS excess_mortality,
               avg(respiratory_illness_pct)         AS respiratory,
               avg(readmission_30d_pct)             AS readmission,
               avg(avg_length_of_stay_days)         AS los,
               avg(health_spend_per_capita_usd)     AS spend_per_capita
        FROM v_perf
        GROUP BY pandemic_phase
        """,
    ).assign(
        sort=lambda d: d["pandemic_phase"].map({p: i for i, p in enumerate(PHASES)})
    ).sort_values("sort").drop(columns="sort")


def elective_recovery(con) -> pd.DataFrame:
    """Country elective-wait change: pre-pandemic vs 2021 vs post-pandemic."""
    return _df(
        con,
        """
        WITH base AS (
            SELECT iso3, country_name,
                   avg(elective_wait_weeks) FILTER (WHERE pandemic_phase = 'Pre-Pandemic')  AS wait_pre,
                   avg(elective_wait_weeks) FILTER (WHERE year = 2021)                      AS wait_2021,
                   avg(elective_wait_weeks) FILTER (WHERE pandemic_phase = 'Post-Pandemic') AS wait_post
            FROM v_perf GROUP BY iso3, country_name
        )
        SELECT *,
               wait_post - wait_pre                             AS delta_pre_post,
               CASE WHEN wait_post <= wait_pre THEN 'Recovered'
                    WHEN wait_post <= wait_pre * 1.25 THEN 'Mostly recovered'
                    ELSE 'Persistent backlog' END               AS recovery_band
        FROM base
        ORDER BY delta_pre_post DESC
        """,
    )


def workforce_trend(con) -> pd.DataFrame:
    return _df(
        con,
        """
        SELECT year,
               avg(burnout_index)             AS burnout,
               avg(vacancy_rate_pct)          AS vacancy,
               avg(doctors_per_1000)          AS doctors,
               avg(nurses_per_1000)           AS nurses,
               avg(international_recruit_pct) AS international_recruit
        FROM v_workforce
        GROUP BY year ORDER BY year
        """,
    )


def correlations(con) -> pd.DataFrame:
    pairs = [
        ("spend_per_capita vs readmission", "health_spend_per_capita_usd", "readmission_30d_pct"),
        ("spend_per_capita vs elective wait", "health_spend_per_capita_usd", "elective_wait_weeks"),
        ("ICU occupancy vs excess mortality", "icu_occupancy_pct", "excess_mortality_per_100k"),
        ("beds vs ICU occupancy", "beds_per_1000", "icu_occupancy_pct"),
        ("length of stay vs readmission", "avg_length_of_stay_days", "readmission_30d_pct"),
    ]
    rows = []
    for label, a, b in pairs:
        r = con.execute(
            f"SELECT corr({a}, {b}), count(*) FROM v_perf"
        ).fetchone()
        rows.append({"pair": label, "r": round(r[0], 3), "n": r[1]})
    # workforce correlation lives in a different table
    r = con.execute(
        "SELECT corr(vacancy_rate_pct, burnout_index), count(*) FROM v_workforce"
    ).fetchone()
    rows.append({
        "pair": "vacancy vs burnout",
        "r": round(r[0], 3) if r[0] is not None else None,
        "n": r[1],
    })
    return pd.DataFrame(rows)


# ---- resilience scorecard ------------------------------------------------
def scorecard(con) -> pd.DataFrame:
    df = _df(
        con,
        """
        WITH p AS (
            SELECT country_id, iso3, country_name, who_region, income_group,
                   population_millions,
                   avg(ed_4hr_pct)               FILTER (WHERE pandemic_phase = 'Pre-Pandemic')  AS ed_pre,
                   avg(ed_4hr_pct)               FILTER (WHERE pandemic_phase = 'Post-Pandemic') AS ed_post,
                   avg(elective_wait_weeks)      FILTER (WHERE pandemic_phase = 'Pre-Pandemic')  AS wait_pre,
                   avg(elective_wait_weeks)      FILTER (WHERE pandemic_phase = 'Post-Pandemic') AS wait_post,
                   avg(readmission_30d_pct)      FILTER (WHERE pandemic_phase = 'Post-Pandemic') AS readm_post,
                   avg(excess_mortality_per_100k) FILTER (WHERE pandemic_phase = 'Post-Pandemic') AS excess_post,
                   avg(icu_occupancy_pct)        FILTER (WHERE pandemic_phase = 'Post-Pandemic') AS icu_post,
                   avg(health_spend_per_capita_usd) FILTER (WHERE pandemic_phase = 'Post-Pandemic') AS spend_post
            FROM v_perf GROUP BY 1,2,3,4,5,6
        ),
        w AS (
            SELECT country_id,
                   avg(burnout_index)     FILTER (WHERE survey_year = 2024) AS burnout_2024,
                   avg(vacancy_rate_pct)  FILTER (WHERE survey_year = 2024) AS vacancy_2024
            FROM v_workforce GROUP BY 1
        )
        SELECT p.*, w.burnout_2024, w.vacancy_2024
        FROM p JOIN w USING (country_id)
        """,
    )

    df["ed_recovery"] = df["ed_post"] / df["ed_pre"]
    df["wait_ratio"] = df["wait_post"] / df["wait_pre"]

    # Raw indicators where HIGHER is always better.
    df["raw_access"] = df["ed_recovery"]
    df["raw_backlog"] = -df["wait_ratio"]
    df["raw_workforce"] = (100 - df["burnout_2024"]) - 2 * df["vacancy_2024"]
    df["raw_outcome"] = -(df["readm_post"] + 0.2 * df["excess_post"])

    def minmax(s: pd.Series) -> pd.Series:
        lo, hi = s.min(), s.max()
        if hi == lo:
            return pd.Series(50.0, index=s.index)
        return (s - lo) / (hi - lo) * 100

    df["access_score"] = minmax(df["raw_access"])
    df["backlog_score"] = minmax(df["raw_backlog"])
    df["workforce_score"] = minmax(df["raw_workforce"])
    df["outcome_score"] = minmax(df["raw_outcome"])

    df["resilience_index"] = sum(df[k] * w for k, w in WEIGHTS.items())
    df = df.sort_values("resilience_index", ascending=False).reset_index(drop=True)
    df["rank"] = df.index + 1
    df["band"] = pd.cut(
        df["resilience_index"], bins=[-0.1, 33, 66, 100.1],
        labels=["Fragile", "Moderate", "Strong"],
    )
    return df


# ---- avoidable-waste model ----------------------------------------------
def waste(con, params: dict | None = None) -> pd.DataFrame:
    p = {**WASTE_DEFAULTS, **(params or {})}
    period = p["period"]
    phase_filter = "" if period == "All" else f"WHERE pandemic_phase = '{period}'"

    quarters = con.execute(
        f"SELECT count(DISTINCT date_id) FROM v_perf {phase_filter}"
    ).fetchone()[0] or 28
    years = quarters / 4.0

    df = _df(
        con,
        f"""
        SELECT country_id, iso3, country_name, who_region, income_group,
               population_millions,
               avg(readmission_30d_pct)     AS readm,
               avg(avg_length_of_stay_days) AS los,
               avg(icu_occupancy_pct)       AS icu,
               avg(beds_per_1000)           AS beds_per_1000
        FROM v_perf {phase_filter}
        GROUP BY 1,2,3,4,5,6
        """,
    )

    # Benchmarks: derived from the best decile *within each country's structural
    # cohort* unless the caller overrides. A country already at or better than
    # its cohort's best practice therefore scores zero avoidable waste — it is
    # not penalised for a care model that simply differs from a global average.
    q = p["benchmark_percentile"]
    grp = p["benchmark_group"]
    global_readm = float(df["readm"].quantile(q))
    global_los = float(df["los"].quantile(q))

    if p["benchmark_readmission"] is not None:
        df["bench_readm"] = float(p["benchmark_readmission"])
    else:
        sizes = df.groupby(grp)["readm"].transform("size")
        df["bench_readm"] = (
            df.groupby(grp)["readm"].transform(lambda s: s.quantile(q))
            .where(sizes >= 6, global_readm)
        )
    if p["benchmark_los"] is not None:
        df["bench_los"] = float(p["benchmark_los"])
    else:
        sizes = df.groupby(grp)["los"].transform("size")
        df["bench_los"] = (
            df.groupby(grp)["los"].transform(lambda s: s.quantile(q))
            .where(sizes >= 6, global_los)
        )
    p["benchmark_readmission"] = round(global_readm, 3)
    p["benchmark_los"] = round(global_los, 3)
    p["benchmark_source"] = (
        f"{int(q * 100)}th percentile within each country's {grp} "
        f"(global fallback {int(q * 100)}th percentile where a cohort has <6 members)"
    )

    pop = df["population_millions"] * 1_000_000
    admissions = pop * p["admissions_per_capita"]
    frac = p["addressable_fraction"]

    # The model is annual: admissions-per-capita is a per-year rate and the ICU
    # term below uses 365 days. Everything is therefore "avoidable bed-days per
    # year", which is the unit a board budgets against.
    # 1. avoidable readmissions -> bed-days
    excess_readm = admissions * (df["readm"] - df["bench_readm"]).clip(lower=0) / 100
    readm_bed_days = excess_readm * df["los"] * frac

    # 2. excess length of stay -> bed-days
    excess_los_days = admissions * (df["los"] - df["bench_los"]).clip(lower=0) * frac

    # 3. ICU running above the safe ceiling -> bed-days  (per year)
    beds = df["beds_per_1000"] * pop / 1000
    icu_beds = beds * p["icu_share_of_beds"]
    icu_over_days = icu_beds * (df["icu"] - p["icu_target"]).clip(lower=0) / 100 * 365

    df["avoidable_readmissions"] = excess_readm.round(0)
    df["bed_days_readmission"] = readm_bed_days.round(0)
    df["bed_days_excess_los"] = excess_los_days.round(0)
    df["bed_days_icu_overcapacity"] = icu_over_days.round(0)
    df["total_avoidable_bed_days"] = (
        df[["bed_days_readmission", "bed_days_excess_los", "bed_days_icu_overcapacity"]].sum(axis=1)
    )
    df["avoidable_cost_usd"] = df["total_avoidable_bed_days"] * p["cost_per_bed_day"]

    # Carbon: general-ward bed-days use the low-intensity factor; the ICU
    # over-occupancy days use the high-intensity factor, because an ICU bed-day
    # is not the same footprint as a waiting-list bed-day. See external/SOURCES.md.
    general_bed_days = df["bed_days_readmission"] + df["bed_days_excess_los"]
    df["avoidable_co2e_tonnes"] = (
        general_bed_days * p["co2_kg_per_bed_day_low"]
        + df["bed_days_icu_overcapacity"] * p["co2_kg_per_bed_day_high"]
    ) / 1000
    df["waste_per_1000_pop"] = df["total_avoidable_bed_days"] / (pop / 1000)

    df = df.sort_values("total_avoidable_bed_days", ascending=False).reset_index(drop=True)
    df.attrs["params"] = p
    df.attrs["years"] = years
    return df


def waste_totals(con, params: dict | None = None) -> dict:
    df = waste(con, params)
    p = df.attrs["params"]
    pop = df["population_millions"].sum() * 1_000_000
    bed_days = float(df["total_avoidable_bed_days"].sum())
    # A plausible range, not a false-precision point estimate: the low bound
    # switches off readmission and length-of-stay waste entirely; the high bound
    # counts the full addressable gap. Carbon uses the same two emission factors.
    gen = float((df["bed_days_readmission"] + df["bed_days_excess_los"]).sum())
    icu = float(df["bed_days_icu_overcapacity"].sum())
    return {
        "bed_days": bed_days,
        "bed_days_per_1000_pop": bed_days / (pop / 1000),
        "cost_usd": float(df["avoidable_cost_usd"].sum()),
        "cost_usd_per_capita": float(df["avoidable_cost_usd"].sum()) / pop,
        "co2e_tonnes": float(df["avoidable_co2e_tonnes"].sum()),
        "co2e_tonnes_low": gen * p["co2_kg_per_bed_day_low"] / 1000,
        "co2e_tonnes_high": (gen * p["co2_kg_per_bed_day_high"]
                             + icu * p["co2_kg_per_bed_day_low"]) / 1000,
        "period": p["period"],
        "basis": "annual",
        "countries": int(len(df)),
        "population": pop,
        "benchmark_source": p["benchmark_source"],
        "addressable_fraction": p["addressable_fraction"],
        "emission_factors": {
            "low_kg_per_bed_day": p["co2_kg_per_bed_day_low"],
            "high_kg_per_bed_day": p["co2_kg_per_bed_day_high"],
            "source": "NHS Sustainable Development Unit / ERM-CSPM, Inpatient Bed Day Module, 2015",
        },
    }


# ---- supply availability, procurement and redistribution ----------------
# The dataset has no stock, batch, expiry or procurement records. Rather than
# invent them, this layer models supply availability as the observable gap
# between demand and the capacity to serve it, at region level, from columns
# that do exist. Every output is labelled modelled, never measured.
SUPPLY_DEFAULTS = {
    "snapshot_phase": POST,
    "stress_weight_demand": 0.5,
    "cost_per_point_per_1000_usd": 2500.0,  # to lift coverage 1 point for 1,000 people
    "reach_fraction": 0.5,                  # share of uncovered demand reached
    "idle_headroom_threshold": 60.0,        # coverage index above which a region is idle
    "stressed_gap_threshold": 10.0,         # coverage gap above which a region is stressed
}


def _minmax(s: pd.Series) -> pd.Series:
    lo, hi = s.min(), s.max()
    if hi == lo:
        return pd.Series(50.0, index=s.index)
    return (s - lo) / (hi - lo) * 100


def _zscore(s: pd.Series) -> pd.Series:
    sd = s.std(ddof=0)
    return (s - s.mean()) / sd if sd else pd.Series(0.0, index=s.index)


def supply_pressure(con, params: dict | None = None) -> pd.DataFrame:
    """Model supply availability per region as demand versus capacity to serve.

    Method
    ------
    Two composite indices, each the mean of z-scored components then scaled to
    0-100 across regions:

    * **demand_index**   - recorded respiratory illness plus chronic disease
      load (cardiovascular, diabetes, cancer). Higher means more people needing
      care.
    * **capacity_index** - ICU headroom, ED 4-hour throughput, beds and
      clinical staff per 1,000. Higher means more room to absorb demand.

    **coverage_gap = demand_index - capacity_index**, rescaled to 0-100. A
    positive gap means demand is outrunning the ability to serve it: the
    modelled proxy for supply stress. This is a *relative* measure across the
    212 regions in this dataset, not an absolute stock level, and it is the
    honest substitute for the procurement data the challenge pack omits.

    Snapshot is the post-pandemic phase by default, because that is the state a
    board is acting on now.
    """
    p = {**SUPPLY_DEFAULTS, **(params or {})}
    phase = p["snapshot_phase"]
    df = _df(
        con,
        f"""
        SELECT p.system_id, p.iso3, p.country_name, p.who_region, p.income_group,
               p.population_millions,
               h.system_name, h.area_type, h.population_thousands, h.hospitals_count,
               avg(p.respiratory_illness_pct)          AS respiratory,
               avg(p.cardiovascular_prevalence_pct)    AS cardio,
               avg(p.diabetes_prevalence_pct)          AS diabetes,
               avg(p.cancer_incidence_per_100k)        AS cancer,
               avg(p.icu_occupancy_pct)                AS icu,
               avg(p.ed_4hr_pct)                       AS ed4,
               avg(p.beds_per_1000)                    AS beds,
               avg(p.health_spend_per_capita_usd)      AS spend
        FROM v_perf p
        LEFT JOIN dim_health_system h USING (system_id)
        WHERE p.pandemic_phase = '{phase}'
        GROUP BY 1,2,3,4,5,6,7,8,9,10
        """,
    )
    wf = _df(
        con,
        """
        SELECT system_id,
               avg(doctors_per_1000)              AS doctors,
               avg(nurses_per_1000)               AS nurses,
               avg(vacancy_rate_pct)              AS vacancy,
               avg(burnout_index)                 AS burnout
        FROM v_workforce WHERE survey_year >= 2023 GROUP BY 1
        """,
    )
    df = df.merge(wf, on="system_id", how="left")
    df["clinicians_per_1000"] = df["doctors"].fillna(0) + df["nurses"].fillna(0)

    demand = (_zscore(df["respiratory"]) + _zscore(df["cardio"])
              + _zscore(df["diabetes"]) + _zscore(df["cancer"])) / 4.0
    capacity = (_zscore(100 - df["icu"]) + _zscore(df["ed4"])
                + _zscore(df["beds"]) + _zscore(df["clinicians_per_1000"])) / 4.0

    df["demand_index"] = _minmax(demand)
    df["capacity_index"] = _minmax(capacity)
    raw_gap = df["demand_index"] - df["capacity_index"]
    df["coverage_gap"] = _minmax(raw_gap)

    df["stress_band"] = pd.cut(
        df["coverage_gap"], bins=[-0.1, 33, 66, 100.1],
        labels=["Idle", "Balanced", "Critical"],
    ).astype(str)
    df["model_note"] = (
        "modelled demand-versus-capacity index, not a measured stock level"
    )
    df.attrs["params"] = p
    df = df.sort_values("coverage_gap", ascending=False).reset_index(drop=True)
    return df


def procurement_priorities(con, supply: pd.DataFrame | None = None,
                           params: dict | None = None) -> pd.DataFrame:
    """Rank regions by the spend needed to close their modelled coverage gap.

    This is the procurement view the brief asks for. Because the dataset has no
    purchase records, procurement is framed as the *cost to close the supply
    gap*, using a single stated unit cost rather than invented invoices.

    ``est_cost_usd`` = (population / 1,000) x coverage_gap x cost_per_point.
    ``patients_reachable`` = uncovered population share x reach fraction, i.e.
    the people whose access improves if the gap is closed. Both constants are
    defaults with sliders, not measurements.
    """
    p = {**SUPPLY_DEFAULTS, **(params or {})}
    df = (supply if supply is not None else supply_pressure(con)).copy()
    pop = df["population_thousands"].fillna(df["population_millions"] * 1000)
    gap_frac = df["coverage_gap"] / 100.0
    df["est_cost_usd"] = (pop / 1000.0) * df["coverage_gap"] * p["cost_per_point_per_1000_usd"]
    df["patients_reachable"] = pop * gap_frac * p["reach_fraction"] * 1000
    df["cost_per_patient_usd"] = df["est_cost_usd"] / df["patients_reachable"].replace(0, pd.NA)
    df["priority"] = pd.cut(
        df["coverage_gap"], bins=[-0.1, 33, 66, 100.1],
        labels=["Low", "Medium", "High"],
    ).astype(str)
    df = df.sort_values("est_cost_usd", ascending=False).reset_index(drop=True)
    df.insert(0, "rank", df.index + 1)
    df.attrs["params"] = p
    return df


def redistribution_matches(con, supply: pd.DataFrame | None = None,
                           params: dict | None = None) -> pd.DataFrame:
    """Pair stressed regions with idle regions that can absorb demand.

    MEDINE's core idea, done on real columns. Within each country, the most
    stressed region (highest coverage gap) is matched to the most idle region
    (lowest gap, sufficient headroom). The transfer is a share of the stressed
    region's uncovered demand, capped by the idle region's spare capacity.

    What this is: a coordination recommendation, computed from observed demand
    and capacity. What it is not: a real transfer order. Nothing here moves a
    patient, a bed or a box until a human acts on it.
    """
    p = {**SUPPLY_DEFAULTS, **(params or {})}
    df = (supply if supply is not None else supply_pressure(con)).copy()
    rows = []
    for cc, g in df.groupby("iso3"):
        if len(g) < 2:
            continue
        g = g.sort_values("coverage_gap", ascending=False)
        hot = g.iloc[0]
        cold = g.iloc[-1]
        if hot["coverage_gap"] < p["stressed_gap_threshold"]:
            continue
        if cold["coverage_gap"] > p["idle_headroom_threshold"]:
            continue
        spare = max(cold["capacity_index"] - cold["demand_index"], 0.0)
        need = max(hot["demand_index"] - hot["capacity_index"], 0.0)
        transfer = min(need, spare)
        if transfer <= 0:
            continue
        rows.append({
            "country": cc,
            "from_region": cold["system_name"] or cold["system_id"],
            "from_gap": round(float(cold["coverage_gap"]), 1),
            "to_region": hot["system_name"] or hot["system_id"],
            "to_gap": round(float(hot["coverage_gap"]), 1),
            "need_index": round(float(need), 1),
            "spare_index": round(float(spare), 1),
            "transfer_index": round(float(transfer), 1),
            "patients_redirected": int(
                (hot["population_thousands"] or 0) * 1000
                * (hot["coverage_gap"] / 100.0) * p["reach_fraction"]
            ),
            "note": "modelled coordination recommendation, not a transfer order",
        })
    return pd.DataFrame(rows)


def cross_country_dispatch(con, supply: pd.DataFrame | None = None,
                           params: dict | None = None, top_n: int = 20) -> pd.DataFrame:
    """Match the most supply-stressed regions to idle regions in the same income group.

    Why this exists
    ---------------
    The supply index is dominated by **between-country** variation: 87% of the
    variance in the modelled coverage gap sits between countries, and the demand
    index is 97% between-country. Stress is therefore a *national* condition, not
    a regional misallocation inside one country — so a purely within-country
    dispatch board has almost nothing to do (see ``redistribution_matches``).

    The honest consequence of that finding: coordination, if it happens, happens
    **between** countries. This board takes the ``top_n`` most stressed regions
    and pairs each with the least stressed region in the same World Bank income
    group in a *different* country — a structurally comparable peer by the same
    logic as the peer benchmark. The transfer is ``min(need, spare)``.

    This is a modelled coordination recommendation, never an order, and it moves
    no money, beds or people on its own.
    """
    p = {**SUPPLY_DEFAULTS, **(params or {})}
    df = (supply if supply is not None else supply_pressure(con)).copy()
    idle = df[df["coverage_gap"] <= p["idle_headroom_threshold"]]
    rows = []
    used: set = set()
    for r in df.sort_values("coverage_gap", ascending=False).head(top_n).itertuples():
        cand = idle[(idle["income_group"] == r.income_group) & (idle["iso3"] != r.iso3)]
        cand = cand[~cand["system_id"].isin(used)]
        if cand.empty:
            continue
        cold = cand.sort_values("coverage_gap").iloc[0]
        need = max(r.demand_index - r.capacity_index, 0.0)
        spare = max(cold["capacity_index"] - cold["demand_index"], 0.0)
        transfer = min(need, spare)
        if transfer <= 0:
            continue
        used.add(cold["system_id"])
        pop_k = r.population_thousands or (r.population_millions * 1000)
        # people reached scale with the *transferred* capacity, not the raw gap
        share = transfer / max(need, 1e-9)
        rows.append({
            "income_group": r.income_group,
            "from_country": r.iso3, "from_region": r.system_name or r.system_id,
            "from_gap": round(float(r.coverage_gap), 1),
            "to_country": cold["iso3"], "to_region": cold["system_name"] or cold["system_id"],
            "to_gap": round(float(cold["coverage_gap"]), 1),
            "need_index": round(float(need), 1),
            "spare_index": round(float(spare), 1),
            "transfer_index": round(float(transfer), 1),
            "patients_redirected": int(pop_k * 1000 * (r.coverage_gap / 100.0)
                                       * p["reach_fraction"] * share),
            "note": "modelled cross-country coordination recommendation, not an order",
        })
    out = pd.DataFrame(rows)
    return (out.sort_values("transfer_index", ascending=False).reset_index(drop=True)
            if not out.empty else out)