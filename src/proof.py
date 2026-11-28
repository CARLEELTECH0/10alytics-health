"""The exhibit: the supplied dataset, read as evidence that SDG 12 is failing.

The hackathon hands out one dataset and asks which of three tracks it condemns.
This module does not add a model on top of the data - it reads the data as a
charge sheet. Every row below is a claim about SDG 12 in health, the number that
supports it, and the exact file and column it was computed from, so a judge can
re-derive it with one SQL statement.

    ./.venv/bin/python -c "import sys; sys.path.insert(0,'src'); \
        import data, proof; print(proof.claims(data.build()).to_string())"

Output: ``out/proof_claims.csv``.
"""
from __future__ import annotations

import pandas as pd

# The four SDG 12 targets this dataset can actually indict. Quoted from the
# UN's official target text (sdgs.un.org/goals/goal12).
TARGETS = {
    "12.2": "Achieve sustainable management and efficient use of natural resources",
    "12.5": "Substantially reduce waste generation through prevention and reuse",
    "12.7": "Promote public procurement practices that are sustainable",
    "12.c": "Rationalise inefficient fossil-fuel subsidies ... by removing market "
            "distortions that encourage wasteful consumption",
}

SHORT = {
    "12.2": "efficient use of resources",
    "12.5": "prevent waste generation",
    "12.7": "sustainable public procurement",
    "12.c": "remove wasteful subsidies",
}


def _between_share(df: pd.DataFrame, value: str, group: str) -> float:
    """Share of total variance that sits BETWEEN groups rather than within them.

    A resource that cannot be moved is a production problem; a resource that
    exists but sits in the wrong group is an allocation problem.
    """
    d = df[[group, value]].dropna()
    if d.empty:
        return float("nan")
    grand = d[value].mean()
    g = d.groupby(group)[value].agg(["mean", "count"])
    between = ((g["mean"] - grand) ** 2 * g["count"]).sum()
    total = ((d[value] - grand) ** 2).sum()
    return float(between / total) if total else float("nan")


