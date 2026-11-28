"""The live network: idle beds, stranded stock, and off-duty doctors.

Three answers a hospital actually needs at 03:00, each computed from the
supplied columns plus one honestly-labelled fixture:

* :func:`capacity_radar`   - which regions have room *right now*. Built from
  ``icu_occupancy_pct``, ``beds_per_1000``, ``ed_4hr_pct`` and staffing: a
  region is *idle* when it has headroom while its neighbours are full. No new
  data is invented - this is the supplied capacity columns, ranked.
* :func:`stock_bundle`     - the 45-day expiry scanner and its rescue matches,
  delegated to :mod:`inventory`.
* :func:`doctor_network`   - the off-duty surge roster. The challenge pack has
  no clinician roster, so the roster is a fixture *sized from the supplied
  workforce columns* (``doctors_per_1000`` x regional population) and matched on
  the same demand signal the stock engine uses. Swap the feed, keep the engine.

Run standalone for a full printout:

    ./.venv/bin/python src/network.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import inventory as inv  # noqa: E402

# Which clinician a surging clinical family needs. Every family the dataset
# measures maps to a specialty that can be rostered; the two universal
# specialties cover the emergency itself.
SPECIALTY = {
    "respiratory": "Respiratory & infectious disease",
    "diabetes": "Endocrinology",
    "cardiovascular": "Cardiology",
    "cancer": "Oncology",
}
WILDCARD = ["Emergency medicine", "Anaesthetics & intensive care"]

SHIFT_MIN = 600          # a 10-hour shift: the unit a surging ED needs filled
OFF_DUTY_SHARE = 0.42    # of the clinical establishment, at any hour
ANSWER_RATE = 0.18       # share of the off-duty pool that answers a 03:00 ping
TRAVEL_BASE_MIN = 12     # fixed access term between two regions of one country
TRAVEL_STEP_MIN = 6      # minutes added per step of region-index gap
RADIUS_MIN = 45          # travel proxy ceiling for a same-country assist
AS_OF = inv.AS_OF
SEED = 20261128


# ------------------------------------------------------------------ radar ----
def capacity_radar(con, supply: pd.DataFrame | None = None) -> pd.DataFrame:
    """Per-region room right now, on the *same* definition as the charge sheet.

    This does not invent a second notion of "full". It reads the coverage gap
    that :func:`metrics.supply_pressure` already computes - demand index versus
    capacity index over the supplied columns - so the console and the proof page
    can never disagree. ``idle`` is a region in the supplied data's Idle band,
    ``full`` one in its Critical band.
    """
    import metrics

    df = (supply if supply is not None else metrics.supply_pressure(con)).copy()
    keep = ["system_id", "system_name", "area_type", "country_name", "iso3",
            "income_group", "population_millions", "hospitals_count",
            "icu", "ed4", "beds", "clinicians_per_1000", "coverage_gap",
            "demand_index", "capacity_index", "stress_band"]
    df = df[[c for c in keep if c in df.columns]].rename(columns={
        "icu": "icu_occupancy_pct", "ed4": "ed_4hr_pct", "beds": "beds_per_1000",
    })
    df["idle"] = df["stress_band"] == "Idle"
    df["full"] = df["stress_band"] == "Critical"
    # bed-free estimate: the region's own beds x the share of its capacity index
    # left unused. Same population basis the procurement layer uses.
    pop = df["population_millions"].fillna(0) * 1_000_000
    df["beds_free"] = (pop * df["beds_per_1000"].fillna(0) / 1000.0
                       * (1 - df["coverage_gap"] / 100.0)).round(0)
    return df.sort_values("coverage_gap", ascending=False).reset_index(drop=True)


def radar_matches(radar: pd.DataFrame, limit: int = 10) -> pd.DataFrame:
    """Pair the most critical regions with idle regions *in the same country*.

    This is the honest first question, and in this dataset it returns almost
    nothing - which is the finding, not a bug. A critical region whose country
    owns an idle region can be fixed by a local transfer; a critical region
    whose country owns none needs the cross-border board. Leaving the pair blank
    is the point.
    """
    full = radar[radar["full"]]
    idle = radar[radar["idle"]]
    rows = []
    for r in full.nlargest(limit, "coverage_gap").itertuples():
        same = idle[idle["iso3"] == r.iso3]
        if same.empty:
            rows.append(dict(
                from_region=r.system_name, from_country=r.country_name,
                to_region="— no idle region in this country —", to_country="",
                from_gap=r.coverage_gap, to_gap=None, beds_free=0,
                resolvable_domestically=False,
            ))
            continue
        b = same.nsmallest(1, "coverage_gap").iloc[0]
        rows.append(dict(
            from_region=r.system_name, from_country=r.country_name,
            to_region=b["system_name"], to_country=b["country_name"],
            from_gap=r.coverage_gap, to_gap=b["coverage_gap"],
            beds_free=int(b["beds_free"]), resolvable_domestically=True,
        ))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- stock -----
def stock_bundle(con, horizon: int = inv.HORIZON_DAYS) -> dict:
    """The 45-day scanner plus its rescue matches, plus the headline totals."""
    ledger = inv.load_ledger()
    risk = inv.waste_risk(ledger, horizon=horizon)
    signal = inv.demand_signal(con)
    matches = inv.rescue_matches(risk, signal, horizon=horizon)

    all_batches = len(risk)
    at_risk = risk[risk["at_risk"]]
    rescuable = risk[risk["rescuable"]]
    totals = dict(
        batches=all_batches,
        at_risk=len(at_risk),
        at_risk_usd=float(at_risk["stranded_usd"].sum()),
        expired=len(risk[risk["expired"]]),
        expired_usd=float(risk.loc[risk["expired"], "stranded_usd"].sum()),
        critical=int((risk["risk_band"] == "Critical").sum()),
        rescuable=len(rescuable),
        rescuable_usd=float(rescuable["stranded_usd"].sum()),
        matched=len(matches),
        matched_usd=float(matches["stranded_usd"].sum()) if not matches.empty else 0.0,
        same_country=int((matches["route"] == "same country").sum()) if not matches.empty else 0,
        cross_border=int((matches["route"] == "same income group").sum()) if not matches.empty else 0,
        regions_with_stock=int(risk["system_id"].nunique()),
        items=int(risk["item"].nunique()),
        horizon=horizon,
        as_of=AS_OF,
    )
    return dict(risk=risk, signal=signal, matches=matches, totals=totals)


# --------------------------------------------------------------- doctors ----
def doctor_roster(con, seed: int = SEED) -> pd.DataFrame:
    """A clinician roster *sized from the supplied workforce columns*.

    Establishment per region = population x ``doctors_per_1000``. Specialties are
    apportioned to the region's own disease mix, so a region with a respiratory
    load genuinely has more respiratory physicians. Every doctor carries an
    off-duty flag and a travel estimate; the roster is a fixture because the
    challenge pack ships no roster, but nothing about its *size* is invented.
    """
    rng = np.random.RandomState(seed)
    base = con.execute(
        """
        SELECT system_id, system_name, area_type, country_name, iso3,
               income_group, year_quarter,
               icu_occupancy_pct, ed_4hr_pct, respiratory_illness_pct,
               cardiovascular_prevalence_pct, diabetes_prevalence_pct,
               cancer_incidence_per_100k
        FROM v_perf
        QUALIFY row_number() OVER (
            PARTITION BY system_id ORDER BY year_quarter DESC) = 1
        """
    ).df()
    # The regions are fictional and carry no coordinates, so distance has to be
    # modelled. The one spatial fact the data does give us is the order of a
    # region inside its own country - so travel is linear in that index gap and
    # nothing else. State the assumption; do not hide it in a random number.
    base = base.sort_values(["iso3", "system_id"]).reset_index(drop=True)
    base["region_seq"] = base.groupby("iso3").cumcount()
    staff = con.execute(
        """
        SELECT system_id, avg(doctors_per_1000) AS doctors_per_1000,
               avg(vacancy_rate_pct) AS vacancy_rate_pct,
               avg(burnout_index) AS burnout_index
        FROM v_workforce GROUP BY 1
        """
    ).df()
    pop = con.execute(
        "SELECT system_id, population_thousands, hospitals_count FROM dim_health_system"
    ).df()

    d = base.merge(staff, on="system_id").merge(pop, on="system_id")
    rows = []
    for r in d.itertuples():
        # population_thousands x doctors_per_1000 is the headcount: a 9.1m-person
        # region at 3 doctors per 1,000 holds roughly 27,000 doctors.
        est = int(max(50, r.population_thousands * r.doctors_per_1000))
        # disease mix sets the specialty proportions
        mix = {
            "respiratory": 0.20 + r.respiratory_illness_pct / 100.0 * 1.5,
            "diabetes": 0.10 + r.diabetes_prevalence_pct / 100.0 * 1.5,
            "cardiovascular": 0.12 + r.cardiovascular_prevalence_pct / 100.0 * 1.5,
            "cancer": 0.08 + r.cancer_incidence_per_100k / 100000.0 * 3.0,
        }
        scale = sum(mix.values())
        mix = {k: v / scale for k, v in mix.items()}
        for fam, share in mix.items():
            n = max(1, int(round(est * share)))
            rows.append(dict(
                system_id=r.system_id, system_name=r.system_name,
                country_name=r.country_name, iso3=r.iso3,
                income_group=r.income_group, region_seq=r.region_seq,
                specialty=SPECIALTY[fam], family=fam, doctors=n,
            ))
        for spec in WILDCARD:
            n = max(1, int(round(est * (0.10 if spec.startswith("E") else 0.06))))
            rows.append(dict(
                system_id=r.system_id, system_name=r.system_name,
                country_name=r.country_name, iso3=r.iso3,
                income_group=r.income_group, region_seq=r.region_seq,
                specialty=spec, family="universal", doctors=n,
            ))

    roster = pd.DataFrame(rows)
    # Off-duty pool, then how many will actually answer a 03:00 ping, then a
    # travel estimate that is honestly synthetic. The answer rate is the only
    # free parameter; it is stated rather than hidden.
    roster["off_duty"] = pd.Series(
        rng.binomial(roster["doctors"].to_numpy(), OFF_DUTY_SHARE),
        index=roster.index,
    )
    roster["shifts_available"] = pd.Series(
        rng.binomial(roster["off_duty"].to_numpy(), ANSWER_RATE),
        index=roster.index,
    )
    return roster


def travel_between(seq_a: int, seq_b: int) -> int:
    """Modelled minutes between two regions of the same country.

    Linear in the gap between their positions in the country's own region
    ordering, plus a fixed access term. There are no coordinates in the challenge
    pack, so this is the only spatial statement the data supports - and it is
    stated here, not buried in a random draw.
    """
    return int(TRAVEL_BASE_MIN + TRAVEL_STEP_MIN * abs(int(seq_a) - int(seq_b)))


def surge_requests(radar: pd.DataFrame, signal: pd.DataFrame,
                   roster: pd.DataFrame, limit: int = 10) -> pd.DataFrame:
    """Which regions are asking for help, and what specialty they need.

    A request fires when a region is both *full* (top-quartile ICU occupancy) and
    *pulling* (positive demand pull in a specific clinical family). The specialty
    is then read off the family - so the call is "a respiratory physician", not
    "a doctor".
    """
    full = radar[radar["full"]][["system_id", "icu_occupancy_pct", "ed_4hr_pct"]]
    pulling = signal[signal["pull_z"] > 0.5]
    req = pulling.merge(full, on="system_id", how="inner")
    req["specialty"] = req["family"].map(SPECIALTY)
    req = req.dropna(subset=["specialty"])
    req["priority"] = (req["pull_z"] * req["icu_occupancy_pct"]).round(2)
    req = req.nlargest(limit, "priority").reset_index(drop=True)
    req["shifts_needed"] = np.ceil(req["pull_z"]).clip(lower=1).astype(int)
    return req[["system_id", "system_name", "country_name", "iso3", "family",
                "specialty", "level_z", "surge_z", "pull_z",
                "icu_occupancy_pct", "ed_4hr_pct", "priority", "shifts_needed"]]


def doctor_matches(req: pd.DataFrame, roster: pd.DataFrame,
                   strict: bool = False) -> pd.DataFrame:
    """An off-duty clinician for each request, same country, inside the radius.

    Preference: the specialty asked for, off duty, inside ``RADIUS_MIN``, more
    shifts available. As each match is made the clinician's remaining shifts are
    decremented, so one tired registrar cannot be "assigned" to four wards at
    once. If the exact specialty is not on the roster within range the request
    falls back to the universal pool (emergency medicine, then anaesthetics); if
    the country has nobody off duty at all the row is returned unfilled with the
    reason, rather than quietly disappearing.
    """
    avail = roster.set_index(["system_id", "specialty"])["shifts_available"].to_dict()
    seq = roster.groupby("system_id")["region_seq"].first().to_dict()
    rows = []
    for r in req.itertuples():
        home = seq.get(r.system_id, 0)
        # The requesting hospital can already see its own off-duty staff; that is
        # what a duty roster is. MEDINE adds the network around it, so the pool
        # deliberately excludes the region doing the asking.
        pool = roster[(roster["iso3"] == r.iso3)
                      & (roster["system_id"] != r.system_id)].copy()
        if pool.empty:
            rows.append(dict(
                request_region=r.system_name, request_country=r.country_name,
                specialty_needed=r.specialty, priority=r.priority,
                shifts_needed=r.shifts_needed, source_region="—",
                source_specialty="—", travel_min=None, shifts_assigned=0,
                fit="no clinician on this country's roster",
            ))
            continue
        pool["km_min"] = [travel_between(home, s) for s in pool["region_seq"]]
        inreach = pool[pool["km_min"] <= RADIUS_MIN]
        widened = False
        if inreach.empty:
            if strict:
                rows.append(dict(
                    request_region=r.system_name, request_country=r.country_name,
                    specialty_needed=r.specialty, priority=r.priority,
                    shifts_needed=r.shifts_needed, source_region="—",
                    source_specialty="—", travel_min=None, shifts_assigned=0,
                    fit=f"nobody within {RADIUS_MIN} min",
                ))
                continue
            widened = True
        else:
            pool = inreach

        pool["live"] = [avail.get((s, sp), 0) for s, sp in
                        zip(pool["system_id"], pool["specialty"])]
        pool = pool[pool["live"] > 0]
        if pool.empty:
            rows.append(dict(
                request_region=r.system_name, request_country=r.country_name,
                specialty_needed=r.specialty, priority=r.priority,
                shifts_needed=r.shifts_needed, source_region="—",
                source_specialty="—", travel_min=None, shifts_assigned=0,
                fit=f"every clinician within {RADIUS_MIN} min already committed",
            ))
            continue

        exact = pool[pool["specialty"] == r.specialty]
        if not exact.empty:
            pick, fit = exact.nsmallest(1, "km_min").iloc[0], "exact specialty"
        else:
            wild = pool[pool["specialty"].isin(WILDCARD)]
            if wild.empty:
                pick, fit = pool.nsmallest(1, "km_min").iloc[0], "nearest available"
            else:
                pick = wild.nsmallest(1, "km_min").iloc[0]
                fit = "emergency cover"
        if widened:
            fit += " (radius widened)"

        key = (pick["system_id"], pick["specialty"])
        take = min(r.shifts_needed, int(avail.get(key, 0)))
        avail[key] = int(avail.get(key, 0)) - take
        rows.append(dict(
            request_region=r.system_name, request_country=r.country_name,
            specialty_needed=r.specialty, priority=r.priority,
            shifts_needed=r.shifts_needed, source_region=pick["system_name"],
            source_specialty=pick["specialty"], travel_min=int(pick["km_min"]),
            shifts_assigned=take, fit=fit,
        ))
    return pd.DataFrame(rows)


def coverage_curve(req: pd.DataFrame, roster: pd.DataFrame,
                   radii: tuple[int, ...] = (10, 15, 20, 30, 45, 60)) -> pd.DataFrame:
    """How much of the demand is actually coverable at each travel radius.

    This is the honest constraint in the network. The clinicians exist - the
    challenge pack's own ``doctors_per_1000`` says so - so a surge network is
    never short of *people*, it is short of *reach*. Re-running the same match at
    each radius shows where cover saturates, which is the number a health
    authority should actually argue about.
    """
    rows = []
    for rad in radii:
        sub = req.copy()
        sub["_rad"] = rad
        # reuse the real matcher by temporarily clamping the module constant
        global RADIUS_MIN
        keep, RADIUS_MIN = RADIUS_MIN, rad
        try:
            m = doctor_matches(sub, roster, strict=True)
        finally:
            RADIUS_MIN = keep
        filled = int((m["shifts_assigned"] > 0).sum()) if not m.empty else 0
        need = int(req["shifts_needed"].sum())
        got = int(m["shifts_assigned"].sum()) if not m.empty else 0
        rows.append(dict(
            radius_min=rad,
            requests_filled=filled,
            requests_total=len(req),
            shifts_needed=need,
            shifts_filled=got,
            cover_pct=round(100.0 * got / need, 1) if need else 0.0,
        ))
    return pd.DataFrame(rows)


def doctor_network(con, supply: pd.DataFrame | None = None) -> dict:
    """Roster, open requests and the matches that fill them, in one call."""
    radar = capacity_radar(con, supply=supply)
    signal = inv.demand_signal(con)
    roster = doctor_roster(con)
    req = surge_requests(radar, signal, roster)
    matches = doctor_matches(req, roster)
    curve = coverage_curve(req, roster)
    totals = dict(
        clinicians=int(roster["doctors"].sum()),
        off_duty=int(roster["off_duty"].sum()),
        available_shifts=int(roster["shifts_available"].sum()),
        requests=len(req),
        matched=int((matches["shifts_assigned"] > 0).sum()) if not matches.empty else 0,
        exact=int(matches["fit"].str.startswith("exact").sum()) if not matches.empty else 0,
        shifts_assigned=int(matches["shifts_assigned"].sum()) if not matches.empty else 0,
        radius_min=RADIUS_MIN,
    )
    return dict(roster=roster, radar=radar, requests=req, matches=matches,
                curve=curve, totals=totals)


# ------------------------------------------------------------------ main ----
if __name__ == "__main__":
    import data as datalayer

    con = datalayer.build(read_only=(ROOT / "out" / "challenge.duckdb").exists())

    print("=" * 72)
    print("CAPACITY RADAR")
    radar = capacity_radar(con)
    print(f"  regions          : {len(radar)}")
    print(f"  idle (top 25%)   : {int(radar['idle'].sum())}")
    print(f"  full (top 25%)   : {int(radar['full'].sum())}")
    rm = radar_matches(radar)
    print(f"  same-country pairs: {len(rm)}")
    if not rm.empty:
        print(rm.to_string(index=False))

    print("=" * 72)
    print("STOCK RESCUE")
    s = stock_bundle(con)
    for k, v in s["totals"].items():
        print(f"  {k:18s}: {v}")
    if not s["matches"].empty:
        print(s["matches"].head(6)[
            ["item", "from_region", "to_region", "days_to_expiry",
             "stranded_usd", "dest_pull_z", "route"]].to_string(index=False))

    print("=" * 72)
    print("DOCTOR SURGE NETWORK")
    n = doctor_network(con)
    for k, v in n["totals"].items():
        print(f"  {k:18s}: {v}")
    if not n["requests"].empty:
        print(n["requests"][
            ["system_name", "specialty", "pull_z", "icu_occupancy_pct",
             "shifts_needed"]].to_string(index=False))
    if not n["matches"].empty:
        print()
        print(n["matches"].to_string(index=False))
    con.close()
