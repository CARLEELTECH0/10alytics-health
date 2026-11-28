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
    "benchmark_readmission": 10.0,   # best-practice 30-day readmission, %
    "benchmark_los": 6.0,            # best-practice average length of stay, days
    "icu_share_of_beds": 0.05,       # assumed ICU beds as share of all beds
    "icu_target": 85.0,              # safe ICU occupancy ceiling, %
    "cost_per_bed_day": 800.0,       # USD per inpatient bed-day
    "co2_kg_per_bed_day": 25.0,      # kgCO2e per inpatient bed-day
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
    r = con.execute("SELECT corr(vacancy_rate_pct, burnout_index) FROM v_workforce").fetchone()
    rows.append({"pair": "vacancy vs burnout", "r": round(r[0], 3), "n": r[1]})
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

    pop = df["population_millions"] * 1_000_000
    admissions = pop * p["admissions_per_capita"]

    # 1. avoidable readmissions -> bed-days
    excess_readm = admissions * (df["readm"] - p["benchmark_readmission"]).clip(lower=0) / 100
    readm_bed_days = excess_readm * df["los"]

    # 2. excess length of stay -> bed-days
    excess_los_days = admissions * (df["los"] - p["benchmark_los"]).clip(lower=0)

    # 3. ICU running above the safe ceiling -> bed-days
    beds = df["beds_per_1000"] * pop / 1000
    icu_beds = beds * p["icu_share_of_beds"]
    icu_over_days = icu_beds * (df["icu"] - p["icu_target"]).clip(lower=0) / 100 * 365 * years

    df["avoidable_readmissions"] = excess_readm.round(0)
    df["bed_days_readmission"] = readm_bed_days.round(0)
    df["bed_days_excess_los"] = excess_los_days.round(0)
    df["bed_days_icu_overcapacity"] = icu_over_days.round(0)
    df["total_avoidable_bed_days"] = (
        df[["bed_days_readmission", "bed_days_excess_los", "bed_days_icu_overcapacity"]].sum(axis=1)
    )
    df["avoidable_cost_usd"] = df["total_avoidable_bed_days"] * p["cost_per_bed_day"]
    df["avoidable_co2e_tonnes"] = df["total_avoidable_bed_days"] * p["co2_kg_per_bed_day"] / 1000
    df["waste_per_1000_pop"] = df["total_avoidable_bed_days"] / (pop / 1000)

    df = df.sort_values("total_avoidable_bed_days", ascending=False).reset_index(drop=True)
    df.attrs["params"] = p
    df.attrs["years"] = years
    return df


def waste_totals(con, params: dict | None = None) -> dict:
    df = waste(con, params)
    p = df.attrs["params"]
    return {
        "bed_days": float(df["total_avoidable_bed_days"].sum()),
        "cost_usd": float(df["avoidable_cost_usd"].sum()),
        "co2e_tonnes": float(df["avoidable_co2e_tonnes"].sum()),
        "period": p["period"],
        "years": df.attrs["years"],
    }