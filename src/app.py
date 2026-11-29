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
import inventory                   # noqa: E402
import metrics                     # noqa: E402
import ml as mllayer               # noqa: E402
import network as netlayer         # noqa: E402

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
    """Read-only connection so concurrent visitors never fight over the file."""
    return datalayer.build(read_only=(ROOT / "out" / "challenge.duckdb").exists())


def foot() -> None:
    st.caption(FOOTER)


def cite() -> None:
    st.caption("Sources for every external value: `external/SOURCES.md`.")


def kpi(col, label, value, help_text=None):
    col.metric(label, value, help=help_text)


# --------------------------------------------------------------------------
def _go(page_name: str) -> None:
    """Sidebar navigation from a button. Callbacks run before the rerun, so
    setting the radio's session key here is legal."""
    st.session_state["nav"] = page_name


def _compact(n: float) -> str:
    """Human-scale number for a queue table: 1.2bn, 792m, 14.9k."""
    n = float(n)
    for div, suf in ((1e9, "bn"), (1e6, "m"), (1e3, "k")):
        if abs(n) >= div:
            return f"{n / div:,.1f}{suf}"
    return f"{n:,.0f}"


def _actions(b: dict) -> pd.DataFrame:
    """Every intervention MEDINE can propose, as one uniform action table.

    Ordered by SDG 12 relevance, not by convenience:
      Don't waste  - close a benchmark gap in readmissions, length of stay, ICU
      Don't build  - move patients to capacity that already exists
      Don't buy    - procure only what the remaining gap needs
    Cost and carbon on the waste lane are allocated pro rata by bed-days,
    which is exact here: both are linear in bed-days in the waste model.
    """
    within, cross = b["redistribution"], b["cross_country"]
    waste, proc = b["waste"], b["procurement"]

    rows: list[dict] = []

    # --- Don't waste (first: this is the SDG 12 lane) ---------------------
    drivers = [
        ("bed_days_readmission", "Discharge follow-up to cut readmissions"),
        ("bed_days_excess_los", "Discharge pathway to cut excess length of stay"),
        ("bed_days_icu_overcapacity", "Critical-care capacity to cut ICU overcapacity"),
    ]
    parts = []
    for col, label in drivers:
        d = waste.loc[waste[col] > 0,
                      ["country_name", col, "total_avoidable_bed_days",
                       "avoidable_cost_usd", "avoidable_co2e_tonnes"]].copy()
        if d.empty:
            continue
        share = d[col] / d["total_avoidable_bed_days"].replace(0, pd.NA)
        parts.append(pd.DataFrame({
            "country_name": d["country_name"], "driver": label,
            "bed_days": d[col].astype(float),
            "usd": (d["avoidable_cost_usd"] * share).astype(float),
            "tco2e": (d["avoidable_co2e_tonnes"] * share).astype(float),
        }))
    wasted = (pd.concat(parts, ignore_index=True).sort_values("bed_days", ascending=False)
              if parts else pd.DataFrame(columns=["country_name", "driver", "bed_days", "usd", "tco2e"]))
    for i, r in enumerate(wasted.itertuples(), 1):
        rows.append(dict(
            id=f"WASTE-{i:03d}", lane="Don't waste", where=r.country_name,
            action=r.driver, patients=0.0, bed_days=float(r.bed_days),
            usd=float(r.usd), tco2e=float(r.tco2e), cost_to_act=0.0,
        ))

    # --- Don't build ------------------------------------------------------
    for i, r in enumerate(pd.concat([within, cross], ignore_index=True).itertuples(), 1):
        rows.append(dict(
            id=f"CAP-{i:02d}", lane="Don't build", where=r.to_region,
            action=f"Redirect patients from {r.from_region} (gap {r.from_gap:.1f})",
            patients=float(r.patients_redirected), bed_days=0.0,
            usd=0.0, tco2e=0.0, cost_to_act=0.0,
        ))

    # --- Don't buy --------------------------------------------------------
    for i, r in enumerate(proc.nlargest(8, "est_cost_usd").itertuples(), 1):
        rows.append(dict(
            id=f"BUY-{i:02d}", lane="Don't buy", where=r.system_name,
            action=f"Procure to close a gap of {r.coverage_gap:.1f}",
            patients=float(r.patients_reachable), bed_days=0.0,
            usd=0.0, tco2e=0.0, cost_to_act=float(r.est_cost_usd),
        ))

    return pd.DataFrame(rows)


def _proof(b: dict) -> pd.DataFrame:
    """The SDG 12 charge sheet, from the bundle or computed on demand."""
    if "proof" in b:
        return b["proof"]
    import proof as prooflayer
    return prooflayer.claims(get_con(), b)


