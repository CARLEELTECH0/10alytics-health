"""MEDINE - Predictive Healthcare Liquidity & Dispatch Network.

Streamlit application. Reads the analysed bundle written by ``src/pipeline.py``
so the numbers on screen are the same numbers in the report, and re-runs the
live models (waste, allocation) against DuckDB when a control changes.

Run:  ./.venv/bin/streamlit run src/app.py
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import algorithms as algo          # noqa: E402
import data as datalayer           # noqa: E402
import metrics                     # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"

FOOTER = ("Modelled from the synthetic 10Alytics challenge dataset "
          "(2018-2024, 32 countries, 212 fictional regions). Not real-world evidence.")
DEMAND_COLS = ["respiratory_illness_pct", "cardiovascular_prevalence_pct",
               "diabetes_prevalence_pct", "cancer_incidence_per_100k"]

st.set_page_config(page_title="MEDINE", page_icon="🩺", layout="wide")


# --------------------------------------------------------------------------
@st.cache_data(show_spinner="Building the analysis bundle (first run only)…")
def load_bundle() -> dict:
    """Read the pipeline's bundle, or build it if this is a cold checkout.

    ``out/`` is a build artefact and is not committed, so a fresh clone (and a
    fresh deploy) has no bundle. Rebuilding here means the app boots from the
    data alone with no manual step.
    """
    pkl = OUT / "analysis.pkl"
    if pkl.exists():
        try:
            with pkl.open("rb") as fh:
                return pickle.load(fh)
        except Exception:
            pass                      # stale or unreadable: rebuild
    import pipeline
    return pipeline.run()


@st.cache_resource(show_spinner=False)
def get_con():
    return datalayer.build()


def foot() -> None:
    st.caption(FOOTER)


def cite() -> None:
    st.caption("Sources for every external value: `external/SOURCES.md`.")


def kpi(col, label, value, help_text=None):
    col.metric(label, value, help=help_text)


# --------------------------------------------------------------------------
def page_executive(b: dict) -> None:
    st.header("The board's five questions, answered")
    card = b["card"]
    tot = b["waste_totals"]
    dec = b["decomposition"]
    dec_ed = dec[dec["metric"].str.startswith("ED")]

    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "Countries analysed", f"{len(card)}")
    kpi(c2, "Fictional regions", "212" if b["has_regions"] else "n/a")
    kpi(c3, "Quarters covered", f"{b['phase']['region_quarters'].sum():,} region-quarters")
    kpi(c4, "Study window", "2018-2024")

    st.divider()

    common = dec_ed.attrs.get("common_shock", dec_ed["common_shock"].iloc[0])
    res_sd = float(dec_ed["residual"].std(ddof=0))
    dlo, dhi = float(dec_ed["delta"].min()), float(dec_ed["delta"].max())
    f1, f2, f3 = st.columns(3)
    kpi(f1, "Common ED shock (all countries)",
        f"{common:+.1f} pts",
        "The fall in emergency 4-hour compliance that every country experienced. Unavoidable.")
    kpi(f2, "Country-specific spread in that shock",
        f"{dhi - dlo:.1f} pts",
        f"Widest gap between best and worst country decline ({dlo:+.1f} to {dhi:+.1f}). "
        f"Residual SD {res_sd:.1f}. This spread is where management action lives.")
    kpi(f3, "Avoidable bed-days / year",
        f"{tot['bed_days']/1e6:,.0f}M",
        f"{tot['bed_days_per_1000_pop']:.0f} per 1,000 people, annualised.")

    f4, f5, f6 = st.columns(3)
    kpi(f4, "Modelled waste cost / year", f"${tot['cost_usd']/1e9:,.0f}bn",
        f"${tot['cost_usd_per_capita']:.0f} per person.")
    kpi(f5, "Avoidable CO2e / year", f"{tot['co2e_tonnes']/1e6:.1f}Mt",
        f"Range {tot['co2e_tonnes_low']/1e6:.1f}-{tot['co2e_tonnes_high']/1e6:.1f} Mt depending on ward intensity.")
    crit = int((b["supply"]["stress_band"] == "Critical").sum())
    kpi(f6, "Regions under critical supply stress", f"{crit}/212",
        "Highest demand-versus-capacity gap (modelled).")

    st.divider()
    st.subheader("Headline findings")

    worst = dec_ed.sort_values("residual", ascending=False).head(3)
    best = dec_ed.sort_values("residual").head(3)
    elec = b["elective"]
    pers = int((elec["recovery_band"] == "Persistent backlog").sum())

    findings = [
        f"**One shock hit everyone.** ED 4-hour compliance fell a common "
        f"**{abs(common):.1f} points** across all 32 countries. Ranking countries on that "
        f"decline measures the pandemic, not the health system.",
        f"**The gap between countries is country-specific, not shared.** Declines span "
        f"{dlo:+.1f} to {dhi:+.1f} pts — an {dhi - dlo:.1f}-point spread (residual SD "
        f"{res_sd:.1f}). Worst residuals vs the pack: "
        f"{', '.join(f'{r.country} {r.residual:+.1f}' for r in worst.itertuples())}. "
        f"Best: {', '.join(f'{r.country} {r.residual:+.1f}' for r in best.itertuples())}.",
        f"**The elective backlog never cleared in {pers} of {len(elec)} countries.** "
        f"France (+{elec[elec.iso3=='FRA'].iloc[0]['delta_pre_post']:.1f} wks) and the UK "
        f"(+{elec[elec.iso3=='GBR'].iloc[0]['delta_pre_post']:.1f} wks) are the worst; "
        f"Norway essentially recovered.",
        f"**Being behind is not the same as being different.** Against structurally "
        f"matched peers (World Bank / WHO covariates), "
        f"{int((b['gap_ed']['verdict']=='Behind peers').sum())} countries trail their peers "
        f"on ED care - a finding a raw league table cannot make.",
        f"**The coordination gap is measurable.** {crit} regions are under critical "
        f"modelled supply stress while other regions in the same country sit idle - "
        f"{len(b['redistribution'])} dispatch matches are computable right now.",
    ]
    for i, f in enumerate(findings, 1):
        st.markdown(f"{i}. {f}")
    foot()


def page_capacity(b: dict) -> None:
    st.header("Capacity and the pandemic shock")
    dec = b["decomposition"]

    st.subheader("Separating the unavoidable from the controllable")
    metric = st.radio("Metric", sorted(dec["metric"].unique()), horizontal=True)
    d = dec[dec["metric"] == metric].copy()
    d["verdict"] = d["residual"].apply(
        lambda v: "Worse than the pack" if v > 0.5 else "Better than the pack" if v < -0.5 else "In line"
    )
    fig = px.scatter(
        d, x="pre", y="post", color="verdict", text="country",
        color_discrete_map={"Worse than the pack": "#d62728",
                            "Better than the pack": "#2ca02c", "In line": "#7f7f7f"},
        labels={"pre": "Pre-pandemic", "post": "Post-pandemic"},
        title=f"{metric}: every country's start vs finish",
    )
    lo, hi = float(d["pre"].min()), float(d["post"].max())
    fig.add_shape(type="line", x0=lo, y0=lo, x1=hi, y1=hi,
                  line=dict(dash="dash", color="gray"))
    fig.update_traces(textposition="top center", marker=dict(size=9))
    fig.update_layout(height=460, legend_title="vs common shock")
    st.plotly_chart(fig, use_container_width=True)
    st.caption("The dashed line is 'no change'. Distance above it is the shared shock; "
               "horizontal spread around it is country-specific.")
    foot()

    st.subheader("Country residual: who fell further than the pack")
    r = d.sort_values("residual", ascending=True)
    fig2 = px.bar(r, x="residual", y="country", orientation="h", height=max(400, 15*len(r)),
                  color="residual", color_continuous_scale="RdYlGn_r",
                  labels={"residual": "Deteriorated more than the pack  \u2192"})
    fig2.update_layout(coloraxis_showscale=False, yaxis_title="")
    st.plotly_chart(fig2, use_container_width=True)
    st.caption(f"Common shock {d['common_shock'].iloc[0]:+.2f}. "
               f"Positive = worse than the common shock.")
    foot()

    st.divider()
    st.subheader("Behind, or just different? Peer-matched benchmark")
    which = st.radio("View", ["Emergency care (ED 4-hour)", "Elective wait"], horizontal=True)
    g = b["gap_ed"] if which.startswith("Emergency") else b["gap_wait"]
    g = g.sort_values("z_vs_peers", ascending=False)
    fig3 = px.bar(g.head(12), x="z_vs_peers", y="country", orientation="h",
                  color="verdict", height=440,
                  color_discrete_map={"Behind peers": "#d62728",
                                      "Ahead of peers": "#2ca02c",
                                      "In line with peers": "#7f7f7f"},
                  labels={"z_vs_peers": "Standard deviations from matched-peer mean"})
    fig3.update_layout(yaxis_title="", yaxis=dict(autorange="reversed"))
    st.plotly_chart(fig3, use_container_width=True)
    with st.expander("Show matched peer groups"):
        st.dataframe(b["peers"], use_container_width=True)
        st.caption("Peers are the 6 structurally nearest countries on GDP per capita "
                   "(log), 65+ share, urbanisation, health spend %GDP and physician density. "
                   "External data: World Bank / WHO, cited in external/SOURCES.md.")
    foot()


def page_supply(b: dict) -> None:
    st.header("Supply availability, procurement and dispatch")
    st.info("**This is MEDINE's core.** The challenge pack has no stock, batch or "
            "procurement records, so supply availability is **modelled** as the gap "
            "between demand and the capacity to serve it, at region level, from "
            "columns that do exist. Every figure here is labelled modelled.", icon="🧭")

    sup = b["supply"]
    proc = b["procurement"]
    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "Regions scored", f"{len(sup)}")
    kpi(c2, "Critical stress", f"{int((sup['stress_band']=='Critical').sum())}",
        "Coverage gap in the top third.")
    kpi(c3, "Total procurement to close the gap",
        f"${proc['est_cost_usd'].sum()/1e9:,.1f}bn",
        "Modelled at a stated unit cost, not measured invoices.")
    kpi(c4, "Dispatch matches", f"{len(b['redistribution'])}",
        "Stressed region paired to an idle region in the same country.")

    st.divider()
    st.subheader("Demand versus capacity, by region")
    top = sup.head(20).copy()
    fig = go.Figure()
    fig.add_bar(name="Demand", x=top["coverage_gap"] * 0 + top["demand_index"],
                y=top["system_id"].astype(str), orientation="h", marker_color="#c44e52")
    fig.add_bar(name="Capacity", x=top["capacity_index"],
                y=top["system_id"].astype(str), orientation="h", marker_color="#4c72b0")
    fig.update_layout(barmode="group", height=620, xaxis_title="Index (0-100)",
                      yaxis=dict(autorange="reversed"), yaxis_title="Region id")
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Where the red bar overtakes the blue, demand is outrunning the ability "
               "to serve it. Relative across the 212 regions, not an absolute stock level.")
    foot()

    st.subheader("Procurement priority list")
    show = proc[["rank", "system_id", "iso3", "country_name", "coverage_gap",
                 "est_cost_usd", "patients_reachable", "priority"]].head(25)
    st.dataframe(
        show.style.format({"coverage_gap": "{:.1f}", "est_cost_usd": "${:,.0f}",
                           "patients_reachable": "{:,.0f}"}),
        use_container_width=True, height=460,
    )
    st.caption("est_cost = (population/1,000) \u00d7 coverage_gap \u00d7 stated unit cost. "
               "patients_reachable = uncovered population \u00d7 reach fraction. Both are "
               "adjustable defaults, not measurements.")
    foot()

    st.subheader("Dispatch board: who can absorb whose demand")
    red = b["redistribution"]
    if red.empty:
        st.write("No qualifying matches at the current thresholds.")
    else:
        for r in red.itertuples():
            st.markdown(
                f"**{r.country}** \u2014 send from *{r.from_region}* (gap {r.from_gap}) "
                f"to *{r.to_region}* (gap {r.to_gap}) \u00b7 transfer index "
                f"**{r.transfer_index}** \u00b7 ~**{r.patients_redirected:,}** people reachable"
            )
    st.warning("These are **modelled coordination recommendations**, not transfer orders. "
               "A human decides. Nothing moves on its own.", icon="⚠️")
    foot()

    st.divider()
    st.subheader("A finding that changes the recommendation")
    st.info("The supply index is **dominated by between-country variation**: ~87% of the "
            "variance in the coverage gap, and ~97% of the demand index, sits *between* "
            "countries, not within them. Stress is a **national** condition — which is why "
            "the within-country board above finds only a handful of matches. Coordination, "
            "if it happens, happens **between** countries.", icon="📊")
    cross = b.get("cross_country")
    if cross is not None and not cross.empty:
        st.markdown("**Cross-country dispatch (same World Bank income group, different "
                    "country):**")
        cshow = cross[["income_group", "from_country", "to_country", "from_gap",
                       "to_gap", "transfer_index", "patients_redirected"]].head(15)
        st.dataframe(
            cshow.style.format({"from_gap": "{:.1f}", "to_gap": "{:.1f}",
                                "transfer_index": "{:.1f}",
                                "patients_redirected": "{:,.0f}"}),
            use_container_width=True, height=420,
        )
        st.caption(f"{len(cross)} pairs across {cross['to_country'].nunique()} destination "
                   "countries. `transfer_index` is the modelled capacity that could move; "
                   "`patients_redirected` scales with the transfer, not the raw gap.")
    foot()


def page_waste(b: dict) -> None:
    st.header("Avoidable waste and environmental impact")
    st.caption("Dataset has no environmental columns. Carbon is a model built on "
               "published emission factors - NHS Sustainable Development Unit / "
               "ERM-CSPM, *Inpatient Bed Day Module*, 2015 (37.9 / 89.5 kgCO2e per "
               "bed-day). See external/SOURCES.md.")

    con = get_con()
    with st.sidebar:
        st.subheader("Waste model controls")
        frac = st.slider("Addressable share of the gap", 0.1, 1.0, 0.5, 0.05,
                         help="Not all of a gap to best practice is closable in a year.")
        cost = st.number_input("Cost per bed-day (USD)", 100, 3000, 800, 50)
        co2_lo = st.number_input("kgCO2e / low-intensity bed-day", 5.0, 120.0, 37.9, 0.1)
        co2_hi = st.number_input("kgCO2e / high-intensity bed-day", 10.0, 250.0, 89.5, 0.1)
        icu_share = st.slider("ICU share of total beds", 0.02, 0.10, 0.05, 0.01,
                              help="WHO surge guidance range is 3-8%. Every ICU figure inherits this.")
        adm = st.slider("Admissions per person per year", 0.05, 0.30, 0.15, 0.01)

    params = {"addressable_fraction": frac, "cost_per_bed_day": float(cost),
              "co2_kg_per_bed_day_low": float(co2_lo), "co2_kg_per_bed_day_high": float(co2_hi),
              "icu_share_of_beds": float(icu_share), "admissions_per_capita": float(adm)}
    w = metrics.waste(con, params)
    tot = metrics.waste_totals(con, params)

    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "Avoidable bed-days / yr", f"{tot['bed_days']/1e6:,.0f}M")
    kpi(c2, "Cost / yr", f"${tot['cost_usd']/1e9:,.0f}bn")
    kpi(c3, "CO2e / yr", f"{tot['co2e_tonnes']/1e6:.1f}Mt")
    kpi(c4, "Per 1,000 people", f"{tot['bed_days_per_1000_pop']:.0f} bed-days")

    st.divider()
    left, right = st.columns(2)
    with left:
        st.subheader("Where the waste sits")
        parts = w[["bed_days_readmission", "bed_days_excess_los",
                   "bed_days_icu_overcapacity"]].sum()
        parts.index = ["Excess readmissions", "Excess length of stay", "ICU over safe ceiling"]
        fig = px.pie(values=parts.values, names=parts.index, hole=0.55, height=380,
                     title="Avoidable bed-days by driver")
        st.plotly_chart(fig, use_container_width=True)
        st.caption(f"Benchmark: {b['waste_totals']['benchmark_source']}")
        foot()
    with right:
        st.subheader("Carbon intensity matters")
        figc = go.Figure(go.Bar(
            x=["Low intensity\n(ward bed-day)", "High intensity\n(ICU bed-day)"],
            y=[co2_lo, co2_hi], marker_color=["#4c72b0", "#c44e52"],
            text=[f"{co2_lo:.1f}", f"{co2_hi:.1f}"], textposition="outside"))
        figc.update_layout(height=380, yaxis_title="kgCO2e per bed-day",
                           title="Why a waiting-list bed-day \u2260 an ICU bed-day")
        st.plotly_chart(figc, use_container_width=True)
        st.caption("Two published factors, cited. Most teams use one flat number, or none.")
        foot()

    st.subheader("Top 15 countries by avoidable bed-days")
    fig2 = px.bar(w.head(15), x="iso3", y="total_avoidable_bed_days",
                  color="avoidable_co2e_tonnes", color_continuous_scale="Oranges",
                  labels={"total_avoidable_bed_days": "Avoidable bed-days / yr",
                          "avoidable_co2e_tonnes": "tCO2e"})
    fig2.update_layout(height=420)
    st.plotly_chart(fig2, use_container_width=True)
    foot()


def page_budget(b: dict) -> None:
    st.header("Budget simulator: where the next dollar does the most")
    card = b["card"].sort_values("iso3")
    cc = st.selectbox("Country", card["iso3"].tolist(),
                      index=int(card.reset_index(drop=True).index[card.reset_index(drop=True)["iso3"] == "GBR"][0])
                      if "GBR" in card["iso3"].values else 0)
    row = card[card["iso3"] == cc].iloc[0]
    pop_k = float(row["population_millions"]) * 1000.0
    budget = st.slider("Authority budget (USD)", 1_000_000, 200_000_000, 20_000_000, 1_000_000)

    st.caption(f"{row['country_name']} \u00b7 population {row['population_millions']:.1f}M \u00b7 "
               f"resilience rank {int(row['rank'])}/32 \u00b7 band {row['band']}")

    levers = [
        algo.Lever("Nursing hours", "FTE-equivalent", 6.0, 55_000, 220.0, 0.7,
                   "closes part of the nurses-per-1,000 gap to the peer benchmark"),
        algo.Lever("Bed capacity", "staffed beds", 1.4, 120_000, 180.0, 0.5,
                   "net additional staffed beds"),
        algo.Lever("Discharge pathway", "pathway redesign", 0.9, 300_000, 900.0, 1.0,
                   "reduces average length of stay toward the peer benchmark"),
    ]
    alloc = algo.allocate_budget(levers, budget_usd=float(budget),
                                 population_thousands=pop_k)

    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "Committed", f"${alloc.spend/1e6:,.1f}M")
    kpi(c2, "Patients served / yr", f"{alloc.patients_served:,.0f}")
    kpi(c3, "Bed-days avoided", f"{alloc.bed_days_avoided:,.0f}")
    kpi(c4, "CO2e avoided", f"{alloc.co2e_tonnes_avoided:,.1f} t")

    if alloc.unspent > 0.01 * budget:
        st.info(f"**${alloc.unspent/1e6:,.1f}M unspent.** The full gap-closing programme "
                f"costs less than the budget. Spending more would buy returns outside the "
                f"modelled gaps - not a signal to waste it.", icon="💡")

    mix = pd.DataFrame(alloc.chosen)
    if not mix.empty:
        by = mix.groupby("lever").agg(spend=("cost_usd", "sum"),
                                      patients=("patients", "sum")).reset_index()
        left, right = st.columns(2)
        with left:
            st.plotly_chart(px.bar(by, x="lever", y="spend", height=360,
                                   title="Where the budget goes",
                                   labels={"spend": "USD", "lever": ""}),
                            use_container_width=True)
        with right:
            st.plotly_chart(px.bar(by, x="lever", y="patients", height=360,
                                   title="Patients served",
                                   labels={"patients": "patients / yr", "lever": ""}),
                            use_container_width=True)
        with st.expander("Show the allocation ledger (every increment bought)"):
            st.dataframe(mix, use_container_width=True)

    st.warning("**Prioritisation heuristic, not a causal forecast.** The effect-per-unit "
               "values come from cross-country association, not a trial. This ranks options; "
               "it does not promise that spending produces the modelled effect.", icon="⚠️")
    foot()


def page_method(b: dict) -> None:
    st.header("Method and sources")
    st.markdown("Every headline number traces to a method below. Nothing is implied.")

    st.subheader("Algorithms")
    algos = pd.DataFrame([
        ("Shock decomposition", "Common shock vs country residual",
         "Group mean(pre) vs mean(post); common = cross-country median of the change."),
        ("Peer matching", "k-NN on z-scored structural covariates",
         "GDP logged, then 6 nearest neighbours. External covariates from World Bank / WHO."),
        ("Change-point detection", "Exact binary segmentation",
         "Split minimising within-segment SSE, accepted if it cuts SSE >= 25%."),
        ("Anomaly scan", "Robust MAD z-score (threshold 4.5, +5% relative guard)",
         "Against each region's own trailing 8-quarter history."),
        ("Breach forecast", "OLS trend + normal tail probability",
         "Linear fit on last 12 quarters; risk = tail probability at horizon end."),
        ("Budget allocation", "Greedy marginal return, geometric diminishing returns",
         "Greedy achieves >= (1-1/e) of optimum under separability. Explainable line by line."),
        ("Supply index", "Demand vs capacity composite (z-scored, min-max)",
         "The honest substitute for the procurement data the pack omits."),
        ("Redistribution", "Region pairing within country",
         "Stressed region's unmet demand vs idle region's spare capacity."),
    ], columns=["Algorithm", "Method", "Note"])
    st.dataframe(algos, use_container_width=True, hide_index=True)

    st.subheader("External data, cited")
    cit = pd.DataFrame(b["citations"]).astype(str)
    st.dataframe(cit, use_container_width=True, height=300)
    if (ROOT / "external" / "SOURCES.md").exists():
        with st.expander("Read the full source register (external/SOURCES.md)"):
            st.markdown((ROOT / "external" / "SOURCES.md").read_text())

    st.subheader("What this cannot show (stated before you ask)")
    for t in [
        "**The dataset is synthetic.** Simulated for this training challenge. Not real evidence.",
        "**No procurement, stock or cost-of-goods records.** So the model measures avoidable "
        "*care delivery*, not procurement waste. GHG Protocol Scope 1/2/3: procurement is "
        "Scope 3, the largest omitted category.",
        "**No environmental columns.** Carbon is a model on published emission factors, "
        "applied uniformly, reported as a range.",
        "**ICU beds are inferred** at 5% of total beds. Every ICU figure inherits it - it is a "
        "slider, not a constant.",
        "**Allocation uses observational elasticities, not trial effects.** A prioritisation "
        "heuristic, labelled as such everywhere.",
        "**Supply availability is modelled**, not measured. No stock records exist in this pack.",
    ]:
        st.markdown(f"- {t}")
    st.divider()
    st.caption("**10Alytics Global Hackathon 2026 \u00b7 Track 1: Health \u00b7 SDG 3 & 12**")
    foot()


def main() -> None:
    st.title("MEDINE")
    st.markdown("**P**redictive **H**ealthcare **L**iquidity & Dispatch Network")
    st.caption("Healthcare capacity, supplies and waste \u00b7 32 countries \u00b7 212 regions "
               "\u00b7 2018-2024 \u00b7 SDG 3 & 12")

    b = load_bundle()

    with st.sidebar:
        st.markdown("### MEDINE")
        page = st.radio("Go to", [
            "Executive summary",
            "Capacity & shock",
            "Supply & procurement",
            "Waste & environment",
            "Budget simulator",
            "Method & sources",
        ], label_visibility="collapsed")
        st.divider()
        st.caption("Every other dashboard shows what is already wasted. "
                   "MEDINE shows what is *about* to be wasted, and where to send it.")
        st.divider()
        st.caption(FOOTER)

    {
        "Executive summary": page_executive,
        "Capacity & shock": page_capacity,
        "Supply & procurement": page_supply,
        "Waste & environment": page_waste,
        "Budget simulator": page_budget,
        "Method & sources": page_method,
    }[page](b)


main()