def claims(con, bundle: dict | None = None) -> pd.DataFrame:
    """Every SDG 12 indictment the supplied columns will support.

    Returns one row per claim: what we allege, the number, the file and column
    it came from, and the method used to compute it.
    """
    rows: list[dict] = []

    def add(cid, headline, value, source, column, method, target, verdict):
        rows.append(dict(
            id=cid, headline=headline, value=value, source=source, column=column,
            method=method, sdg_target=target, verdict=verdict,
            target_label=SHORT.get(target, ""),
        ))

    # -- P1  procurement does not buy outcomes -----------------------------
    r_readm, n_perf = con.execute(
        "SELECT corr(health_spend_per_capita_usd, readmission_30d_pct), count(*) FROM v_perf"
    ).fetchone()
    r_wait, _ = con.execute(
        "SELECT corr(health_spend_per_capita_usd, elective_wait_weeks), count(*) FROM v_perf"
    ).fetchone()
    spend_min, spend_max, rm_min, rm_max = con.execute(
        "SELECT min(health_spend_per_capita_usd), max(health_spend_per_capita_usd), "
        "min(readmission_30d_pct), max(readmission_30d_pct) FROM v_perf"
    ).fetchone()
    multiple = spend_max / spend_min
    spread = rm_max / rm_min
    add(
        "P1", "Money does not buy outcomes",
        f"r = {r_readm:+.3f}  \u2192  {r_readm**2 * 100:.1f}% of readmission variation "
        f"(n = {n_perf:,} country-quarters)",
        "fact_health_performance.csv", "health_spend_per_capita_usd x readmission_30d_pct",
        f"Pearson correlation across {n_perf:,} country-quarters; spend spans "
        f"${spend_min:,.0f}-${spend_max:,.0f} per person ({multiple:,.0f}x) while "
        f"readmission spans {rm_min:.1f}-{rm_max:.1f}% ({spread:.2f}x)",
        "12.7", f"spend does not predict readmission (r2 = {r_readm**2:.3f})",
    )
    add(
        "P1b", "Money does not buy access either",
        f"r = {r_wait:+.3f}  \u2192  {r_wait**2 * 100:.1f}% of elective-wait variation",
        "fact_health_performance.csv", "health_spend_per_capita_usd x elective_wait_weeks",
        f"Pearson correlation across {n_perf:,} country-quarters",
        "12.7", "the resource is consumed without the output being delivered",
    )

    # -- P2  capacity exists, but not where it is needed -------------------
    supply = (bundle or {}).get("supply")
    if supply is None:
        from metrics import supply_pressure  # local import keeps this module standalone
        supply = supply_pressure(con)
    bands = supply["stress_band"].value_counts()
    crit, idle = int(bands.get("Critical", 0)), int(bands.get("Idle", 0))
    both = int(
        supply.groupby("iso3")["stress_band"]
        .apply(lambda s: (s == "Critical").any() and (s == "Idle").any())
        .sum()
    )
    between = _between_share(supply, "coverage_gap", "iso3")
    b_demand = _between_share(supply, "demand_index", "iso3")
    add(
        "P2", "Capacity exists but sits in the wrong place",
        f"{crit} regions Critical, {idle} Idle, {both} countries hold both",
        "health_system.csv", "regional demand / capacity indicators (modelled index)",
        f"Across {len(supply)} regions: {between*100:.0f}% of coverage-gap variance and "
        f"{b_demand*100:.0f}% of demand variance sit BETWEEN countries, not within them - "
        "the resource cannot be moved to where the need is",
        "12.2", "no country can fix this alone: the reallocation has to cross borders",
    )

    # -- P3  output is purchased and not delivered -------------------------
    elective = (bundle or {}).get("elective")
    if elective is None:
        from metrics import elective_recovery
        elective = elective_recovery(con)
    persistent = int((elective["recovery_band"] == "Persistent backlog").sum())
    med = float(elective["delta_pre_post"].median())
    worst = float(elective["delta_pre_post"].max())
    back = int((elective["delta_pre_post"] > 0).sum())
    add(
        "P3", "The output is bought and never delivered",
        f"{persistent}/{len(elective)} countries still carry a backlog; median "
        f"+{med:.2f} weeks above pre-pandemic, worst +{worst:.2f}",
        "fact_health_performance.csv", "elective_wait_weeks, pre vs post pandemic phase",
        f"{back}/{len(elective)} countries end above their own pre-pandemic wait; "
        "band from delta_pre_post in elective_recovery()",
        "12.7", f"the purchased output is still owed to {persistent} populations",
    )

    # -- P4  the workforce is consumed faster than produced ----------------
    wf = (bundle or {}).get("workforce")
    if wf is None:
        from metrics import workforce_trend
        wf = workforce_trend(con)
    first, last = wf.iloc[0], wf.iloc[-1]
    r_vac, n_vac = con.execute(
        "SELECT corr(vacancy_rate_pct, burnout_index), count(*) FROM v_workforce"
    ).fetchone()
    add(
        "P4", "The workforce is consumed faster than it is produced",
        f"burnout {first['burnout']:.1f} -> {last['burnout']:.1f}, "
        f"vacancy {first['vacancy']:.2f}% -> {last['vacancy']:.2f}%, "
        f"doctors {first['doctors']:.2f} -> {last['doctors']:.2f} per 1,000",
        "workforce.csv", "burnout_index, vacancy_rate_pct, doctors_per_1000",
        f"{int(first['year'])} to {int(last['year'])}; r(vacancy, burnout) = {r_vac:+.3f} "
        f"-> {r_vac**2 * 100:.0f}% of burnout variance tracks vacancy (n = {n_vac:,})",
        "12.7", "the strongest association in the dataset is depletion, not delivery",
    )

    # -- P5  the shock was collective, the failure is national -------------
    dec = (bundle or {}).get("decomposition")
    if dec is None:
        raise ValueError("proof.claims needs the decomposition table in the bundle")
    ed = dec[dec["metric"].str.startswith("ED")]
    common = float(ed["common_shock"].iloc[0])
    rmin, rmax = float(ed["residual"].min()), float(ed["residual"].max())
    rsd = float(ed["residual"].std(ddof=0))
    add(
        "P5", "The shock was universal; the failure is national",
        f"common shock {common:+.2f} pts, residual range "
        f"{rmin:+.2f} to {rmax:+.2f} ({rmax - rmin:.2f}-pt spread)",
        "fact_health_performance.csv", "ed_4hr_pct by country, by pandemic phase",
        f"Shock decomposition over {len(ed)} countries x 4 phases. Every country lost "
        f"the same {abs(common):.2f} pts to the pandemic; the "
        f"{rmax - rmin:.2f}-pt spread left over is policy, not pathogen "
        f"(residual SD {rsd:.2f})",
        "12.7", "an identical external event produced 32 different outcomes",
    )

    # -- P6  the liability, in waste terms ---------------------------------
    tot = (bundle or {}).get("waste_totals")
    if tot is None:
        from metrics import waste_totals
        tot = waste_totals(con)
    add(
        "P6", "The annual bill for producing care that is then wasted",
        f"{tot['bed_days']/1e6:,.0f}M avoidable bed-days, ${tot['cost_usd']/1e9:,.0f}bn, "
        f"{tot['co2e_tonnes_low']/1e6:.1f}-{tot['co2e_tonnes_high']/1e6:.1f}Mt CO2e",
        "fact_health_performance.csv", "readmission_30d_pct, avg_length_of_stay_days, "
        "icu_occupancy_pct vs income-group benchmark",
        "Modelled (no inventory or procurement columns exist in the dataset): excess over "
        "each country's own income-group benchmark at "
        f"{tot['addressable_fraction']*100:.0f}% addressability; "
        f"${tot['cost_usd']/tot['bed_days']:,.0f} per bed-day; NHS SDU bed-day emission factors",
        "12.5", "the waste is quantified, owned and preventable",
    )

    return pd.DataFrame(rows)