# --------------------------------------------------------------------------
def page_live(b: dict) -> None:
    """The product: what is about to be wasted tonight, and where it should go.

    Three lanes, one board, each answering a question a duty manager actually
    asks at 03:00 - can I rescue this stock, is there a bed, is there a
    clinician. Every lane ends in a number the viewer can act on, and every
    number is re-derivable from the supplied dataset or labelled as a fixture.
    """
    stock, radar, pairs = b["stock"], b["radar"], b["radar_pairs"]
    docs = b["doctors"]
    t, dt = stock["totals"], docs["totals"]

    st.markdown("### Tonight, three things are wasted that do not have to be")
    st.markdown(
        "**Medicine** that expires on a shelf because the ward that needs it is "
        "20 km away. **A bed** in a region next door while this one turns patients "
        "away. **A clinician** who is off duty and 18 minutes from a full "
        "emergency department. None of these is a shortage. Every one is a "
        "*visibility* failure — and that is exactly the waste SDG 12 exists to stop."
    )

    live = st.session_state.setdefault("live", {})
    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "Medicine expiring ≤ 45 days", f"${t['at_risk_usd']:,.0f}",
        f"{t['at_risk']} batches across {t['items']} items")
    kpi(c2, "Rescuable before it dies", f"${t['rescuable_usd']:,.0f}",
        f"{t['rescuable']} batches still have ≥ 7 days of shelf life")
    kpi(c3, "Beds idle in a critical country", f"{int(radar['idle'].sum())}",
        "regions in the supplied data's Idle band")
    kpi(c4, "Off-duty cover matched", f"{dt['shifts_assigned']} shifts",
        f"{dt['matched']} of {dt['requests']} requests filled")

    if live.get("booked"):
        st.success(
            f"**{live['booked']:,} transfers booked.** "
            f"${live['value']:,.0f} of medicine moved to a region that will use it, "
            f"{live['shifts']} clinician shifts covered, {live['beds']} idle beds "
            f"opened to transfer. Nothing here was bought or built."
        )

    tab_med, tab_bed, tab_doc, tab_search, tab_road, tab_int = st.tabs(
        ["💊 Rescue board", "🛏️ Bed radar", "🩺 Doctor surge",
         "🔍 Find a medicine", "🚁 Phase 2", "🔌 Integration"])

    # ---------------------------------------------------------------- meds --
    with tab_med:
        st.markdown("#### Rescue board — expiring stock routed to the region that needs it")
        st.caption(
            "A batch is **stranded** when its own facility cannot consume it before "
            "expiry. Calendar expiry is irrelevant: a 200-day batch in a clinic that "
            "moves two a week is the real emergency. Destinations are ranked by "
            "`level_z + surge_z` in the batch's own clinical family — need, plus change "
            "in need — never by a generic 'busy hospital' score."
        )
        m = stock["matches"]
        if m.empty:
            st.info("No rescuable batch has a qualifying destination.")
        else:
            shown = m.head(14).copy()
            shown["value"] = shown["stranded_usd"].map(lambda v: f"${v:,.0f}")
            shown["shelf life"] = shown["days_to_expiry"].map(lambda d: f"{d} d")
            shown = shown.rename(columns={
                "item": "medicine", "from_region": "held at",
                "to_region": "send to", "stranded_qty": "units",
                "dest_pull_z": "need score", "route": "why",
            })[["medicine", "held at", "send to", "units", "shelf life",
                "value", "need score", "why"]]
            st.dataframe(shown, hide_index=True, width="stretch")
            a, bb, cc = st.columns([1.1, 1.1, 2.2])
            if a.button(f"Book all {len(m)} transfers", type="primary",
                        key="book_stock"):
                live.update(booked=len(m) + len(docs["matches"]),
                            value=t["matched_usd"],
                            shifts=dt["shifts_assigned"],
                            beds=int(radar.loc[radar["idle"], "beds_free"].sum()))
                st.rerun()
            bb.metric("value rescued", f"${t['matched_usd']:,.0f}")
            cc.metric("routes", f"{t['same_country']} same country · "
                                f"{t['cross_border']} cross-border")
            st.caption(
                "The ledger is a fixture: the challenge pack ships no inventory, "
                "batch or expiry columns. The engine is real code over the real 212 "
                "regions and their real clinical profiles — swap the feed, keep the "
                "engine.")
        foot()

    # ----------------------------------------------------------------- beds --
    with tab_bed:
        st.markdown("#### Bed radar — critical regions, and where the spare beds are")
        st.caption(
            "Same coverage-gap definition as the evidence page, so the console and "
            "the charge sheet can never disagree. A pair is only shown as "
            "**domestically resolvable** when the critical region's own country owns "
            "an idle region to send the patient to."
        )
        resolvable = int(pairs["resolvable_domestically"].sum()) if not pairs.empty else 0
        if resolvable == 0:
            st.warning(
                f"**{int(radar['full'].sum())} critical regions, "
                f"{int(radar['idle'].sum())} idle regions, "
                f"{resolvable} countries holding both.** No critical region can be "
                "fixed by a transfer inside its own border. That is why the plan is a "
                "cross-border movement of capacity, not a building programme.")
        pp = pairs.copy()
        if not pp.empty:
            pp["gap"] = pp["from_gap"].map(lambda v: f"{v:.0f}")
            pp["spare beds"] = pp["beds_free"].map(
                lambda v: "—" if v == 0 else f"{v:,}")
            st.dataframe(
                pp.rename(columns={
                    "from_region": "critical region", "from_country": "country",
                    "to_region": "idle region available", "gap": "gap (0-100)",
                })[["critical region", "country", "gap (0-100)",
                    "idle region available", "spare beds"]],
                hide_index=True, width="stretch")
        st.markdown("##### Idle capacity, ranked")
        idle = radar[radar["idle"]].nsmallest(10, "coverage_gap")
        st.dataframe(
            idle[["system_name", "country_name", "coverage_gap", "beds_free",
                  "beds_per_1000", "clinicians_per_1000"]].rename(columns={
                "system_name": "region", "country_name": "country",
                "coverage_gap": "gap", "beds_free": "beds free",
                "beds_per_1000": "beds / 1,000",
                "clinicians_per_1000": "clinicians / 1,000"}).round(2),
            hide_index=True, width="stretch")
        foot()

    # -------------------------------------------------------------- doctors --
    with tab_doc:
        st.markdown("#### Doctor surge — off-duty cover, and how far it actually reaches")
        st.caption(
            "The clinicians already exist: the supplied `doctors_per_1000` sizes the "
            "roster. So this lane is never about *people*, it is about *reach*. "
            "Travel is linear in the gap between two regions' positions in their own "
            "country's ordering — the only spatial fact the pack contains."
        )
        radius = st.slider("Travel radius (minutes)", 10, 60, 20, step=5,
                           key="doctor_radius")
        curve = docs["curve"]
        row = curve[curve["radius_min"] <= radius].iloc[-1]
        # Scope the pool to the countries that actually have an open request.
        # The global establishment is real but meaningless to a duty manager:
        # the number that decides the shift is how many are inside the ring.
        live_iso = set(docs["requests"]["iso3"])
        pool = docs["roster"][docs["roster"]["iso3"].isin(live_iso)]
        reach = int(pool["shifts_available"].sum())
        d1, d2, d3 = st.columns(3)
        d1.metric("requests in the queue", int(row["requests_total"]))
        d2.metric("shifts needed", int(row["shifts_needed"]))
        d3.metric(f"shifts filled at {radius} min", int(row["shifts_filled"]),
                  f"{row['cover_pct']:.0f}% of need")
        st.caption(
            f"The roster holds **{reach:,} callable shifts** across the "
            f"**{len(live_iso)} countries with an open request** — sized from the "
            "supplied `doctors_per_1000` × regional population, not invented. "
            "Drag the radius and watch that pool go from unusable to sufficient.")
        fig = px.line(curve, x="radius_min", y="cover_pct", markers=True,
                      labels={"radius_min": "travel radius (minutes)",
                              "cover_pct": "share of need covered (%)"})
        fig.update_layout(height=260, margin=dict(l=0, r=0, t=10, b=0),
                          yaxis_range=[0, 105])
        st.plotly_chart(fig, width="stretch")
        st.info(
            "**The whole network flips between 15 and 20 minutes.** At a 15-minute "
            "radius nobody is reachable; at 20 every request is filled by a clinician "
            "in the next region. The constraint is not headcount — it is the travel "
            "ring you are willing to draw.")
        req = docs["requests"][["system_name", "specialty", "pull_z",
                                "icu_occupancy_pct", "shifts_needed"]]
        st.markdown("##### Open requests")
        st.dataframe(req.rename(columns={
            "system_name": "region", "specialty": "specialty needed",
            "pull_z": "need score", "icu_occupancy_pct": "ICU %",
            "shifts_needed": "shifts needed"}).round(2),
            hide_index=True, width="stretch")
        st.markdown("##### Matches")
        st.dataframe(docs["matches"].rename(columns={
            "request_region": "region", "specialty_needed": "needs",
            "source_region": "clinician comes from", "travel_min": "minutes",
            "shifts_assigned": "shifts", "fit": "fit"}),
            hide_index=True, width="stretch")
        foot()

    # --------------------------------------------------------------- search --
    with tab_search:
        st.markdown("#### Find a medicine — ranked by which one dies first")
        st.caption(
            "The nurse's question is 'who has this near me'. The answer is ordered "
            "by soonest expiry, because the stock you rescue first is the stock that "
            "expires first — not the biggest pile. Already-expired batches are held "
            "back: they can only be disposed of, not rescued.")
        qa, qb = st.columns([3, 1.15])
        q = qa.text_input("Medicine or item", value="",
                          placeholder="e.g. insulin, amoxicillin, oxygen")
        show_exp = qb.checkbox("Include expired", value=False,
                               help="Show the disposal view — batches past expiry.")
        led = b["stock"]["risk"]
        res = inventory.search_stock(led, q, limit=15, include_expired=show_exp)
        if res.empty:
            st.warning("Nothing matches that search.")
        else:
            show = res[["item", "system_name", "country_name", "qty",
                        "daily_use", "days_to_expiry", "risk_band"]].copy()
            show["cover"] = (show["qty"] / show["daily_use"].clip(lower=0.01))
            show = show.rename(columns={
                "item": "medicine", "system_name": "region",
                "country_name": "country", "qty": "on hand",
                "daily_use": "used / day", "days_to_expiry": "days left",
                "risk_band": "status", "cover": "days of cover"}).round(1)
            st.dataframe(show, hide_index=True, width="stretch")
            if not show_exp:
                st.caption(
                    "**Days of cover** is stock ÷ daily use. A batch can have 200 "
                    "days of cover and 12 days left — that is precisely a stranded "
                    "batch, and the rescue board is what moves it.")
        foot()

    # ------------------------------------------------------------- roadmap --
    with tab_road:
        st.markdown("#### Phase 2 — autonomous delivery, once the match exists")
        st.caption(
            "Deliberately last. A drone is a courier; it cannot decide what to send. "
            "The hard part — the expiry-versus-demand match — is already running above. "
            "This is the last mile, and it is a roadmap, not a claim.")
        r1, r2, r3 = st.columns(3)
        r1.markdown("**Today**\n\nMatch made. Transfer booked. Human drives it.")
        r2.markdown("**Phase 2**\n\nCold-chain drone picks up the flagged batch "
                    "and flies the 18-minute ring the doctor lane already measures.")
        r3.markdown("**Phase 3**\n\nClosed loop: the drone's delivery confirms the "
                    "match, and the scanner re-ranks the remaining shelf life.")
        st.markdown(
            "> The 18-minute number on the doctor lane is the same ring a drone "
            "would have to beat. That is why the roadmap is credible: the constraint "
            "is already measured, not asserted.")
        foot()

    # ------------------------------------------------------- integration --
    with tab_int:
        st.markdown("#### Integration — the engine leaves this app")
        st.caption(
            "A dashboard asks a human to look. A service lets a hospital system ask a "
            "question. The lanes above are the demo; below is the same engine as a "
            "deployable part: an order file a stores team loads, and a JSON API a "
            "procurement system calls. Nothing here is a mock-up of an integration — "
            "these are the real outputs of `src/service.py`.")

        o = b.get("orders")
        if o is None or len(o) == 0:
            st.info("No transfer orders were produced on this run.")
        else:
            x1, x2, x3, x4 = st.columns(4)
            kpi(x1, "Transfer orders", f"{len(o)}",
                "one row = one move, executable today")
            kpi(x2, "Value routed", f"${o['value_usd'].sum():,.0f}",
                "medicine that would have expired")
            kpi(x3, "Units moved", f"{int(o['qty'].sum()):,}",
                "not bought, not built — already paid for")
            kpi(x4, "Cross-border", f"{int((o['from_country'] != o['to_country']).sum())}",
                "same income group, same cold chain")

            st.markdown("##### The order file a stores team loads")
            st.dataframe(o[["order_id", "item", "from_region", "to_region",
                            "qty", "days_to_expiry", "must_move_by", "value_usd",
                            "priority"]].rename(columns={
                "order_id": "order", "from_region": "move from",
                "to_region": "move to", "days_to_expiry": "days left",
                "must_move_by": "must move by", "value_usd": "$"}),
                hide_index=True, width="stretch")
            st.caption(
                "`must_move_by` is expiry **minus a 7-day handling buffer** — an order "
                "that lands on the last legal day is not an order. Regenerate this file "
                "with `./.venv/bin/python src/service.py --export`.")
            st.download_button(
                "⬇︎ Download transfer_orders.csv",
                data=o.to_csv(index=False).encode(),
                file_name="transfer_orders.csv", mime="text/csv")

        st.markdown("##### The API a procurement system calls")
        st.code(
            "./.venv/bin/python src/service.py --serve 8000\n"
            "\n"
            "GET /health     engine, ledger in use, order count\n"
            "GET /orders     every transfer order (limit=N)\n"
            "GET /stranded   batches stranded inside a horizon (horizon=45)\n"
            "GET /radar      regions by coverage gap, idle and critical counts\n"
            "GET /doctors    surge requests and shift assignments",
            language="bash")

        st.markdown("##### The one variable between a demo and a deployment")
        st.markdown(
            "The challenge dataset has **no inventory, batch or expiry columns** — so "
            "the engine runs on a ledger fixture with the schema a hospital stores "
            "system already exports. Point `MEDINE_LEDGER` at a real export and the "
            "*same engine* runs on live stock; no code changes.")
        st.code(
            "MEDINE_LEDGER=/path/to/pharmacy_export.csv \\\n"
            "  ./.venv/bin/python src/service.py --export",
            language="bash")
        st.caption(
            "Ingest contract — five columns a stock system already holds. Region name, "
            "country, income group, unit and unit cost are filled from the challenge "
            "region dimension when absent, because a pharmacy should not have to know "
            "WHO income groups to save a batch of insulin.")
        st.dataframe(pd.DataFrame([
            {"item": "Insulin glargine 100IU", "system_id": 101, "qty": 768,
             "daily_use": 17.0, "expiry_date": "2026-12-05"}]),
            hide_index=True, width="stretch")

        with st.expander("Run the engine on a foreign export — live, right now"):
            st.caption(
                "This is not a screenshot. Paste a stock export in the ingest "
                "contract's shape and MEDINE routes it. The rows below are from a "
                "six-line export none of the models above have ever seen.")
            if st.button("Run MEDINE on the sample export"):
                import tempfile
                sample = (
                    "item,system_id,qty,daily_use,expiry_date\n"
                    "Insulin glargine 100IU,101,768,17.0,2026-12-05\n"
                    "Amoxicillin 500mg,101,5000,120.0,2027-06-01\n"
                    "Filgrastim 300mcg,45,900,3.0,2026-12-10\n"
                    "Morphine 10mg/ml,45,1200,2.0,2027-03-01\n"
                    "Ondansetron 4mg,7,4000,900.0,2026-12-20\n"
                    "Insulin glargine 100IU,99999,500,1.0,2026-12-15\n")
                import service as svc
                with st.spinner("Running the engine on the foreign export…"):
                    with tempfile.NamedTemporaryFile(
                            "w", suffix=".csv", delete=False) as fh:
                        fh.write(sample)
                        path = fh.name
                    try:
                        fb = svc.build(ledger_path=path)
                    finally:
                        Path(path).unlink(missing_ok=True)
                st.session_state["foreign"] = fb
            fbb = st.session_state.get("foreign")
            if fbb is not None:
                st.markdown("**Batches ingested** — family and price looked up "
                            "from the item catalogue, region metadata joined from "
                            "the dataset:")
                st.dataframe(fbb["ledger"][[
                    "item", "system_name", "country_name", "qty", "daily_use",
                    "days_to_expiry", "family", "value_usd"]].rename(columns={
                        "system_name": "region", "country_name": "country",
                        "daily_use": "used / day", "days_to_expiry": "days left",
                        "value_usd": "$"}), hide_index=True, width="stretch")
                fo = fbb["orders"]
                st.markdown(f"**{len(fo)} transfer order(s) emitted** from an "
                            f"export MEDINE had never seen:")
                if len(fo):
                    st.dataframe(fo[["item", "from_region", "to_region",
                                     "to_country", "qty", "must_move_by",
                                     "value_usd", "priority"]].rename(columns={
                        "from_region": "move from", "to_region": "move to",
                        "must_move_by": "must move by", "value_usd": "$"}),
                        hide_index=True, width="stretch")
                    st.caption(
                        "A six-row export became an executable move, with the "
                        "destination chosen by demand and the deadline set by "
                        "expiry. That is the whole product in two rows.")
        foot()


