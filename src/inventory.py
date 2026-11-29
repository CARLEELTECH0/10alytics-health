"""Stock rescue: expire-by-usage, not by calendar.

The challenge dataset has no inventory, batch or expiry columns - so the *engine*
here is real code and the *ledger* it runs on is a checked-in fixture with the
same schema a hospital stock system exports. Swap the feed, keep the engine.

Three steps, in the order the product uses them:

1. ``waste_risk``    - a batch is stranded when its own facility cannot consume
   it before expiry: ``stranded = qty - daily_use x days_to_expiry``. Calendar
   expiry is irrelevant if the ward uses it fast enough; a 200-day batch in a
   clinic that moves two a week is the real emergency.
2. ``demand_signal`` - per region and clinical family, how much it needs
   (``level_z``) and how fast that need is rising (``surge_z``), each z-scored
   inside its own family so a cancer rate and a respiratory rate are comparable
   as rankings. ``pull_z`` is the sum, and it is computed from supplied columns.
3. ``rescue_matches`` - route stranded stock to the region with the highest pull
   in its own clinical family, same country first, then same income group (the
   nearest honest proxy for proximity: the regions are fictional and carry no
   coordinates).

A note on honesty: the challenge pack ships *no* inventory, batch or expiry
columns. The engine here is real code; the ledger it runs on is a checked-in
fixture generated from the real 212 regions and their real clinical profiles.
Swap the feed, keep the engine.

    ./.venv/bin/python src/inventory.py            # regenerate the fixture
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "data" / "inventory_ledger.csv"

HORIZON_DAYS = 45          # the scanner window the product advertises
AS_OF = "2026-11-28"       # fixture clock; every expiry below is absolute

# Every item is mapped to one of the four clinical families the dataset
# actually measures, so a match is computed from a supplied column and never
# hand-waved. Unit costs are public list-price approximations, stated as
# defaults - not invoices.
ITEMS = [
    # item, family, unit, unit_usd
    ("Amoxicillin 500mg", "respiratory", "capsule", 0.11),
    ("Salbutamol inhaler 100mcg", "respiratory", "inhaler", 2.40),
    ("Ceftriaxone 1g vial", "respiratory", "vial", 0.85),
    ("Oxygen mask, adult", "respiratory", "mask", 1.10),
    ("Metformin 500mg", "diabetes", "tablet", 0.03),
    ("Insulin glargine 100IU", "diabetes", "pen", 11.50),
    ("Gliclazide 80mg", "diabetes", "tablet", 0.04),
    ("Atorvastatin 20mg", "cardiovascular", "tablet", 0.05),
    ("Amlodipine 5mg", "cardiovascular", "tablet", 0.03),
    ("Bisoprolol 5mg", "cardiovascular", "tablet", 0.04),
    ("Ondansetron 4mg", "cancer", "tablet", 0.19),
    ("Filgrastim 300mcg", "cancer", "vial", 32.00),
    ("Morphine 10mg/ml", "cancer", "ampoule", 1.80),
    ("Paracetamol 500mg", "universal", "tablet", 0.01),
    ("Oral rehydration salts", "universal", "sachet", 0.07),
    ("Oxytocin 10IU", "universal", "ampoule", 0.32),
]
FAMILY_COL = {
    "respiratory": "respiratory_illness_pct",
    "diabetes": "diabetes_prevalence_pct",
    "cardiovascular": "cardiovascular_prevalence_pct",
    "cancer": "cancer_incidence_per_100k",
}

# Item name -> (family, unit, unit cost). A real stock export carries an item
# name and nothing else clinically useful, so this is the lookup that lets the
# engine route a live feed without the feed being rewritten first.
CATALOGUE = {name.strip().lower(): (family, unit, unit_usd)
             for name, family, unit, unit_usd in ITEMS}


def catalogue_lookup(name: str):
    """Best catalogue match for an item name, or ``None`` if it is unknown."""
    key = str(name).strip().lower()
    if key in CATALOGUE:
        return CATALOGUE[key]
    hits = [(k, v) for k, v in CATALOGUE.items() if k in key or key in k]
    return max(hits, key=lambda kv: len(kv[0]))[1] if hits else None


def enrich_ledger(ledger: pd.DataFrame) -> pd.DataFrame:
    """Fill clinical family, unit and unit cost from the item catalogue.

    A hospital stores system knows the item name; it should not have to know our
    clinical taxonomy or our list prices. Without these three columns the matcher
    cannot route a batch (no family means no demand to compare against) and every
    order carries a value of zero - so they are looked up here rather than
    defaulted. Unknown items stay ``universal`` with a zero cost, which shows up
    in the output instead of being silently invented.
    """
    d = ledger.copy()
    looked = d["item"].map(catalogue_lookup)
    for col, pos, default in (("family", 0, "universal"),
                              ("unit", 1, "unit"),
                              ("unit_usd", 2, 0.0)):
        if col not in d.columns:
            d[col] = [v[pos] if v else default for v in looked]
            continue
        if col == "family":
            blank = d[col].isna() | d[col].eq("universal") | d[col].eq("")
        elif col == "unit":
            blank = d[col].isna() | d[col].eq("unit") | d[col].eq("")
        else:
            blank = d[col].isna() | d[col].eq(0)
        if blank.any():
            d.loc[blank, col] = [v[pos] if v else default
                                 for v in looked[blank]]
    return d


# ---------------------------------------------------------------- fixture ----
def build_fixture(con, path: Path = LEDGER, seed: int = 20261128) -> pd.DataFrame:
    """Generate a reproducible stock ledger over the real 212 regions.

    Quantity scales with the region's population and with how common that
    clinical family is there, so a diabetic region genuinely holds more insulin.
    Cover is drawn per batch, which is what creates stranded stock: two
    facilities with identical quantity can have wildly different expiry risk.
    """
    rng = np.random.RandomState(seed)
    regions = con.execute(
        """
        SELECT system_id, system_name, country_name, iso3, income_group,
               avg(respiratory_illness_pct)       AS respiratory,
               avg(cardiovascular_prevalence_pct) AS cardiovascular,
               avg(diabetes_prevalence_pct)       AS diabetes,
               avg(cancer_incidence_per_100k)     AS cancer
        FROM v_perf GROUP BY 1,2,3,4,5
        """
    ).df()

    rows = []
    as_of = pd.Timestamp(AS_OF)
    for r in regions.itertuples():
        n_items = rng.randint(3, 7)
        picks = rng.choice(len(ITEMS), size=n_items, replace=False)
        for k in picks:
            item, family, unit, unit_usd = ITEMS[k]
            # family frequency in this region drives how much of the item it holds
            if family == "universal":
                freq = 0.5
            else:
                col = FAMILY_COL[family]
                freq = float(getattr(r, family if family != "cardiovascular" else "cardiovascular")) / 100.0
                freq = min(max(freq, 0.01), 1.0)
            qty = int(max(20, rng.lognormal(mean=6.0, sigma=0.7) * (1 + 4 * freq)))
            cover = float(rng.uniform(15, 240))          # days of stock on hand
            daily = max(qty / cover, 0.2)
            days = int(rng.randint(-12, 210))            # negative already expired
            rows.append(dict(
                batch_id=f"B{r.system_id:03d}-{item[:3].upper()}-{k:02d}",
                item=item, family=family, unit=unit, unit_usd=unit_usd,
                system_id=r.system_id, system_name=r.system_name,
                country_name=r.country_name,
                iso3=r.iso3, income_group=r.income_group,
                qty=qty, daily_use=round(daily, 2),
                expiry_date=(as_of + pd.Timedelta(days=days)).date().isoformat(),
            ))
    df = pd.DataFrame(rows)
    df.to_csv(path, index=False)
    return df


def load_ledger(path: Path = LEDGER) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"{path} missing - run `python src/inventory.py`")
    df = pd.read_csv(path, parse_dates=["expiry_date"])
    df["days_to_expiry"] = (df["expiry_date"] - pd.Timestamp(AS_OF)).dt.days
    df = enrich_ledger(df)
    df["value_usd"] = df["qty"] * df["unit_usd"]
    return df


# ------------------------------------------------------------- the engine ----
def waste_risk(ledger: pd.DataFrame, horizon: int = HORIZON_DAYS) -> pd.DataFrame:
    """Stranded stock: quantity this facility cannot consume before expiry.

    ``cover_days`` is how long the batch lasts at the facility's own burn rate.
    ``stranded_qty`` is what is left on the shelf the day it expires. Already
    expired batches are flagged separately rather than quietly netted out.
    """
    d = ledger.copy()
    d["cover_days"] = d["qty"] / d["daily_use"].clip(lower=0.01)
    usable = d["daily_use"] * d["days_to_expiry"].clip(lower=0)
    d["stranded_qty"] = (d["qty"] - usable).clip(lower=0).round(0)
    d["stranded_usd"] = d["stranded_qty"] * d["unit_usd"]
    d["expired"] = d["days_to_expiry"] <= 0
    d["at_risk"] = (~d["expired"]) & (d["days_to_expiry"] <= horizon) & (d["stranded_qty"] > 0)
    d["risk_band"] = np.select(
        [d["expired"], d["at_risk"] & (d["days_to_expiry"] <= 14), d["at_risk"]],
        ["Expired", "Critical", "At risk"], default="Healthy",
    )
    # rescuable = still has shelf life left to travel and be used elsewhere
    d["rescuable"] = d["at_risk"] & (d["days_to_expiry"] >= 7)
    return d.sort_values("stranded_usd", ascending=False).reset_index(drop=True)


def demand_signal(con) -> pd.DataFrame:
    """Per region and clinical family: how much it needs, and how fast that is rising.

    Two numbers, both computed from the supplied columns and both z-scored
    **within their own family** so that a cancer incidence of 700 per 100k and a
    respiratory rate of 9 percent are comparable as *rankings*, not as raw
    units.

    * ``level_z`` - the region's latest four quarters against every other
      region in the same family. This is what makes a chronic-disease destination
      sensible: an insulin batch belongs where diabetes is common, and calling
      a flat prevalence curve a "surge" would be noise dressed as signal.
    * ``surge_z`` - the last four quarters against the four before them, again
      z-scored within the family. This is the outbreak detector, and it only
      has teeth for the acute family where the supplied data actually moves.

    ``pull_z = level_z + surge_z`` is the destination score: need, plus change
    in need. A region qualifies as a destination only if ``pull_z > 0``.
    """
    q = con.execute(
        f"""
        SELECT system_id, system_name, country_name, iso3, income_group,
               year_quarter, {', '.join(FAMILY_COL.values())}
        FROM v_perf ORDER BY system_id, year_quarter
        """
    ).df()

    parts = []
    for col, family in ((v, k) for k, v in FAMILY_COL.items()):
        g = q.groupby("system_id")[col]
        recent = g.apply(lambda s: s.tail(4).mean())
        base = g.apply(lambda s: s.iloc[-8:-4].mean() if len(s) >= 8 else s.mean())
        part = pd.DataFrame({
            "system_id": recent.index,
            "family": family,
            "level": recent.values,
            "change_pct": ((recent - base) / base.replace(0, np.nan) * 100).values,
        })
        def z(s):
            sd = s.std(ddof=0)
            return (s - s.mean()) / sd if sd and not np.isnan(sd) else s * 0.0
        part["level_z"] = z(part["level"]).round(3)
        part["surge_z"] = z(part["change_pct"].fillna(0.0)).round(3)
        part["pull_z"] = (part["level_z"] + part["surge_z"]).round(3)
        parts.append(part)

    sig = pd.concat(parts, ignore_index=True)
    meta = q.groupby("system_id")[
        ["system_name", "country_name", "iso3", "income_group"]].first().reset_index()
    return sig.merge(meta, on="system_id", how="left")


def rescue_matches(risk: pd.DataFrame, sig: pd.DataFrame,
                   horizon: int = HORIZON_DAYS) -> pd.DataFrame:
    """Route each rescuable batch to the region that needs it most, right now.

    Destination preference, in order: same country (logistics already exist),
    then same income group (comparable procurement and cold chain). Within that
    set the destination is the region with the highest ``pull_z`` in the batch's
    own clinical family - so an amoxicillin batch follows respiratory need and
    an insulin pen follows diabetes need, rather than a generic "busy hospital"
    score. Nothing is dispatched: each row is a recommendation with the reason
    attached.
    """
    src = risk[risk["rescuable"]].copy()
    cols = ["batch_id", "item", "from_region", "to_region", "stranded_qty",
            "days_to_expiry", "stranded_usd", "dest_level_z", "dest_surge_z",
            "dest_pull_z", "route"]
    if src.empty or sig.empty:
        return pd.DataFrame(columns=cols)

    s = sig.rename(columns={
        "system_id": "dest_id", "system_name": "dest_region",
        "country_name": "dest_country", "iso3": "dest_iso3",
        "income_group": "dest_income",
    })

    rows = []
    for b in src.itertuples():
        # A universal item - paracetamol, oral rehydration salts, oxytocin - is
        # used by every ward, so it is not tied to one clinical family. Routing
        # it by the family of its own region would strand it; instead it goes to
        # whichever region has the strongest pull anywhere.
        if b.family == "universal":
            cand = s[s["pull_z"] > 0].copy()
        else:
            cand = s[(s["family"] == b.family) & (s["pull_z"] > 0)].copy()
        cand = cand[cand["dest_id"] != b.system_id]
        if cand.empty:
            continue
        same_country = cand[cand["dest_iso3"] == b.iso3]
        if not same_country.empty:
            pool, route = same_country, "same country"
        else:
            pool = cand[cand["dest_income"] == b.income_group]
            route = "same income group"
            if pool.empty:
                continue
        best = pool.nlargest(1, "pull_z").iloc[0]
        rows.append(dict(
            batch_id=b.batch_id, item=b.item,
            from_region=b.system_name, to_region=best["dest_region"],
            stranded_qty=int(b.stranded_qty),
            days_to_expiry=int(b.days_to_expiry),
            stranded_usd=round(b.stranded_usd, 2),
            dest_level_z=float(best["level_z"]),
            dest_surge_z=float(best["surge_z"]),
            dest_pull_z=float(best["pull_z"]),
            route=route,
        ))
    out = pd.DataFrame(rows)
    if out.empty:
        return pd.DataFrame(columns=cols)
    out["rescued_usd"] = out["stranded_usd"]
    out["urgency"] = out["stranded_usd"] / out["days_to_expiry"].clip(lower=1)
    return out.sort_values(["urgency", "dest_pull_z"],
                           ascending=False).reset_index(drop=True)


def search_stock(ledger: pd.DataFrame, query: str, limit: int = 12,
                 include_expired: bool = False) -> pd.DataFrame:
    """'Google search for drugs': availability, soonest expiry that can still be saved.

    Ranking by expiry ascending is the product's whole point - the stock you
    rescue first is the stock that dies first. Batches already past expiry are
    held back by default: they cannot be rescued, only disposed of, so leading a
    rescue list with them would be honest and useless. Flip ``include_expired``
    for the disposal view.
    """
    d = ledger.copy()
    if query.strip():
        d = d[d["item"].str.contains(query.strip(), case=False, na=False)]
    d = d[d["qty"] > 0]
    if not include_expired:
        d = d[d["days_to_expiry"] >= 1]
    return (d.sort_values(["days_to_expiry", "qty"], ascending=[True, False])
            .head(limit)
            .reset_index(drop=True))


# ------------------------------------------------------------------- main ----
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import data as datalayer

    con = datalayer.build(read_only=(ROOT / "out" / "challenge.duckdb").exists())
    fx = build_fixture(con)
    print(f"wrote {LEDGER}  ({len(fx)} batches, {fx['item'].nunique()} items, "
          f"{fx['system_id'].nunique()} regions)")

    led = load_ledger()
    risk = waste_risk(led)
    print(risk["risk_band"].value_counts().to_string())
    print(f"\nstranded value, all batches : ${risk['stranded_usd'].sum():,.0f}")
    print(f"stranded value, next 45 days: ${risk.loc[risk['at_risk'], 'stranded_usd'].sum():,.0f}")
    print(f"rescuable now               : ${risk.loc[risk['rescuable'], 'stranded_usd'].sum():,.0f}")

    surge = demand_signal(con)
    m = rescue_matches(risk, surge)
    print(f"\nrescue matches: {len(m)}")
    if not m.empty:
        print(m.head(8)[["item", "from_region", "to_region", "stranded_qty",
                         "days_to_expiry", "dest_pull_z", "route"]].to_string(index=False))
        print(f"\nvalue rescued now: ${m['stranded_usd'].sum():,.0f}")
        print("routes:", m["route"].value_counts().to_dict())
        print("\nstrongest demand pulls:")
        print(surge.nlargest(6, "pull_z")[
            ["system_name", "family", "level_z", "surge_z", "pull_z"]].to_string(index=False))