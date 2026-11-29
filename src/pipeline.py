"""Pipeline: run the whole analysis and write every artefact to ``out/``.

This is the single entry point used by both the report generator and the
application, so the numbers on screen and the numbers in the report can never
drift apart.

    ./.venv/bin/python src/pipeline.py

Outputs (``out/``):
    scorecard.csv            32 countries, resilience pillars, rank
    phase_summary.csv        mean of every metric by pandemic phase
    elective_recovery.csv    elective-wait recovery bands per country
    workforce_trend.csv      workforce indicators by survey year
    correlations.csv         documented association pairs
    decomposition.csv        common shock vs country residual
    peers.csv                matched peer groups
    peer_gap_elective.csv    elective wait vs matched peers
    peer_gap_ed.csv          ED compliance vs matched peers
    change_points.csv        detected turn quarter per region
    anomalies.csv            region-quarters outside their own history
    breach_risk.csv          projected ICU / ED breach probability per region
    waste_by_country.csv     avoidable bed-days, USD, CO2e by country
    waste_totals.json        headline waste totals and model parameters
    external_indicators.csv  (written by src/external.py)
    analysis.pkl             bundle consumed by the app
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import algorithms as algo          # noqa: E402
import data as datalayer           # noqa: E402
import external as ext             # noqa: E402
import inventory as inv            # noqa: E402
import metrics                     # noqa: E402
import ml as mllayer               # noqa: E402
import network as netlayer         # noqa: E402
import proof as prooflayer         # noqa: E402
import service as servicelayer     # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
OUT.mkdir(exist_ok=True)
pd.set_option("display.width", 200)


def banner(text: str) -> None:
    print("\n" + "=" * 74)
    print(text)
    print("=" * 74)


def run() -> dict:
    con = datalayer.build(read_only=(OUT / "challenge.duckdb").exists())
    has_regions = datalayer.has_region_dim(con)

    banner("1. BASE CUTS")
    phase = metrics.phase_summary(con)
    elective = metrics.elective_recovery(con)
    workforce = metrics.workforce_trend(con)
    corr = metrics.correlations(con)
    phase.to_csv(OUT / "phase_summary.csv", index=False)
    elective.to_csv(OUT / "elective_recovery.csv", index=False)
    workforce.to_csv(OUT / "workforce_trend.csv", index=False)
    corr.to_csv(OUT / "correlations.csv", index=False)
    print(phase.to_string(index=False))
    print("\nfront of the elective-recovery table:")
    print(elective.head(5)[["iso3", "wait_pre", "wait_post", "delta_pre_post", "recovery_band"]].to_string(index=False))

    banner("2. RESILIENCE SCORECARD")
    card = metrics.scorecard(con)
    card.to_csv(OUT / "scorecard.csv", index=False)
    print(card[["rank", "iso3", "resilience_index", "band",
                "access_score", "backlog_score",
                "workforce_score", "outcome_score"]].head(8).to_string(index=False))
    print("...")
    print(card[["rank", "iso3", "resilience_index", "band"]].tail(4).to_string(index=False))

    banner("3. SHOCK DECOMPOSITION  (unavoidable vs fixable)")
    panel_ed = con.execute(
        "SELECT iso3, pandemic_phase, avg(ed_4hr_pct) AS m FROM v_perf GROUP BY 1,2"
    ).df()
    panel_wait = con.execute(
        "SELECT iso3, pandemic_phase, avg(elective_wait_weeks) AS m FROM v_perf GROUP BY 1,2"
    ).df()

    dec_ed = algo.shock_decomposition(panel_ed, "m", lower_is_better=False)
    dec_wait = algo.shock_decomposition(panel_wait, "m", lower_is_better=True)
    dec = dec_ed.assign(metric="ED 4-hour compliance (pts)").rename(columns={"m": "value"})
    dec_wait = dec_wait.assign(metric="Elective wait (weeks)").rename(columns={"m": "value"})
    both = pd.concat([dec, dec_wait], ignore_index=True)
    both.to_csv(OUT / "decomposition.csv", index=False)

    for name, d in (("ED 4-hour compliance", dec_ed), ("Elective wait", dec_wait)):
        print(f"\n{name}: common shock {d.attrs['common_shock']:+.2f}, "
              f"residual SD {d.attrs['residual_sd']:.2f}, "
              f"residual range {d.attrs['residual_min']:+.2f} .. {d.attrs['residual_max']:+.2f}")
        print("  worst residuals (deteriorated more than the pack):")
        print("   ", ", ".join(f"{r.country} {r.residual:+.2f}" for r in d.head(5).itertuples()))
        print("  best residuals (beat the pack):")
        print("   ", ", ".join(f"{r.country} {r.residual:+.2f}" for r in d.tail(5).itertuples()))

    banner("4. EXTERNAL DATA + PEER MATCHING")
    indicators = ext.load_indicators()
    ext_df = pd.DataFrame.from_dict(indicators, orient="index")
    ext_df.index.name = "iso3"
    ext_df = ext_df.reset_index()
    usable = [c for c in algo.PEER_COVARIATES if c in ext_df.columns]
    missing = [c for c in algo.PEER_COVARIATES if c not in ext_df.columns]
    print(f"covariates available: {usable}")
    if missing:
        print(f"  MISSING (excluded from matching): {missing}")

    structural = card[["iso3", "country_name", "who_region", "income_group"]].merge(
        ext_df, on="iso3", how="left"
    )
    matches = algo.peer_match(structural, covariates=usable, k=6)
    matches.to_csv(OUT / "peers.csv", index=False)
    print(f"\nmatched {len(matches)} countries to 6 peers each")
    for r in matches.head(3).itertuples():
        print(f"  {r.country}: {', '.join(r.peers)}")

    merged = card.merge(ext_df, on="iso3", how="left")
    gap_ed = algo.peer_benchmark(merged, matches, "ed_post", lower_is_better=False)
    gap_wait = algo.peer_benchmark(merged, matches, "wait_post", lower_is_better=True)
    gap_ed.to_csv(OUT / "peer_gap_ed.csv", index=False)
    gap_wait.to_csv(OUT / "peer_gap_elective.csv", index=False)
    print("\nED compliance vs matched peers (most behind first):")
    print(gap_ed.head(6)[["country", "own", "peer_mean", "gap", "z_vs_peers", "verdict"]].to_string(index=False))
    print("\nElective wait vs matched peers (most behind first):")
    print(gap_wait.head(6)[["country", "own", "peer_mean", "gap", "z_vs_peers", "verdict"]].to_string(index=False))
    mismatch = (gap_ed["verdict"] != gap_wait["verdict"]).sum()
    print(f"\nCountries whose peer verdict differs between ED and elective care: {mismatch}/{len(gap_ed)}")

    banner("5. REGION-LEVEL ALGORITHMS")
    region_series = con.execute(
        "SELECT system_id, year_quarter, avg(elective_wait_weeks) AS v FROM v_perf GROUP BY 1,2"
    ).df()
    cps = algo.recovery_change_points(region_series, "v")
    cps.to_csv(OUT / "change_points.csv", index=False)
    turned = cps.dropna(subset=["break_point"])
    print(f"regions with a detected turn: {len(turned)}/{len(cps)}")
    if not turned.empty:
        print(turned["direction"].value_counts().to_string())
        print("\n  turn quarters (top 6 by frequency):")
        print("   ", turned["break_point"].value_counts().head(6).to_dict())

    # How far back from peak, not just when the shock landed.
    recov = algo.recovery_from_peak(region_series, "v")
    recov.to_csv(OUT / "recovery_from_peak.csv", index=False)
    if not recov.empty:
        print("\nrecovery status by region (elective wait, after each region's peak):")
        print(recov["status"].value_counts().to_string())
        print(f"  median recovered: {recov['recovered'].median():.2f} weeks")
        print(f"  median % of peak recovered: {recov['pct_of_peak_recovered'].median():.0f}%")

    anomalies = algo.anomaly_scan(
        con.execute(
            "SELECT system_id, year_quarter, pandemic_phase, icu_occupancy_pct FROM v_perf"
        ).df(),
        "icu_occupancy_pct",
    )
    anomalies.to_csv(OUT / "anomalies.csv", index=False)
    print(f"\nICU anomalies flagged (>4.5 robust z, >=5% relative deviation): {len(anomalies)}")
    if not anomalies.empty:
        by_phase = anomalies["phase"].value_counts()
        acute = int(by_phase.get("Acute Pandemic", 0))
        print(f"  {acute}/{len(anomalies)} fall inside the acute pandemic window "
              f"({acute / len(anomalies) * 100:.0f}%) - the shock, not noise")
        print(anomalies.head(4)[["group", "period", "phase", "value",
                                 "baseline_median", "robust_z", "direction"]].to_string(index=False))

    risk = algo.forecast_breach_risk(
        con.execute("SELECT system_id, year_quarter, icu_occupancy_pct FROM v_perf").df(),
        "icu_occupancy_pct", threshold=85.0, horizon=4, direction="above",
    )
    risk.to_csv(OUT / "breach_risk.csv", index=False)
    at_risk = risk[risk["breach_risk"] > 0.5]
    print(f"regions with >50% modelled risk of breaching 85% ICU occupancy: {len(at_risk)}/{len(risk)}")

    banner("6. AVOIDABLE WASTE")
    waste = metrics.waste(con)
    waste.to_csv(OUT / "waste_by_country.csv", index=False)
    totals = metrics.waste_totals(con)
    (OUT / "waste_totals.json").write_text(json.dumps(totals, indent=2))
    print(f"basis: {totals['basis']}, {totals['countries']} countries, "
          f"{totals['population']/1e9:.2f}bn people")
    print(f"  benchmark    : {totals['benchmark_source']}")
    print(f"  addressable  : {totals['addressable_fraction']*100:.0f}% of gap to cohort best practice")
    print(f"  bed-days     : {totals['bed_days']:,.0f}  ({totals['bed_days_per_1000_pop']:.1f} per 1,000 people)")
    print(f"  implied cost : ${totals['cost_usd']:,.0f}  (${totals['cost_usd_per_capita']:.2f} per person)")
    print(f"  implied CO2e : {totals['co2e_tonnes']:,.0f} t "
          f"(range {totals['co2e_tonnes_low']:,.0f} - {totals['co2e_tonnes_high']:,.0f} t)")
    print("\ntop 5 by avoidable bed-days:")
    print(waste.head(5)[["iso3", "total_avoidable_bed_days", "avoidable_cost_usd", "avoidable_co2e_tonnes"]].to_string(index=False))

    banner("6b. SUPPLY AVAILABILITY & PROCUREMENT (modelled)")
    supply = metrics.supply_pressure(con)
    supply.to_csv(OUT / "supply_pressure.csv", index=False)
    proc = metrics.procurement_priorities(con, supply)
    proc.to_csv(OUT / "procurement_priorities.csv", index=False)
    redist = metrics.redistribution_matches(con, supply)
    redist.to_csv(OUT / "redistribution_matches.csv", index=False)
    cross = metrics.cross_country_dispatch(con, supply)
    cross.to_csv(OUT / "cross_country_dispatch.csv", index=False)
    print("most supply-stressed regions (modelled coverage gap, latest quarter):")
    print(supply.head(6)[["system_id", "iso3", "demand_index", "capacity_index",
                          "coverage_gap", "stress_band"]].to_string(index=False))
    print(f"\nregions in the top stress band: {(supply['stress_band'] == 'Critical').sum()}/{len(supply)}")
    print("\nprocurement priority list (spend to close the gap):")
    print(proc.head(6)[["rank", "system_id", "iso3", "coverage_gap",
                        "est_cost_usd", "patients_reachable"]].to_string(index=False))
    print(f"\nredistribution matches found: {len(redist)}")
    if not redist.empty:
        print(redist.head(5)[["country", "from_region", "to_region",
                              "transfer_index", "patients_redirected"]].to_string(index=False))
    print(f"\ncross-country dispatch (same income group): {len(cross)} pairs")
    if not cross.empty:
        print(cross.head(5)[["income_group", "from_country", "to_country",
                             "transfer_index", "patients_redirected"]].to_string(index=False))

    banner("7. BUDGET ALLOCATION DEMO")
    sample = card.iloc[0]
    levers = [
        algo.Lever("Nursing hours", "FTE-equivalent", 6.0, 55_000, 220.0, 0.7,
                   "closes part of the nurses-per-1,000 gap to peer benchmark"),
        algo.Lever("Bed capacity", "beds", 1.4, 120_000, 180.0, 0.5,
                   "net additional staffed beds"),
        algo.Lever("Discharge pathway", "pathway redesign", 0.9, 300_000, 900.0, 1.0,
                   "reduces average length of stay toward peer benchmark"),
    ]
    alloc = algo.allocate_budget(
        levers, budget_usd=10_000_000,
        population_thousands=float(sample["population_millions"]) * 1000.0,
    )
    print(f"country: {sample['iso3']}, budget $10,000,000")
    print(f"  spent        : ${alloc.spend:,.0f}")
    print(f"  patients     : {alloc.patients_served:,.0f}")
    print(f"  bed-days cut : {alloc.bed_days_avoided:,.0f}")
    print(f"  CO2e avoided : {alloc.co2e_tonnes_avoided:,.1f} tonnes")
    print(f"  unspent      : ${alloc.unspent:,.0f}")
    for lever in levers:
        n = sum(1 for c in alloc.chosen if c["lever"] == lever.name)
        spend = sum(c["cost_usd"] for c in alloc.chosen if c["lever"] == lever.name)
        print(f"    {lever.name:20s} {n:2d}/{40} increments  ${spend:>12,.0f}")

    banner("8. BUNDLE")
    bundle = {
        "has_regions": has_regions,
        "phase": phase, "elective": elective, "workforce": workforce,
        "corr": corr, "card": card, "decomposition": both,
        "peers": matches, "gap_ed": gap_ed, "gap_wait": gap_wait,
        "change_points": cps, "recovery": recov,
        "anomalies": anomalies, "risk": risk,
        "waste": waste, "waste_totals": totals,
        "supply": supply, "procurement": proc, "redistribution": redist,
        "cross_country": cross,
        "external": ext_df, "citations": ext.citation_index(),
        "factors": ext.load_reference_factors(),
        "allocation_demo": alloc,
    }
    banner("9. THE SDG 12 CHARGE SHEET")
    charge = prooflayer.claims(con, bundle)
    charge.to_csv(OUT / "proof_claims.csv", index=False)
    bundle["proof"] = charge
    print(charge[["id", "headline", "value", "sdg_target"]].to_string(index=False))
    for r in charge.itertuples():
        print(f"\n  [{r.id} \u00b7 SDG {r.sdg_target}] {r.headline}")
        print(f"    {r.method}")

    banner("10. THE LIVE BOARD (stock, beds, doctors)")
    stock = netlayer.stock_bundle(con)
    radar = netlayer.capacity_radar(con, supply=supply)
    pairs = netlayer.radar_matches(radar)
    docs = netlayer.doctor_network(con, supply=supply)
    bundle["stock"] = stock
    bundle["radar"] = radar
    bundle["radar_pairs"] = pairs
    bundle["doctors"] = docs
    print("  stock at risk 45d :", f"{stock['totals']['at_risk']} batches",
          f"${stock['totals']['at_risk_usd']:,.0f}")
    print("  rescuable now     :", f"{stock['totals']['rescuable']} batches",
          f"${stock['totals']['rescuable_usd']:,.0f}")
    print("  rescue matches    :", stock["totals"]["matched"],
          f"${stock['totals']['matched_usd']:,.0f}")
    print("  radar             :", int(radar["full"].sum()), "critical,",
          int(radar["idle"].sum()), "idle,",
          int(pairs["resolvable_domestically"].sum()), "domestically resolvable")
    print("  doctors           :", docs["totals"]["requests"], "requests,",
          docs["totals"]["matched"], "filled,",
          docs["totals"]["shifts_assigned"], "shifts")
    stock["risk"].to_csv(OUT / "stock_risk.csv", index=False)
    stock["matches"].to_csv(OUT / "stock_matches.csv", index=False)
    docs["requests"].to_csv(OUT / "doctor_requests.csv", index=False)
    docs["matches"].to_csv(OUT / "doctor_matches.csv", index=False)
    docs["curve"].to_csv(OUT / "doctor_curve.csv", index=False)

    banner("11. THE DISPATCH SERVICE (what leaves the app)")
    # The same engine, expressed as orders. This is the artefact a logistics
    # team loads into whatever they already run - the console is the demo, the
    # order file is the product. src/service.py serves the identical rows over
    # HTTP, so the app and the API can never drift.
    region_country = con.execute(
        "SELECT DISTINCT system_name, country_name FROM v_perf").df() \
        .set_index("system_name")["country_name"].to_dict()
    orders = servicelayer.to_orders(stock["matches"], inv.load_ledger(),
                                    region_country)
    orders.to_csv(OUT / "transfer_orders.csv", index=False)
    bundle["orders"] = orders
    print("  transfer orders   :", f"{len(orders)} rows",
          f"${orders['value_usd'].sum():,.0f}",
          f"({int((orders['from_country'] != orders['to_country']).sum())} cross-border)")
    print("  priority          :",
          ", ".join(f"{k} {v}" for k, v in
                    orders["priority"].value_counts().items()))

    banner("12. PREDICTIVE ML ENGINE (elective_wait_weeks)")
    ml_metrics = mllayer.load_metrics()
    if not (OUT / "ml_predictions.csv").exists() or "cv5_oof" not in ml_metrics:
        ml_metrics = mllayer.train()
    ml_preds = pd.read_csv(OUT / "ml_predictions.csv")
    bundle["ml"] = {
        "metrics": ml_metrics,
        "predictions": ml_preds,
    }
    ch = ml_metrics["chosen"]
    cv = ml_metrics.get("cv5_oof", ch)
    print(f"  chosen model      : {ml_metrics['chosen_model']} (scikit-learn)")
    print(f"  holdout (n={ml_metrics['n_test']}) : R2={ch['r2']:.3f}, "
          f"RMSE={ch['rmse']:.2f}w, MAE={ch['mae']:.2f}w")
    print(f"  5-fold OOF CV     : R2={cv['r2']:.3f}, RMSE={cv['rmse']:.2f}w, MAE={cv['mae']:.2f}w")

    with (OUT / "analysis.pkl").open("wb") as fh:
        pickle.dump(bundle, fh)
    print(f"wrote {OUT / 'analysis.pkl'}")
    return bundle


if __name__ == "__main__":
    run()