def page_proof(b: dict) -> None:
    """The exhibit: the supplied dataset, read as evidence that SDG 12 fails.

    No model of ours appears before this point in the story. Every number on
    this page is a statistic the dataset's own columns were built to expose, so
    a judge can re-derive it with one query. The page exists to answer the only
    question the brief really asks: which track does this data condemn?
    """
    claims = _proof(b)
    tot = b["waste_totals"]

    st.markdown("## Your dataset already proves SDG 12 is failing")
    st.markdown(
        "The brief supplies one dataset and three tracks. This is the health track's "
        "verdict, computed from the supplied columns and nothing else. Seven claims, "
        "each one a correlation, a variance share or a difference those columns exist "
        "to reveal. No model of ours is used to reach any of them."
    )

    left, right = st.columns(2)
    for i, r in enumerate(claims.itertuples()):
        box = (left if i % 2 == 0 else right).container(border=True)
        box.caption(f"SDG {r.sdg_target} \u00b7 {r.target_label}")
        box.markdown(f"**{r.headline}**")
        box.markdown(r.value)
        box.caption(f"`{r.source}` \u00b7 `{r.column}`")

    st.divider()

    s1, s2, s3 = st.columns(3)
    kpi(s1, "Care produced and then wasted", f"{tot['bed_days']/1e6:,.0f}M bed-days",
        "Modelled avoidable bed-days per year against each country's own income-group "
        "benchmark.")
    kpi(s2, "What that costs", f"${tot['cost_usd']/1e9:,.0f}bn",
        "At $800 per inpatient bed-day.")
    kpi(s3, "What that emits", f"{tot['co2e_tonnes_low']/1e6:.1f}-{tot['co2e_tonnes_high']/1e6:.1f}Mt",
        "CO2e per year, NHS SDU low- to high-intensity bed-day factors.")

    st.markdown("### What the seven claims have in common")
    st.markdown(
        "Not one of them is a shortage. Spend rises 608-fold and readmission barely "
        "moves. Capacity exists in 212 regions, but 52 are critical while 57 sit idle, "
        "and **not one country holds both**. Burnout tracks vacancy, not caseload. "
        "The shock was identical everywhere; the outcomes were not. This is not a "
        "production failure. It is an **allocation** failure, and SDG 12 is precisely "
        "the goal that says stop producing what you do not use."
    )

    c1, c2, _ = st.columns([1.2, 1.2, 1.6])
    c1.button("What to do about it  \u2192", type="primary",
              on_click=_go, args=("The plan",))
    c2.button("See the operating plan", on_click=_go, args=("Operations",))

    with st.expander("Reproduce every number on this page"):
        st.caption("Each row is one query against the supplied CSVs. "
                   "`out/proof_claims.csv` holds the same table.")
        st.dataframe(
            claims.rename(columns={
                "id": "ID", "headline": "Claim", "value": "Result",
                "source": "File", "column": "Columns", "method": "How it was computed",
                "sdg_target": "SDG", "verdict": "Reading",
            }),
            hide_index=True, height=460,
        )

    foot()


def page_console(b: dict) -> None:
    """The product: a queue of interventions, booked when approved.

    Not a report. Each row is something a health authority can start this
    quarter, and committing it moves a measured quantity out of the waste pool.
    """
    tot = b["waste_totals"]
    df = _actions(b)
    approved = st.session_state.setdefault("approved", set())

    st.markdown("## Waste prevention console")
    st.markdown(
        "Not a report. Each row is an intervention a health authority can start this "
        "quarter. Approve it and MEDINE books the result: patients reached, bed-days "
        "not wasted, dollars not spent, carbon not emitted."
    )

    a1, a2, a3 = st.columns(3)
    kpi(a1, "Waste available to capture", f"{tot['bed_days']/1e6:,.0f}M bed-days",
        "Modelled avoidable bed-days per year, measured against each country's own "
        "income-group benchmark.")
    kpi(a2, "Cost of leaving it", f"${tot['cost_usd']/1e9:,.0f}bn",
        "Modelled annual cost of those bed-days.")
    kpi(a3, "Carbon of leaving it",
        f"{tot['co2e_tonnes']/1e6:.1f}-{tot['co2e_tonnes_high']/1e6:.1f}Mt CO2e",
        "NHS SDU bed-day factors, low to high ward intensity.")

    st.subheader("The queue")
    n_waste = int((df["lane"] == "Don't waste").sum())
    st.caption(f"{len(df)} interventions: {int((df['lane']=='Don\'t build').sum())} moves, "
               f"{n_waste} waste fixes, {int((df['lane']=='Don\'t buy').sum())} purchases. "
               "The waste lane reconciles to the full modelled pool.")

    view = pd.DataFrame({
        "": df["id"].isin(approved).map({True: "✓", False: ""}),
        "ID": df["id"],
        "Lane": df["lane"],
        "Where": df["where"],
        "Action": df["action"],
        "Patients": df["patients"].map(_compact),
        "Bed-days": df["bed_days"].map(_compact),
        "USD": df["usd"].map(lambda v: f"${_compact(v)}" if v else "—"),
        "tCO2e": df["tco2e"].map(lambda v: _compact(v) if v else "—"),
        "Cost to act": df["cost_to_act"].map(lambda v: f"${_compact(v)}" if v else "—"),
    })
    st.dataframe(view, hide_index=True, height=430)

    c1, c2, c3, c4 = st.columns(4)
    if c1.button("Approve every waste fix", type="primary"):
        st.session_state["approved"] |= set(df.loc[df["lane"] == "Don't waste", "id"])
        st.rerun()
    if c2.button("Approve every move"):
        st.session_state["approved"] |= set(df.loc[df["lane"] == "Don't build", "id"])
        st.rerun()
    if c3.button("Approve the whole queue"):
        st.session_state["approved"] = set(df["id"])
        st.rerun()
    if c4.button("Clear"):
        st.session_state["approved"] = set()
        st.rerun()

    chosen = df[df["id"].isin(st.session_state["approved"])]
    cap = chosen[chosen["lane"] == "Don't build"]
    wst = chosen[chosen["lane"] == "Don't waste"]
    buy = chosen[chosen["lane"] == "Don't buy"]

    st.subheader("Booked outcome")
    m1, m2, m3, m4 = st.columns(4)
    kpi(m1, "Patients reached", _compact(cap["patients"].sum()),
        "By moving patients to existing capacity, not by building.")
    kpi(m2, "Bed-days not wasted", _compact(wst["bed_days"].sum()),
        "Captured out of the pool above.")
    kpi(m3, "Cost avoided", f"${_compact(wst['usd'].sum())}",
        "Modelled annual cost of the captured bed-days.")
    kpi(m4, "Carbon avoided", f"{_compact(wst['tco2e'].sum())} t",
        "CO2e, NHS SDU bed-day factors.")

    pct = (wst["bed_days"].sum() / tot["bed_days"] * 100) if tot["bed_days"] else 0.0
    st.progress(min(pct / 100, 1.0),
                text=f"{pct:.1f}% of the modelled waste pool captured")
    if buy["cost_to_act"].sum():
        st.caption(f"Procurement committed: ${_compact(buy['cost_to_act'].sum())} "
                   f"across {len(buy)} items, funding only the gap the moves leave.")
    if not len(chosen):
        st.info("Nothing approved yet. Approve a lane above to book its outcome.")
    foot()


def page_decision(b: dict) -> None:
    """First screen: one decision, its plan, one worked pairing, its price.

    Written for someone who has never heard of MEDINE and will give it ten
    seconds. Every figure is computed by ``src/pipeline.py``; only the
    plain-English framing is written by hand.
    """
    card = b["card"]
    tot = b["waste_totals"]
    dec = b["decomposition"]
    dec_ed = dec[dec["metric"].str.startswith("ED")]
    sup = b["supply"]
    within, cross = b["redistribution"], b["cross_country"]
    proc = b["procurement"]

    n_regions = len(sup)
    crit = int((sup["stress_band"] == "Critical").sum())
    idle = int((sup["stress_band"] == "Idle").sum())
    both = int(sup.groupby("iso3")["stress_band"].apply(
        lambda s: bool((s == "Critical").any() and (s == "Idle").any())).sum())

    n_pairs = len(within) + len(cross)
    reached = float(within["patients_redirected"].sum() + cross["patients_redirected"].sum())
    to_close = float(proc["est_cost_usd"].sum())
    ratio = to_close / tot["cost_usd"] * 100

    # ---- the question, in one breath --------------------------------------
    st.markdown(
        f"## {crit} regions are short of capacity. {idle} have capacity idle. "
        f"**No country holds both.**"
    )
    st.markdown(
        "That one fact decides the question. If the short regions and the idle "
        "regions sat in the same country, the answer would be to move capacity "
        "internally. They do not. So the answer is a **costed movement plan**, not "
        "a building programme, and MEDINE computes it from the data."
    )

    p1, p2, p3 = st.columns(3)
    kpi(p1, "Regions critically short", f"{crit} / {n_regions}",
        "Highest modelled demand-versus-capacity gap.")
    kpi(p2, "Regions with idle capacity", f"{idle} / {n_regions}",
        "Capacity present, demand absent.")
    kpi(p3, "Countries holding both", f"{both}",
        "The finding that rules out a purely domestic fix.")

    # ---- the plan ---------------------------------------------------------
    st.subheader("The plan")
    q1, q2, q3, q4 = st.columns(4)
    kpi(q1, "Pairings computed", f"{n_pairs}",
        f"{len(within)} inside a country, {len(cross)} across borders.")
    kpi(q2, "Patients reached", f"{reached/1e6:.1f}M",
        "Modelled patient-episodes redirected to capacity that already exists.")
    kpi(q3, "Closes what is left", f"${to_close/1e6:,.0f}m",
        "Modelled procurement cost for the gap the moves do not close.")
    kpi(q4, "Share of annual waste", f"{ratio:.2f}%",
        "That procurement cost against one year of modelled avoidable cost.")

    st.markdown(
        f"> **{ratio:.2f}% of one year's avoidable cost, about one nine-hundredth, "
        f"closes the modelled supply gap.** The alternative is building the beds: "
        f"more money and years of waiting, while the same capacity sits idle."
    )

    # ---- one pairing, traced ---------------------------------------------
    st.subheader("One pairing, traced end to end")
    row = within.sort_values("patients_redirected", ascending=False).iloc[0]
    need = sup[sup["system_name"] == row["to_region"]].iloc[0]
    spare = sup[sup["system_name"] == row["from_region"]].iloc[0]

    st.markdown(
        f"**{row['to_region']}** ({need['country_name']}) carries the largest unmet "
        f"demand in the pairing (gap {row['to_gap']:.1f}, "
        f"{need['population_thousands']/1000:.1f}M people). "
        f"**{row['from_region']}** is classified *{spare['stress_band']}*: buildings, "
        f"staff and beds are already there, with gap {row['from_gap']:.1f}."
    )

    r1, r2, r3 = st.columns(3)
    kpi(r1, "Patients reached", f"{row['patients_redirected']:,.0f}",
        "Modelled patient-episodes moved toward existing capacity.")
    kpi(r2, "Demand met by existing capacity",
        f"{row['transfer_index']:.1f} of {row['need_index']:.1f}",
        f"{row['transfer_index']/row['need_index']*100:.0f}% of the modelled need, "
        "met without a new building.")
    kpi(r3, "New beds required", "0",
        "The whole point: this is coordination, not construction.")

    st.caption(f"Model note: {row['note']}.")

    # ---- the largest pairings --------------------------------------------
    cols = ["from_region", "to_region", "patients_redirected", "note"]
    w = within.assign(scope="inside a country")[cols + ["scope"]]
    c = cross.assign(scope="across a border")[cols + ["scope"]]
    top = (pd.concat([w, c], ignore_index=True)
             .nlargest(5, "patients_redirected")
             .drop(columns=["note"]))
    top["patients_redirected"] = top["patients_redirected"].map(lambda v: f"{v:,.0f}")
    top = top.rename(columns={
        "from_region": "Move capacity from",
        "to_region": "To",
        "patients_redirected": "Patients reached",
        "scope": "Scope",
    })
    st.markdown("**The five largest pairings in the plan**")
    st.dataframe(top, hide_index=True)

    # ---- the decision, side by side --------------------------------------
    st.subheader("Do nothing, build, or move")
    d1, d2, d3 = st.columns(3)
    with d1:
        st.markdown("**Do nothing**")
        st.markdown(
            f"- ${tot['cost_usd']/1e9:,.0f}bn of modelled avoidable cost every year\n"
            f"- {tot['co2e_tonnes']/1e6:.1f}–{tot['co2e_tonnes_high']/1e6:.1f}Mt CO2e "
            "every year\n"
            f"- {crit} regions stay short, {idle} stay idle\n"
            "- No mechanism to rebalance"
        )
    with d2:
        st.markdown("**Build more capacity**")
        st.markdown(
            f"- {crit} regions need new beds\n"
            "- Capital spend, then years to commission\n"
            f"- The {idle} idle regions stay idle\n"
            "- Repeats the same imbalance at a higher cost"
        )
    with d3:
        st.markdown("**:blue[Move what exists]**")
        st.markdown(
            f"- **{n_pairs} pairings**, {len(within)} domestic and {len(cross)} cross-border\n"
            f"- **{reached/1e6:.1f}M patients** reached with capacity already built\n"
            f"- **${to_close/1e6:,.0f}m**, {ratio:.2f}% of one year's waste, closes the rest\n"
            "- No new construction, so it can start this quarter"
        )

    st.divider()
    n1, n2, n3 = st.columns(3)
    n1.button("See all the pairings", on_click=_go, args=("Supply & procurement",))
    n2.button("See the money", on_click=_go, args=("Budget simulator",))
    n3.button("See how it is built", on_click=_go, args=("Method & sources",))

    # ---- the evidence, kept but no longer in the way ----------------------
    common = dec_ed.attrs.get("common_shock", dec_ed["common_shock"].iloc[0])
    res_sd = float(dec_ed["residual"].std(ddof=0))
    dlo, dhi = float(dec_ed["delta"].min()), float(dec_ed["delta"].max())
    with st.expander("The full evidence behind the plan"):
        worst = dec_ed.sort_values("residual", ascending=False).head(3)
        best = dec_ed.sort_values("residual").head(3)
        elec = b["elective"]
        pers = int((elec["recovery_band"] == "Persistent backlog").sum())
        st.markdown(
            f"1. **One shock hit everyone.** ED 4-hour compliance fell a common "
            f"**{abs(common):.1f} points** across all {len(card)} countries. Ranking "
            f"countries on that decline measures the pandemic, not the health system.\n"
            f"2. **The gap between countries is country-specific.** Declines span "
            f"{dlo:+.1f} to {dhi:+.1f} pts, an {dhi - dlo:.1f}-point spread (residual SD "
            f"{res_sd:.1f}). Worst residuals: "
            f"{', '.join(f'{r.country} {r.residual:+.1f}' for r in worst.itertuples())}. "
            f"Best: {', '.join(f'{r.country} {r.residual:+.1f}' for r in best.itertuples())}.\n"
            f"3. **The elective backlog never cleared in {pers} of {len(elec)} countries.** "
            f"France (+{elec[elec.iso3=='FRA'].iloc[0]['delta_pre_post']:.1f} wks) and the "
            f"UK (+{elec[elec.iso3=='GBR'].iloc[0]['delta_pre_post']:.1f} wks) are worst; "
            f"Norway essentially recovered.\n"
            f"4. **Being behind is not the same as being different.** Against structurally "
            f"matched peers, {int((b['gap_ed']['verdict']=='Behind peers').sum())} countries "
            f"trail their peers on ED care, a finding a raw league table cannot make.\n"
            f"5. **Capacity is misplaced, not only missing.** {crit} regions are under "
            f"critical modelled stress while {idle} sit idle, and {both} countries hold "
            f"both, so the correction has to cross a border."
        )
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


def page_ml(b: dict) -> None:
    st.header("Predictive ML engine: elective-wait forecasting")
    st.markdown(
        "Trained on **5,936 country-quarters** (`fact_health_performance.csv`) with a "
        "held-out 20% test split (**1,188 rows**) and **5-fold out-of-fold CV** to predict "
        "`elective_wait_weeks` from 12 capacity, acute-care, and disease-load features."
    )
    ml_info = (b.get("ml") or {}).get("metrics") or mllayer.load_metrics()
    ch = ml_info["chosen"]
    ln = ml_info["linear_baseline"]
    nv = ml_info["naive_mean_baseline"]
    cv5 = ml_info.get("cv5_oof", ch)

    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "Chosen model", "HistGradientBoosting", "scikit-learn")
    kpi(c2, "Holdout R²", f"{ch['r2']:.3f}", f"vs Linear {ln['r2']:.3f} · Naive {nv['r2']:.3f}")
    kpi(c3, "Holdout RMSE", f"{ch['rmse']:.2f} wks", f"MAE {ch['mae']:.2f} wks")
    kpi(c4, "5-fold OOF R²", f"{cv5['r2']:.3f}", f"RMSE {cv5['rmse']:.2f} wks · n={ml_info['n']:,}")

    comp = pd.DataFrame([
        {"Model": "Naive mean", "R2": nv["r2"], "RMSE (wks)": nv["rmse"], "MAE (wks)": nv["mae"]},
        {"Model": "Linear regression", "R2": ln["r2"], "RMSE (wks)": ln["rmse"], "MAE (wks)": ln["mae"]},
        {"Model": "Random forest", "R2": ml_info["random_forest"]["r2"],
         "RMSE (wks)": ml_info["random_forest"]["rmse"], "MAE (wks)": ml_info["random_forest"]["mae"]},
        {"Model": "HistGradientBoosting", "R2": ch["r2"], "RMSE (wks)": ch["rmse"], "MAE (wks)": ch["mae"]},
    ])
    left, right = st.columns(2)
    with left:
        fig_m = px.bar(comp, x="Model", y="R2", color="Model", height=360,
                       title="Held-out R² vs baselines (higher is better)",
                       color_discrete_sequence=["#9a5b00", "#5f5a50", "#1f7a4d", "#0f766e"])
        fig_m.update_layout(showlegend=False)
        st.plotly_chart(fig_m, use_container_width=True)
    with right:
        imps = ml_info.get("feature_importances", {})
        labels = ml_info.get("feature_labels", {})
        imp_df = pd.DataFrame([
            {"Feature": labels.get(k, k), "Importance": v}
            for k, v in list(imps.items())[:8]
        ]).sort_values("Importance")
        if not imp_df.empty:
            fig_i = px.bar(imp_df, x="Importance", y="Feature", orientation="h", height=360,
                           title="Top held-out permutation drivers (Δ R²)",
                           color_discrete_sequence=["#0f766e"])
            st.plotly_chart(fig_i, use_container_width=True)

    st.subheader("What-if elective-wait predictor")
    _, X_all, _ = mllayer.load_xy()
    med = X_all.median().to_dict()
    sc1, sc2, sc3 = st.columns(3)
    med["beds_per_1000"] = sc1.slider("Beds per 1,000", 0.5, 14.0, float(round(med["beds_per_1000"], 1)), 0.1)
    med["icu_occupancy_pct"] = sc1.slider("ICU occupancy (%)", 40.0, 100.0, float(round(med["icu_occupancy_pct"], 1)), 0.5)
    med["ed_4hr_pct"] = sc2.slider("ED 4-hr compliance (%)", 30.0, 98.0, float(round(med["ed_4hr_pct"], 1)), 0.5)
    med["health_spend_per_capita_usd"] = sc2.slider("Health spend ($/capita)", 100.0, 12000.0, float(round(med["health_spend_per_capita_usd"], 0)), 50.0)
    med["avg_length_of_stay_days"] = sc3.slider("Avg length of stay (days)", 2.5, 14.0, float(round(med["avg_length_of_stay_days"], 1)), 0.1)
    med["readmission_30d_pct"] = sc3.slider("30-day readmission (%)", 4.0, 25.0, float(round(med["readmission_30d_pct"], 1)), 0.2)
    pred_wait = mllayer.predict(med)
    st.metric("Predicted elective wait", f"{pred_wait:.2f} weeks",
              help="Live inference from out/ml_model.joblib (HistGradientBoostingRegressor)")
    st.caption(ml_info.get("note", ""))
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
    st.markdown("**Catch the waste before it happens — then move it to where it is needed.**")
    st.caption("MEDINE \u00b7 Predictive Healthcare Liquidity & Dispatch Network \u00b7 "
               "capacity, supplies and waste \u00b7 SDG 12 & 3 \u00b7 32 countries, 212 regions "
               "\u00b7 synthetic challenge data")

    b = load_bundle()

    with st.sidebar:
        st.markdown("### MEDINE")
        page = st.radio("Go to", [
            "Live board",
            "The evidence",
            "The plan",
            "Operations",
            "Capacity & shock",
            "Supply & procurement",
            "Waste & environment",
            "Budget simulator",
            "ML forecast",
            "Method & sources",
        ], label_visibility="collapsed", key="nav")
        st.divider()
        st.caption("Every other dashboard shows you what is already wasted. "
                   "MEDINE shows what is *about* to be wasted, and where to send it.")
        st.divider()
        st.caption(FOOTER)

    {
        "Live board": page_live,
        "The evidence": page_proof,
        "The plan": page_decision,
        "Operations": page_console,
        "Capacity & shock": page_capacity,
        "Supply & procurement": page_supply,
        "Waste & environment": page_waste,
        "Budget simulator": page_budget,
        "ML forecast": page_ml,
        "Method & sources": page_method,
    }[page](b)


main()
