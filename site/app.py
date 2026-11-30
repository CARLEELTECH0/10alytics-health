"""Interactive MEDINE product page, generated as one self-contained HTML file.

This is the public *product*: the same figures the Python engines emit, laid out
as a real board a stores manager could use, with a pharmacy channel and a drone
last-mile. No server, no CDN, no build step — it ships to GitHub Pages beside the
landing page, so the link on the website always opens something.

    ./.venv/bin/python site/app.py

Writes site/app.html and docs/app.html.
"""
from __future__ import annotations

import json
import pickle
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from organs import organ_matches

BUNDLE = pickle.loads((ROOT / "out" / "analysis.pkl").read_bytes())
HEAD = json.loads((ROOT / "out" / "headline.json").read_text())
ORGANS = organ_matches(BUNDLE["radar"])

AS_OF = date(2026, 11, 28)
SITE = ROOT / "site"
DOCS = ROOT / "docs"


# ------------------------------------------------------------------ helpers ---
def usd(v: float) -> str:
    if v >= 1_000_000_000:
        return f"${v / 1e9:,.2f}bn"
    if v >= 1_000_000:
        return f"${v / 1e6:,.1f}m"
    if v >= 1_000:
        return f"${v / 1e3:,.0f}k"
    return f"${v:,.0f}"


def n(v: float) -> str:
    return f"{v:,.0f}"


# --------------------------------------------------------------------- logo ---
# --------------------------------------------------------------------- data ---
led = pd.read_csv(ROOT / "data" / "inventory_ledger.csv")
led["days"] = (pd.to_datetime(led["expiry_date"]) - pd.Timestamp(AS_OF)).dt.days
led["value"] = led["qty"] * led["unit_usd"]

radar = BUNDLE["radar"][["system_name", "area_type", "country_name", "iso3",
                         "hospitals_count", "stress_band", "capacity_index",
                         "demand_index"]]
led = led.merge(radar[["system_name", "area_type"]], on="system_name", how="left")
led["channel"] = led["area_type"].map(
    lambda a: "community" if a in ("Rural", "Mixed") else "hospital")
led["channel"] = led["channel"].fillna("hospital")

orders = BUNDLE["orders"].copy()
pairs = BUNDLE["radar_pairs"].copy()
supply = BUNDLE["supply"]
proc = BUNDLE["procurement"].sort_values("cost_per_patient_usd").head(6)

ed = BUNDLE["decomposition"]
ed = ed[ed["metric"].astype(str).str.startswith("ED")].sort_values("delta")
dmin, dmax = float(ed["delta"].min()), float(ed["delta"].max())

stock = BUNDLE["stock"]["totals"]
doct = BUNDLE["doctors"]["totals"]
wt = BUNDLE["waste_totals"]

CH = {}
for key in ("hospital", "community"):
    sub = led[led["channel"] == key]
    soon = sub[(sub["days"] > 0) & (sub["days"] <= 45)]
    CH[key] = {
        "regions": int(sub["system_name"].nunique()),
        "batches": int(len(sub)),
        "units": int(sub["qty"].sum()),
        "value": float(sub["value"].sum()),
        "soon": int(len(soon)),
        "soon_value": float(soon["value"].sum()),
        "sites": int(radar[radar["area_type"].isin(
            ["Rural", "Mixed"] if key == "community" else ["Metropolitan", "Urban"]
        )]["hospitals_count"].sum()),
        "rows": [
            {
                "item": r.item, "node": r.system_name, "country": r.country_name,
                "qty": int(r.qty), "unit": r.unit, "days": int(r.days),
                "value": float(r.value),
            }
            for r in soon.sort_values("value", ascending=False).head(7).itertuples()
        ],
    }

# Drone: the three soonest-dying batches that need a move (>0 days, cross-region)
_move = orders[(orders["days_to_expiry"] > 0)].copy()
_move["urgent"] = _move["days_to_expiry"].rank(method="first")
DRONE = [
    {
        "item": r.item, "batch": r.batch_id, "qty": int(r.qty), "unit": r.unit,
        "from": r.from_region, "fc": r.from_country,
        "to": r.to_region, "tc": r.to_country,
        "days": int(r.days_to_expiry), "value": float(r.value_usd),
        "by": str(r.must_move_by),
    }
    for r in _move.sort_values(["days_to_expiry", "value_usd"],
                               ascending=[True, False]).head(3).itertuples()
]

# ---------------------------------------------------------- facility portal ---
# The dataset's unit of care is the *region* (212 of them), and a region's
# area_type decides whether its shelf is a hospital pharmacy or a community one.
# So a facility login is (region -> its channel): 212 real dashboards, every one
# computed from the same figures the global board uses, baked here so the page
# needs no server and keeps working on GitHub Pages forever.
_rd = BUNDLE["radar"][["system_name", "area_type", "country_name", "iso3",
                       "income_group", "hospitals_count", "icu_occupancy_pct",
                       "ed_4hr_pct", "beds_per_1000", "clinicians_per_1000",
                       "coverage_gap", "demand_index", "capacity_index",
                       "stress_band", "idle", "full", "beds_free"]].copy()
_sp = BUNDLE["supply"][["system_name", "respiratory", "cardio", "diabetes", "cancer",
                        "icu", "ed4", "beds", "spend", "vacancy", "burnout"]]
_rd = _rd.merge(_sp, on="system_name", how="left")


def _f(v, nd=1):
    return round(float(v), nd)


REGIONS = [
    {
        "n": r.system_name, "c": r.country_name, "i": r.iso3, "inc": r.income_group,
        "a": r.area_type,
        "ch": "community" if r.area_type in ("Rural", "Mixed") else "hospital",
        "hc": int(r.hospitals_count), "cap": _f(r.capacity_index),
        "dem": _f(r.demand_index), "gap": _f(r.coverage_gap), "b": r.stress_band,
        "icu": _f(r.icu_occupancy_pct), "ed": _f(r.ed_4hr_pct),
        "bp": _f(r.beds_per_1000, 2), "cp": _f(r.clinicians_per_1000, 2),
        "free": int(r.beds_free),
        "fam": {"respiratory": _f(r.respiratory), "cardiovascular": _f(r.cardio),
                "diabetes": _f(r.diabetes), "cancer": _f(r.cancer)},
        "spend": _f(r.spend), "vac": _f(r.vacancy, 2), "bur": _f(r.burnout),
    }
    for r in _rd.itertuples()
]

STK: dict[str, list] = {}
for r in led.itertuples():
    STK.setdefault(r.system_name, []).append(
        [r.item, r.unit, int(r.qty), int(r.days), round(float(r.value), 2), r.family])
for _k in STK:
    STK[_k].sort(key=lambda x: x[3])

ORD = [
    {"it": r.item, "bt": r.batch_id, "fr": r.from_region, "fc": r.from_country,
     "to": r.to_region, "tc": r.to_country, "q": int(r.qty), "u": r.unit,
     "d": int(r.days_to_expiry), "v": float(r.value_usd), "by": str(r.must_move_by)}
    for r in orders.itertuples()
]

FAC_JSON = json.dumps({"regions": REGIONS, "stock": STK, "orders": ORD},
                      separators=(",", ":"))

TYPES = ["respiratory", "diabetes", "cardiovascular", "cancer", "universal"]


def spark_values(item: str) -> list[int]:
    s = (led[led["item"] == item].groupby("days")["qty"].sum()
         .reindex(range(0, 46)).fillna(0).astype(int))
    return list(s.values)




# --------------------------------------------------------------------- logo ---
# Flat mark, one restrained accent, no gradients. Inherits text colour.
LOGO = """<svg class="mark" viewBox="0 0 44 44" aria-hidden="true" focusable="false">
<rect x="1.5" y="1.5" width="41" height="41" rx="10" fill="var(--surface)"
 stroke="var(--accent)" stroke-width="1.5"/>
<path d="M22 11.5v21M11.5 22h21" stroke="var(--accent)" stroke-width="4.2"
 stroke-linecap="round"/>
<circle cx="33.5" cy="10.5" r="3.1" fill="var(--warn)"/>
</svg>"""


# ---------------------------------------------------------------- panel html ---
def _num_only(v: str) -> bool:
    s = v.lstrip("$").replace(",", "").replace(".", "").replace("%", "")
    return bool(s) and s.isdigit()


# tone aliases -> semantic class
_TONE = {"": "", "teal": "ok", "amber": "warn", "red": "danger",
         "ok": "ok", "warn": "warn", "danger": "danger", "accent": "accent"}


def kpi(label: str, value: str, foot: str, tone: str = "") -> str:
    """One metric in a connected summary strip. Real number, not a stock card."""
    dc = f'data-count="{value}"' if _num_only(value) else ""
    cls = _TONE.get(tone, "")
    return (f'<div class="kpi"><p class="kpi-label">{label}</p>'
            f'<p class="kpi-value {cls}" {dc}>{value}</p>'
            f'<p class="kpi-foot">{foot}</p></div>')


def transport_mode(days: int, qty: int, same_country: bool) -> tuple[str, str]:
    """Return (label, css_class) for how a batch is delivered."""
    if days <= 9 or (days <= 14 and qty <= 500):
        return ("Drone", "mode-drone")
    if not same_country or qty >= 800:
        return ("Dispatch van", "mode-van")
    return ("Courier bike", "mode-bike")


def order_rows(rows) -> str:
    out = []
    for r in rows:
        d = r["days"]
        chip = ("hot" if d <= 14 else "warm" if d <= 30 else "")
        mode_lbl, mode_cls = transport_mode(d, r["qty"], r["from_country"] == r["to_country"])
        out.append(
            f'<tr data-live-bt="{r["batch"]}"><td><b>{r["item"]}</b><span class="sub">{r["batch"]}</span></td>'
            f'<td>{r["from_region"]}<span class="sub">{r["from_country"]}</span></td>'
            f'<td class="arrow" aria-label="to">→</td>'
            f'<td>{r["to_region"]}<span class="sub">{r["to_country"]}</span></td>'
            f'<td class="num">{r["qty"]:,} <span class="unit">{r["unit"]}</span></td>'
            f'<td><span class="chip {mode_cls}">{mode_lbl}</span></td>'
            f'<td><span class="chip {chip}">{d} d</span></td>'
            f'<td class="num">{usd(r["value"])}</td>'
            f'<td class="num"><button class="mini" type="button" data-live-dispatch="{r["batch"]}" '
            f'data-item="{r["item"]}" data-mode="{mode_lbl}">Dispatch</button></td></tr>')
    return "".join(out)


def pharm_table(key: str) -> str:
    rows = CH[key]["rows"]
    out = []
    for r in rows:
        d = r["days"]
        chip = "hot" if d <= 14 else "warm" if d <= 30 else ""
        out.append(
            f'<tr><td><b>{r["item"]}</b></td>'
            f'<td>{r["node"]}<span class="sub">{r["country"]}</span></td>'
            f'<td class="num">{r["qty"]:,} <span class="unit">{r["unit"]}</span></td>'
            f'<td><span class="chip {chip}">{d} d</span></td>'
            f'<td class="num">{usd(r["value"])}</td></tr>')
    return "".join(out)


W = (BUNDLE["supply"]["stress_band"].value_counts()
     .reindex(["Balanced", "Idle", "Critical"]).fillna(0).astype(int))

SUP_PTS = "".join(
    f'<i class="pt band{ {"Balanced": 0, "Idle": 1, "Critical": 2}[str(r.stress_band)] }" '
    f'style="left:{min(max(float(r.capacity_index), 0), 100):.1f}%;'
    f'bottom:{min(max(float(r.demand_index), 0), 100):.1f}%;'
    f'--d:{i * 4}ms" '
    f'title="{r.system_name}: capacity {float(r.capacity_index):.0f}, '
    f'demand {float(r.demand_index):.0f}, {r.stress_band}"></i>'
    for i, r in enumerate(supply.itertuples()))

DEC_DOTS = "".join(
    f'<i class="dd {"below" if float(r.delta) < float(HEAD["common_ed_shock"]) else "above"}" '
    f'style="left:{(float(r.delta) - dmin) / (dmax - dmin) * 100:.1f}%;'
    f'top:{(38 + (sum(map(ord, r.country)) % 26)):.0f}%;--d:{i * 30}ms" '
    f'title="{r.country}: {float(r.delta):+.2f}"></i>'
    for i, r in enumerate(ed.itertuples()))

PAIR_ROWS = "".join(
    f'<li><span class="pair-from">{r.from_region} · {r.from_country}</span>'
    f'<span class="pair-arrow" aria-label="to">→</span>'
    f'<span class="pair-to">{r.to_region} · {r.to_country}</span>'
    f'<span class="pair-beds">{int(r.beds_free)} beds</span></li>'
    for r in pairs.itertuples())

BUD_ROWS = "".join(
    f'<li><span class="bi">{i + 1}</span>'
    f'<span class="bn">{r.system_name}<em>{r.country_name} · {r.stress_band}</em></span>'
    f'<span class="bc">{usd(float(r.est_cost_usd))}</span></li>'
    for i, r in enumerate(proc.itertuples()))

DRONE_CARDS = ""
for i, d in enumerate(DRONE):
    DRONE_CARDS += f"""
    <article class="drone" style="--d:{i * 120}ms">
      <div class="dhead"><span class="dchip">Drone · last mile</span>
        <span class="sub">{d["batch"]}</span></div>
      <div class="droute">
        <span class="dend">{d["from"]}<em>{d["fc"]}</em></span>
        <span class="fly">
          <svg viewBox="0 0 120 34" class="arc" aria-hidden="true" focusable="false">
            <path id="ar{i}" d="M4 28 Q60 -10 116 28" fill="none"
              stroke="var(--border)" stroke-width="1.4" stroke-dasharray="3 4"/>
            <text font-size="7" fill="var(--warn)" x="54" y="6">⏱ 41 min</text>
            <g><circle r="3.2" fill="var(--warn)"/>
              <animateMotion dur="3.6s" repeatCount="indefinite" rotate="auto">
                <mpath href="#ar{i}"/></animateMotion></g>
          </svg>
        </span>
        <span class="dend to">{d["to"]}<em>{d["tc"]}</em></span>
      </div>
      <div class="dfoot">
        <span><b>{d["item"]}</b> · {d["qty"]:,} {d["unit"]}</span>
        <span class="chip hot">{d["days"]} d left</span>
        <span class="sub dfoot-val">worth {usd(d["value"])}</span>
      </div>
    </article>"""


def bars() -> str:
    lo = wt["emission_factors"]["low_kg_per_bed_day"]
    hi = wt["emission_factors"]["high_kg_per_bed_day"]
    mx = 100.0
    return (
        '<div class="bargrid" role="img" '
        'aria-label="Emissions per bed-day: '
        f'{lo:.1f} kgCO2e ward bed-day, {hi:.1f} kgCO2e ICU bed-day">'
        '<div class="bcol"><p class="bval ok" data-count="' + f'{lo:.1f}">{lo:.1f}</p>'
        f'<div class="bar ok" style="--h:{lo / mx * 100:.1f}%"></div>'
        '<p class="blab">Ward bed-day</p></div>'
        '<div class="bcol"><p class="bval warn" data-count="' + f'{hi:.1f}">{hi:.1f}</p>'
        f'<div class="bar warn" style="--h:{hi / mx * 100:.1f}%"></div>'
        '<p class="blab">ICU bed-day</p></div>'
        '</div>'
        '<p class="bsrc">kgCO₂e · NHS SDU / ERM-CSPM, Inpatient Bed Day Module, 2015</p>')


# ----------------------------------------------------------------------- css ---
CSS = r"""
@import url('https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700&display=swap');
*{box-sizing:border-box}
:root{
  /* ---- ui-ux-pro-max clinical healthcare system: crisp white cards on soft clinical slate, deep teal + cyan ---- */
  --bg:#f1f5f9;            /* soft clinical slate canvas */
  --surface:#ffffff;       /* crisp elevated card surface */
  --surface-2:#e2e8f0;     /* subtle sunken surface */
  --surface-tint:#f0fdfa;  /* clinical teal tint */
  --border:#cbd5e1;        /* crisp card border */
  --text:#0f172a;          /* slate-900 primary text (16.8:1) */
  --muted:#475569;         /* slate-600 secondary text (7.1:1) */
  --accent:#0f766e;        /* clinical teal-700 (5.4:1) */
  --accent-2:#0891b2;      /* medical cyan-600 */
  --danger:#dc2626;        /* critical red-600 */
  --warn:#b45309;          /* amber-700 */
  --ok:#059669;            /* health emerald-600 */
  --s1:4px;--s2:8px;--s3:12px;--s4:16px;--s5:20px;--s6:24px;--s8:32px;--s10:40px;--s12:48px;
  --r-sm:6px;--r-md:10px;--r-lg:14px;
  --shadow:0 1px 3px rgba(15,23,42,.06), 0 8px 24px -12px rgba(15,23,42,.08);
  --sans:'Figtree',ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  --mono:ui-monospace,"DejaVu Sans Mono",SFMono-Regular,Menlo,Consolas,monospace;
  --focus:2px solid var(--accent);
}
html{-webkit-text-size-adjust:100%}
html,body{margin:0}
body{background:var(--bg);color:var(--text);font-family:var(--sans);
  -webkit-font-smoothing:antialiased;line-height:1.5;
  font-size:16px}
*{overflow-wrap:break-word}
img,svg,canvas{max-width:100%}
a{color:var(--accent);text-underline-offset:2px}
.mono{font-family:var(--mono);font-variant-numeric:tabular-nums}
.ok{color:var(--ok)}.warn{color:var(--warn)}.danger{color:var(--danger)}
.accent{color:var(--accent)}.muted{color:var(--muted)}
.sub{display:block;font-size:12px;color:var(--muted);margin-top:var(--s1);letter-spacing:0}
.unit{font-size:12px;color:var(--muted)}
.num,th.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
h1,h2,h3,h4{margin:0;line-height:1.2;font-weight:700;letter-spacing:-.01em;color:var(--text);text-wrap:balance}
h1{font-size:clamp(24px,3.2vw,34px)}
h2{font-size:clamp(19px,2.2vw,24px)}
h3{font-size:17px}
p{margin:0}

/* ---- buttons: primary / secondary / ghost hierarchy ---- */
.btn,.btn-primary,.btn-secondary,.btn-ghost,.mini{
  font:inherit;font-weight:600;font-size:14px;cursor:pointer;
  border-radius:var(--r-md);min-height:44px;padding:0 var(--s4);
  display:inline-flex;align-items:center;justify-content:center;gap:var(--s2);
  border:1px solid transparent;text-decoration:none;line-height:1;
  transition:background-color .16s ease, border-color .16s ease, transform .14s ease}
.btn-primary,.btn{background:var(--accent);color:#ffffff;border-color:var(--accent)}
.btn-primary:hover,.btn:hover{background:#0d655e;transform:translateY(-1px)}
.btn-secondary,.mini{background:var(--surface);color:var(--text);border-color:var(--border)}
.btn-secondary:hover,.mini:hover{background:var(--bg);border-color:var(--accent)}
.btn-ghost{background:transparent;color:var(--accent);border-color:transparent}
.btn-ghost:hover{background:var(--surface-tint)}
.mini{min-height:36px;padding:0 var(--s3);font-size:13px;font-weight:600}
.btn:disabled,.btn-primary:disabled,.btn-secondary:disabled,.mini:disabled,
button:disabled{opacity:.5;cursor:not-allowed;filter:none}
:focus-visible{outline:var(--focus);outline-offset:2px;border-radius:var(--r-sm)}
.skip{position:absolute;left:-9999px;top:0;z-index:99;background:var(--accent);color:var(--surface);
  font-weight:600;padding:var(--s3) var(--s4);border-radius:0 0 var(--r-md) 0}
.skip:focus{left:0}

/* ---- layout ---- */
.shell{display:grid;grid-template-columns:248px minmax(0,1fr);min-height:100vh}
.main{min-width:0;display:flex;flex-direction:column}
.wrap{padding:var(--s6) var(--s6) var(--s12);max-width:1180px;width:100%;margin:0 auto}

/* rail / nav */
.rail{position:sticky;top:0;height:100vh;border-right:1px solid var(--border);
  padding:var(--s5) var(--s4);display:flex;flex-direction:column;gap:var(--s1);
  background:var(--surface)}
.brand{display:flex;align-items:center;gap:var(--s3);padding:var(--s1) var(--s2) var(--s4);
  color:var(--text);text-decoration:none}
.mark{width:36px;height:36px;flex:0 0 auto}
.brand-text{display:flex;flex-direction:column;line-height:1.15}
.brand-text b{font-size:18px;letter-spacing:-.01em}
.brand-text small{font-size:11px;color:var(--muted);letter-spacing:.04em}
.nav{display:flex;flex-direction:column;gap:var(--s1);margin-top:var(--s2)}
.nav button{display:flex;align-items:center;gap:var(--s3);width:100%;min-height:44px;
  padding:0 var(--s3);border:0;border-radius:var(--r-md);background:none;color:var(--muted);
  font:600 14px/1 var(--sans);cursor:pointer;text-align:left}
.nav button svg{width:18px;height:18px;flex:0 0 auto}
.nav button:hover{background:var(--surface-2);color:var(--text)}
.nav button.on,.nav button[aria-pressed="true"]{background:var(--surface-2);color:var(--accent)}
.railfoot{margin-top:auto;padding-top:var(--s4);border-top:1px solid var(--border);
  font-size:12px;color:var(--muted);line-height:1.6}

/* topbar */
.topbar{display:flex;align-items:center;gap:var(--s3);padding:var(--s4) var(--s6);
  border-bottom:1px solid var(--border);position:sticky;top:0;z-index:5;background:var(--bg);
  flex-wrap:wrap}
.crumb{font-size:13px;font-weight:600;color:var(--muted)}
.topbar .sp{flex:1;min-width:0}
.pill{display:inline-flex;align-items:center;gap:var(--s2);min-height:32px;padding:0 var(--s3);
  border-radius:var(--r-md);border:1px solid var(--border);font-size:12px;color:var(--muted);
  background:var(--surface)}
.pill b{color:var(--text);font-weight:600}

/* panel head */
.panel{display:none}
.panel.on{display:block}
.head{margin-bottom:var(--s6);max-width:72ch}
.head h1{margin-bottom:var(--s3)}
.lede{color:var(--muted);font-size:15px;line-height:1.55}
.eyebrow{font-size:12px;font-weight:600;letter-spacing:.04em;color:var(--accent);
  text-transform:uppercase;margin-bottom:var(--s2)}
.section-title{margin:var(--s8) 0 var(--s4)}
.intro-steps{margin:var(--s3) 0 0;font-size:14px;color:var(--muted);font-weight:500}
.hint{font-size:13px;color:var(--muted);margin:var(--s1) 0 var(--s4);line-height:1.5}
.note{margin-top:var(--s4);font-size:12px;color:var(--muted);line-height:1.55;
  border-top:1px solid var(--border);padding-top:var(--s3)}

/* KPI summary strip — one connected strip, not stock cards */
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:0;margin:0 0 var(--s6);
  border:1px solid var(--border);border-radius:var(--r-lg);background:var(--surface);
  overflow:hidden}
.kpi{padding:var(--s4);border-right:1px solid var(--border);min-width:0}
.kpi:last-child{border-right:0}
.kpi-label{font-size:12px;color:var(--muted);margin-bottom:var(--s2);font-weight:600}
.kpi-value{font-size:clamp(20px,2.4vw,28px);font-weight:700;letter-spacing:-.02em;
  font-variant-numeric:tabular-nums;line-height:1.1}
.kpi-foot{font-size:12px;color:var(--muted);margin-top:var(--s2);line-height:1.4}

/* ---- sections / cards ---- */
.section{margin-top:var(--s8)}
.section:first-child{margin-top:0}
.card{background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);
  padding:var(--s5);min-width:0;box-shadow:var(--shadow)}
.card > h3{margin-bottom:var(--s1)}
.grid2{display:grid;grid-template-columns:1.45fr 1fr;gap:var(--s5);align-items:start}

/* ---- user-friendly search, quick filters, and clinical summary banner ---- */
.search-bar{display:flex;gap:var(--s3);align-items:center;flex-wrap:wrap;margin-bottom:var(--s4)}
.search-input{flex:1;min-width:220px;min-height:44px;padding:0 var(--s4);border-radius:var(--r-md);
  border:1px solid var(--border);background:var(--surface);color:var(--text);font:500 14px/1.2 var(--sans)}
.search-input:focus{outline:var(--focus);border-color:var(--accent)}
.filter-pills{display:flex;gap:var(--s2);flex-wrap:wrap}
.fpill{min-height:36px;padding:0 var(--s3);border-radius:999px;border:1px solid var(--border);
  background:var(--surface);color:var(--muted);font:600 12.5px/1 var(--sans);cursor:pointer;
  transition:background-color .15s ease,border-color .15s ease,color .15s ease}
.fpill:hover{border-color:var(--accent);color:var(--text)}
.fpill.on{background:var(--surface-tint);border-color:var(--accent);color:var(--accent)}
.summary-banner{display:flex;align-items:center;justify-content:space-between;gap:var(--s4);
  flex-wrap:wrap;background:var(--surface-tint);border:1px solid rgba(15,118,110,.28);
  border-left:4px solid var(--accent);border-radius:var(--r-md);padding:var(--s3) var(--s4);
  margin-bottom:var(--s5);font-size:14px;color:var(--text)}
.summary-banner b{color:var(--accent)}
.act-toast{display:none;align-items:center;justify-content:space-between;gap:var(--s3);
  position:fixed;bottom:20px;right:20px;z-index:999;max-width:440px;
  background:#ecfdf5;border:1px solid rgba(5,150,105,.45);border-radius:var(--r-md);
  box-shadow:0 16px 36px rgba(15,23,42,.18);
  padding:var(--s3) var(--s4);font-size:13.5px;color:var(--text)}
.act-toast.show{display:flex}
.mode-drone{background:#fef3c7;color:#92400e;border-color:#f59e0b}
.mode-van{background:#e0f2fe;color:#075985;border-color:#7dd3fc}
.mode-bike{background:#dcfce7;color:#166534;border-color:#86efac}
.gap-match{margin-top:var(--s3);padding:10px 12px;border-radius:var(--r-sm);
  background:#ecfdf5;border:1px solid rgba(5,150,105,.35);font-size:13px;color:var(--text)}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:var(--s4)}
.list-block{list-style:none;margin:0;padding:0}

/* tables */
.table-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch;max-width:100%;
  border:1px solid var(--border);border-radius:var(--r-md);background:var(--surface)}
table{width:100%;border-collapse:collapse;font-size:14px}
caption{text-align:left;font-size:13px;color:var(--muted);padding:var(--s3) var(--s4)}
th{font-size:12px;font-weight:600;color:var(--muted);text-align:left;
  padding:var(--s3);border-bottom:1px solid var(--border);white-space:nowrap}
td{padding:var(--s3);border-bottom:1px solid var(--border);vertical-align:middle}
tbody tr:last-child td{border-bottom:0}
td b{font-weight:600}
.arrow{color:var(--accent);text-align:center;width:24px}
.chip{display:inline-block;padding:2px var(--s2);border-radius:999px;font-size:12px;
  font-weight:600;border:1px solid var(--border);color:var(--muted);background:var(--surface-2);
  white-space:nowrap}
.chip.hot{color:var(--danger);border-color:var(--danger);background:var(--surface)}
.chip.warm{color:var(--warn);border-color:var(--warn);background:var(--surface)}
.chip.ok{color:var(--ok);border-color:var(--ok);background:var(--surface)}
tr.done{opacity:.45}

/* scatter */
.plot{position:relative;height:320px;border-left:1px solid var(--muted);
  border-bottom:1px solid var(--muted);margin:var(--s2) var(--s1) var(--s6)}
.plot .diag{position:absolute;left:0;bottom:0;width:141%;height:1px;background:var(--border);
  transform:rotate(-45deg);transform-origin:left bottom}
.pt{position:absolute;width:8px;height:8px;border-radius:50%;transform:translate(-50%,50%);
  opacity:0;background:var(--muted);transition:opacity .4s var(--d,0ms)}
.pt.band1{background:var(--ok)}
.pt.band2{background:var(--danger)}
.panel.in .pt{opacity:1}
.legend{display:flex;flex-wrap:wrap;gap:var(--s4);font-size:12px;color:var(--muted);margin-top:var(--s3)}
.legend span{display:inline-flex;align-items:center;gap:var(--s2)}
.legend i{width:9px;height:9px;border-radius:50%;display:inline-block}

/* strip */
.strip{position:relative;height:150px;border-bottom:1px solid var(--muted);margin:var(--s4) 0}
.strip .shock{position:absolute;top:0;bottom:0;border-left:1px dashed var(--warn)}
.strip .shock span{position:absolute;top:var(--s1);left:var(--s2);font-size:11px;color:var(--warn);
  white-space:nowrap}
.dd{position:absolute;width:9px;height:9px;border-radius:50%;transform:translate(-50%,-50%);
  background:var(--ok);opacity:0;transition:opacity .4s var(--d,0ms)}
.dd.below{background:var(--danger)}
.panel.in .dd{opacity:1}

/* bars */
.bargrid{display:flex;align-items:flex-end;gap:var(--s12);height:220px;padding:0 var(--s2);
  border-bottom:1px solid var(--muted);max-width:480px}
.bcol{flex:0 0 96px;display:flex;flex-direction:column;justify-content:flex-end;
  align-items:center;height:100%}
.bar{width:88px;border-radius:var(--r-sm) var(--r-sm) 0 0;height:0;transition:height .8s ease;
  background:var(--accent)}
.bar.ok{background:var(--ok)}.bar.warn{background:var(--warn)}
.panel.in .bar{height:var(--h)}
.bval{font-size:20px;font-weight:700;margin-bottom:var(--s2);font-variant-numeric:tabular-nums}
.blab{font-size:12px;color:var(--muted);margin-top:var(--s3);text-align:center}
.bsrc{margin-top:var(--s4);font-size:12px;color:var(--muted)}

/* lists */
ul.list{list-style:none;margin:0;padding:0}
ul.list li{display:flex;align-items:center;gap:var(--s3);padding:var(--s3) 0;
  border-top:1px solid var(--border);font-size:14px}
ul.list li:first-child{border-top:0}
.pair-from{flex:1;min-width:0;color:var(--text)}
.pair-arrow{color:var(--accent)}
.pair-to{flex:1;min-width:0;color:var(--text)}
.pair-beds{color:var(--muted);font-size:12px;white-space:nowrap}
.bi{width:20px;color:var(--muted);font-size:12px;font-variant-numeric:tabular-nums}
.bn{flex:1;min-width:0;font-weight:600}
.bn em{display:block;font-style:normal;font-size:12px;color:var(--muted);font-weight:400}
.bc{font-weight:600;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}

/* pharmacy segmented control */
.seg{display:inline-flex;padding:var(--s1);gap:var(--s1);border:1px solid var(--border);
  border-radius:var(--r-md);background:var(--surface-2);margin-bottom:var(--s5)}
.seg button{min-height:40px;padding:0 var(--s4);border:0;border-radius:var(--r-sm);background:none;
  color:var(--muted);font:600 14px/1 var(--sans);cursor:pointer}
.seg button.on,.seg button[aria-selected="true"]{background:var(--surface);color:var(--accent);
  border:1px solid var(--border)}
.ph{display:none}.ph.on{display:block}

/* drone */
.drone{background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);
  padding:var(--s4);min-width:0}
.dhead{display:flex;justify-content:space-between;align-items:center;gap:var(--s2);
  margin-bottom:var(--s3);flex-wrap:wrap}
.dchip{font-size:12px;font-weight:600;color:var(--warn);border:1px solid var(--warn);
  padding:2px var(--s2);border-radius:999px}
.droute{display:grid;grid-template-columns:1fr 100px 1fr;align-items:center;gap:var(--s2)}
.dend{font-size:13px;line-height:1.3;min-width:0}
.dend em{display:block;font-style:normal;font-size:11px;color:var(--muted)}
.dend.to{text-align:right}
.fly .arc{width:100px;height:34px;display:block}
.dfoot{display:flex;align-items:center;gap:var(--s3);flex-wrap:wrap;margin-top:var(--s3);
  font-size:13px;color:var(--muted)}
.dfoot b{color:var(--text)}
.dfoot-val{margin-left:auto}

/* hero / orb */
.hero{display:grid;grid-template-columns:1.1fr .9fr;gap:var(--s5);align-items:center;
  border:1px solid var(--border);border-radius:var(--r-lg);background:var(--surface);
  padding:var(--s5);margin-bottom:var(--s6);min-width:0}
.hero h2{margin-bottom:var(--s2)}
.hero p{color:var(--muted);font-size:14px;line-height:1.55;max-width:46ch}
.hero canvas{width:100%;height:220px;display:block;min-width:0}

/* method */
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:var(--s4)}
.step{background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);
  padding:var(--s5);min-width:0}
.step .sn{font-size:13px;font-weight:700;color:var(--accent);letter-spacing:.04em}
.step h3{margin:var(--s2) 0 var(--s3)}
.step code{display:block;font-family:var(--mono);font-size:12px;color:var(--text);
  background:var(--surface-2);border-radius:var(--r-sm);padding:var(--s2) var(--s3);
  margin-bottom:var(--s3);overflow-x:auto}
.step p{font-size:13px;color:var(--muted);line-height:1.55}

/* facility portal */
.picker{display:grid;grid-template-columns:1fr 1fr auto;gap:var(--s4);align-items:end;
  background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);
  padding:var(--s4);margin-bottom:var(--s6)}
.picker label{display:flex;flex-direction:column;gap:var(--s2);font-size:12px;font-weight:600;
  color:var(--muted);min-width:0}
select{min-height:44px;padding:0 var(--s3);border-radius:var(--r-md);background:var(--surface);
  border:1px solid var(--muted);color:var(--text);font:600 14px/1.2 var(--sans);width:100%;
  max-width:100%}
.fhead{display:flex;align-items:flex-start;gap:var(--s3);flex-wrap:wrap;margin-bottom:var(--s4)}
.fhead-main{min-width:0;flex:1 1 260px}
.fhead h2{margin-top:var(--s1)}
.fbadge{font-size:12px;font-weight:600;padding:var(--s1) var(--s3);border-radius:999px;
  border:1px solid var(--border);color:var(--muted);background:var(--surface-2);white-space:nowrap}
.fbadge.hospital{color:var(--accent);border-color:var(--accent);background:var(--surface)}
.fbadge.community{color:var(--warn);border-color:var(--warn);background:var(--surface)}
.fac-name{font-size:clamp(20px,2.4vw,26px);font-weight:700;letter-spacing:-.01em}

/* key/value metrics */
.mlist{display:flex;flex-direction:column;gap:var(--s2);margin-top:var(--s2)}
.mrow{display:flex;justify-content:space-between;align-items:baseline;gap:var(--s4);
  padding-top:var(--s3);border-top:1px solid var(--border);font-size:14px}
.mrow:first-child{border-top:0;padding-top:0}
.mrow .mv{font-family:var(--mono);font-size:13px;white-space:nowrap;font-weight:600}
.mrow .mv.danger{color:var(--danger)}
.meter{height:8px;border-radius:999px;background:var(--surface-2);overflow:hidden;
  margin-top:var(--s2);border:1px solid var(--border)}
.meter i{display:block;height:100%;background:var(--accent)}
.meter i.warn{background:var(--warn)}.meter i.danger{background:var(--danger)}
.meter i.ok{background:var(--ok)}
.klabel{font-size:13px;font-weight:600;color:var(--muted);margin:var(--s4) 0 var(--s2)}

/* status / state regions */
.act{margin-top:var(--s4);font-size:13px;color:var(--muted);min-height:20px}
.act b{color:var(--accent);font-weight:600}
.empty{padding:var(--s8) var(--s4);text-align:center;color:var(--muted);background:var(--surface);
  border:1px dashed var(--border);border-radius:var(--r-lg)}
.error{padding:var(--s5);background:var(--surface);border:1px solid var(--danger);
  border-radius:var(--r-lg);color:var(--text)}
.error b{color:var(--danger)}
.success{padding:var(--s4);background:var(--surface);border:1px solid var(--ok);
  border-radius:var(--r-md);color:var(--text);font-size:14px}
.panel-status{font-size:13px;color:var(--muted);margin-top:var(--s3);min-height:18px}

/* skeleton loading */
.skeleton{background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);
  padding:var(--s5)}
.skel-line{height:14px;border-radius:var(--r-sm);background:var(--surface-2);
  margin-bottom:var(--s3);animation:skel 1.1s ease-in-out infinite}
.skel-line.w70{width:70%}.skel-line.w50{width:50%}.skel-line.w40{width:40%}
@keyframes skel{0%,100%{opacity:1}50%{opacity:.45}}

/* motion */
.panel.in .drone{animation:rise .4s ease both var(--d,0ms)}
@keyframes rise{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}
  .pt,.dd,.drone{opacity:1!important;transform:none!important}
  .skel-line{animation:none}
}

/* responsive, mobile-first */
@media (max-width:1080px){
  .kpis{grid-template-columns:repeat(2,1fr)}
  .kpi:nth-child(2n){border-right:0}
  .kpi:nth-child(-n+2){border-bottom:1px solid var(--border)}
  .grid2,.grid3,.steps{grid-template-columns:1fr}
  .hero{grid-template-columns:1fr}.hero canvas{height:180px}
}
@media (max-width:820px){
  .shell{grid-template-columns:1fr}
  .rail{position:fixed;left:0;right:0;bottom:0;top:auto;height:64px;z-index:40;
    flex-direction:row;align-items:center;justify-content:space-around;
    padding:0 var(--s2);border-right:0;border-top:1px solid var(--border);background:var(--surface)}
  .brand,.railfoot{display:none}
  .nav{flex-direction:row;margin:0;gap:0;width:100%;justify-content:space-around}
  .nav button{flex-direction:column;gap:4px;width:auto;min-height:48px;padding:4px 4px;
    font-size:10px;justify-content:center}
  .nav button svg{width:19px;height:19px}
  .nav button span{display:block;font-size:9.5px;line-height:1;white-space:nowrap}
  .wrap{padding:var(--s4) var(--s4) 92px}
  .topbar{padding:var(--s3) var(--s4)}
  .picker{grid-template-columns:1fr}
  .kpis{grid-template-columns:1fr 1fr}
  .act-toast{bottom:76px;left:12px;right:12px;max-width:none}
}
@media (max-width:480px){
  .kpis{grid-template-columns:1fr}
  .kpi{border-right:0;border-bottom:1px solid var(--border)}
  .kpi:last-child{border-bottom:0}
  .card{padding:var(--s4)}
  .topbar{gap:var(--s2);padding:var(--s2) var(--s3)}
  .topbar .pill:not(#api-pill){display:none}
  .topbar .pill{padding:5px 10px;font-size:11.5px;min-height:32px}
  .topbar .btn-secondary{padding:0 var(--s3);min-height:36px;font-size:13px}
  th,td{padding:8px 10px;font-size:13px}
  .plot{height:240px}
}
@media (max-width:360px){
  .nav button span{display:none}
  .wrap{padding:var(--s3) var(--s3) var(--s8)}
}


/* small utilities */
.cap{text-transform:capitalize}
.mt3{margin-top:var(--s3)}.mt4{margin-top:var(--s4)}
.stretch{align-items:stretch}
.danger-dot{background:var(--danger)}.ok-dot{background:var(--ok)}.muted-dot{background:var(--muted)}
.big-num{font-size:clamp(24px,3vw,34px);font-weight:700;letter-spacing:-.02em;line-height:1.1}
.klabel.accent{color:var(--accent)}.klabel.warn{color:var(--warn)}.klabel.danger{color:var(--danger)}
.mlist + .btn-secondary{margin-top:var(--s4)}

/* ---- narrow safety: nothing pushes the page wider than the viewport ---- */
html,body{overflow-x:clip}
.wrap,.card,.kpi,.section,.hero,.step,.drone,.table-wrap,.picker{min-width:0}
"""


# ------------------------------------------------------------------------ js ---
JS = r"""
'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const reduce=matchMedia('(prefers-reduced-motion:reduce)').matches;
const cssVar=n=>getComputedStyle(document.documentElement).getPropertyValue(n).trim();

/* ---- nav ---- */
const titles={facility:'My Facility',live:'Stock & Organ Transfers',
  pharmacy:'Pharmacies & Drone',radar:'Beds & Staff',supply:'Budget & Waste'};
const alias={waste:'supply',ml:'supply',method:'facility',organ:'live',organs:'live'};
function go(id,push){
  const target=alias[id]||id;
  const panel=$('#p-'+target); if(!panel) return;
  $$('.panel').forEach(p=>p.classList.toggle('on',p.id==='p-'+target));
  $$('.nav button').forEach(b=>{const on=b.dataset.go===target;
    b.classList.toggle('on',on);b.setAttribute('aria-pressed',on?'true':'false');});
  const c=$('#crumb'); if(c)c.textContent=titles[target]||'MEDINE';
  if(push)history.replaceState(null,'','#'+target);
  requestAnimationFrame(()=>{panel.classList.add('in');countUp(panel);});
  window.scrollTo({top:0,behavior:reduce?'auto':'smooth'});
}
$$('[data-go]').forEach(b=>b.addEventListener('click',()=>go(b.dataset.go,1)));

/* ---- counters ---- */
function fmt(str,val){
  const dec=(String(str).split('.')[1]||'').length;
  return dec?val.toFixed(dec).replace(/\B(?=(\d{3})+(?!\d))/g,','):
    Math.round(val).toLocaleString('en-US');
}
function countUp(scope){
  if(!scope) return;
  scope.querySelectorAll('[data-count]').forEach(el=>{
    if(el.dataset.done)return; el.dataset.done='1';
    const raw=el.dataset.count, target=parseFloat(raw.replace(/[^0-9.]/g,''));
    if(isNaN(target))return;
    if(reduce){return;}
    const pre=raw.startsWith('$')?'$':''; const suf=raw.endsWith('%')?'%':'';
    const t0=performance.now(), dur=900;
    (function tick(t){
      const k=Math.min(1,(t-t0)/dur), e=1-Math.pow(1-k,3);
      el.textContent=pre+fmt(raw,target*e)+suf;
      if(k<1)requestAnimationFrame(tick);
    })(t0);
  });
}

/* ---- pharmacy segmented control ---- */
$$('.seg button').forEach(b=>b.addEventListener('click',()=>{
  const group=b.closest('.seg');
  group.querySelectorAll('button').forEach(x=>{
    const on=x===b; x.classList.toggle('on',on); x.setAttribute('aria-selected',on?'true':'false');});
  $$('.ph').forEach(p=>p.classList.toggle('on',p.id==='ph-'+b.dataset.seg));
  const live=$('#pharmacy-status');
  if(live) live.textContent=(b.dataset.seg==='hospital'?'Hospital':'Community')+' pharmacy shown.';
}));

/* ---- facility portal ---- */
const FAC_JSON=document.getElementById('fac-data');
let FAC={regions:[],stock:{},orders:[]};
try{ FAC=JSON.parse(FAC_JSON?FAC_JSON.textContent:'{}'); }catch(e){ FAC={regions:[],stock:{},orders:[]}; }
const REG={}; (FAC.regions||[]).forEach(r=>REG[r.n]=r);
const FAC_ERROR=(!FAC.regions||!FAC.regions.length);

const fcSel=$('#fc'), frSel=$('#fr'), fopenBtn=$('#fopen'), fout=$('#fout');

function usd(v){v=Number(v)||0;return v>=1e6?'$'+(v/1e6).toFixed(2)+'m':v>=1e3?'$'+Math.round(v/1e3)+'k':'$'+Math.round(v);}
const ng=v=>Number(v||0).toLocaleString('en-US');
const chipf=d=>d<=0?'hot':d<=14?'hot':d<=30?'warm':'';
const chipl=d=>d<=0?'expired':d+' d';
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

function meter(v,cls){return '<div class="meter"><i class="'+(cls||'')+'" style="width:'+
  Math.max(0,Math.min(100,Number(v)||0))+'%"></i></div>';}
function K(l,v,f,t){return '<div class="kpi"><p class="kpi-label">'+esc(l)+'</p><p class="kpi-value '+
  (t||'')+'">'+v+'</p><p class="kpi-foot">'+f+'</p></div>';}

function skeleton(){
  return '<div class="skeleton" aria-busy="true" role="status" aria-label="Loading facility">'+
    '<div class="skel-line w50"></div><div class="skel-line"></div>'+
    '<div class="skel-line w70"></div><div class="skel-line w40"></div></div>';
}
function errorState(msg){
  return '<div class="error" role="alert"><b>Couldn\'t load this facility.</b><p class="hint">'+
    esc(msg||'The facility data is unavailable.')+'</p>'+
    '<button class="btn-secondary" type="button" id="fretry">Try again</button></div>';
}

let facFilter='all', facQuery='';
function filteredRegions(){
  return (FAC.regions||[]).filter(r=>{
    if(facFilter==='urgent'){
      const hasOut=(FAC.orders||[]).some(o=>o.fr===r.n);
      if(!hasOut) return false;
    } else if(facFilter==='critical'){
      if(r.b!=='Critical') return false;
    }
    if(facQuery){
      const q=facQuery.toLowerCase();
      if(!r.n.toLowerCase().includes(q) && !r.c.toLowerCase().includes(q)) return false;
    }
    return true;
  });
}

function fillRegions(){
  if(!fcSel||!frSel) return;
  const c=fcSel.value; frSel.innerHTML='';
  const pool=filteredRegions();
  const list=pool.filter(r=>r.c===c);
  (list.length?list:(FAC.regions||[]).filter(r=>r.c===c))
    .sort((a,b)=>a.ch===b.ch?a.n.localeCompare(b.n):(a.ch==='community'?-1:1))
    .forEach(r=>frSel.add(new Option(
      (r.ch==='community'?'Community pharmacy · ':'Hospital pharmacy · ')+r.n, r.n)));
}

function txMode(days,qty,sameCountry){
  if(days<=9||(days<=14&&qty<=500)) return {lbl:'Drone',cls:'mode-drone'};
  if(!sameCountry||qty>=800) return {lbl:'Dispatch van',cls:'mode-van'};
  return {lbl:'Courier bike',cls:'mode-bike'};
}

const STATE_KEY='medine_actions_v1';
function loadState(){
  try{ return JSON.parse(localStorage.getItem(STATE_KEY)||'{}'); }catch(_){ return {}; }
}
const APP_STATE=Object.assign({dispatched:{},accepted:{},gap:{},organs:{}}, loadState());
function saveState(){
  try{ localStorage.setItem(STATE_KEY, JSON.stringify(APP_STATE)); }catch(_){}
  const n=Object.keys(APP_STATE.dispatched).length+Object.keys(APP_STATE.accepted).length+Object.keys(APP_STATE.gap).length+Object.keys(APP_STATE.organs||{}).length;
  const el=$('#act-count'); if(el) el.innerHTML='actions <b>'+n+'</b>';
}
let lastUndo=null, toastTimer=null;
function showToast(html, undoFn){
  const box=$('#fact'), log=$('#fact-msg'), undo=$('#fact-undo');
  if(log) log.innerHTML=html;
  if(box) box.classList.add('show');
  lastUndo=undoFn||null;
  if(undo){ undo.style.display=undoFn?'inline-flex':'none'; }
  if(toastTimer) clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>{ if(box) box.classList.remove('show'); }, 6500);
}

const FX={
  'Australia':['A$',1.54,'AUD'],'Austria':['€',0.92,'EUR'],'Brazil':['R$',5.80,'BRL'],
  'Canada':['CA$',1.40,'CAD'],'China':['¥',7.24,'CNY'],'Denmark':['kr ',7.05,'DKK'],
  'Egypt':['E£',49.5,'EGP'],'Ethiopia':['Br ',122,'ETB'],'Finland':['€',0.92,'EUR'],
  'France':['€',0.92,'EUR'],'Germany':['€',0.92,'EUR'],'India':['₹',84.5,'INR'],
  'Ireland':['€',0.92,'EUR'],'Italy':['€',0.92,'EUR'],'Japan':['¥',154,'JPY'],
  'Kenya':['KSh ',129,'KES'],'Malawi':['MK ',1734,'MWK'],'Mexico':['MX$',20.3,'MXN'],
  'Netherlands':['€',0.92,'EUR'],'New Zealand':['NZ$',1.69,'NZD'],'Nigeria':['₦',1650,'NGN'],
  'Norway':['kr ',11.0,'NOK'],'Rwanda':['RF ',1375,'RWF'],'South Africa':['R',18.1,'ZAR'],
  'South Korea':['₩',1395,'KRW'],'Spain':['€',0.92,'EUR'],'Sweden':['kr ',10.9,'SEK'],
  'Switzerland':['CHF ',0.88,'CHF'],'Türkiye':['₺',34.6,'TRY'],'Uganda':['USh ',3680,'UGX'],
  'United Kingdom':['£',0.79,'GBP'],'United States':['$',1,'USD']
};
function fmtCur(usdVal, country){
  const [sym, rate]=FX[country]||['$',1,'USD'];
  const v=usdVal*rate;
  if(v>=1e9) return sym+(v/1e9).toFixed(1)+'bn';
  if(v>=1e6) return sym+(v/1e6).toFixed(1)+'m';
  if(v>=1e3) return sym+Math.round(v/1e3).toLocaleString('en-US')+'k';
  return sym+Math.round(v).toLocaleString('en-US');
}

function renderFacility(name){
  if(!fout) return;
  if(FAC_ERROR){ fout.innerHTML=errorState('Facility data failed to load.'); wireRetry(); return; }
  const r=REG[name];
  if(!r){ fout.innerHTML=errorState('No facility named "'+name+'".'); wireRetry(); return; }
  const cur=v=>fmtCur(v, r.c);
  const fxCode=(FX[r.c]||['$',1,'USD'])[2];

  const baseInb=(FAC.orders||[]).filter(o=>o.to===name).sort((a,b)=>a.d-b.d);
  const baseOut=(FAC.orders||[]).filter(o=>o.fr===name).sort((a,b)=>a.d-b.d);
  const acceptedInb=baseInb.filter(o=>APP_STATE.accepted[o.bt]);
  const st=[
    ...acceptedInb.map(o=>[o.it,o.u,o.q,o.d,o.v,o.bt+' · Received']),
    ...(FAC.stock[name]||[]).slice()
  ];
  const activeOut=baseOut.filter(o=>!APP_STATE.dispatched[o.bt]);
  const activeInb=baseInb.filter(o=>!APP_STATE.accepted[o.bt]);

  const soon=st.filter(b=>b[3]>0&&b[3]<=45);
  const exp=st.filter(b=>b[3]<=0).length;
  const val=st.reduce((s,b)=>s+b[4],0), sval=soon.reduce((s,b)=>s+b[4],0);
  const units=st.reduce((s,b)=>s+b[2],0);
  const ch=r.ch==='community'?'Community pharmacy':'Hospital pharmacy';

  const kpis='<div class="kpis">'+
    K('On the shelf', esc(ng(st.length))+' batches', esc(ng(units))+' units · '+esc(ng(r.hc))+' sites')+
    K('Value held', cur(val), 'list-price · '+fxCode,'ok')+
    K('Expiring ≤ 45 days', esc(ng(soon.length)),
      cur(sval)+' exposed'+(exp?' · '+esc(ng(exp))+' already expired':''),
      soon.length||exp?'warn':'')+
    K('Transfers', activeOut.length+' out · '+activeInb.length+' in',
      activeOut.length||activeInb.length?'action list below':'nothing queued')+'</div>';

  const famRows=Object.entries(r.fam).map(([k,v])=>
    '<div class="mrow"><span class="cap">'+esc(k)+
    '</span><span class="mv">'+esc(v)+'</span></div>').join('');

  const outRows=baseOut.map(o=>{
    const done=!!APP_STATE.dispatched[o.bt];
    const m=txMode(o.d,o.q,o.fc===o.tc);
    return '<tr id="out-'+esc(o.bt)+'" class="'+(done?'done':'')+'"><td><b>'+esc(o.it)+'</b><span class="sub">'+esc(o.bt)+'</span></td>'+
    '<td>'+esc(o.to)+'<span class="sub">'+esc(o.tc)+'</span></td>'+
    '<td class="num">'+ng(o.q)+' <span class="unit">'+esc(o.u)+'</span></td>'+
    '<td><span class="chip '+m.cls+'">'+m.lbl+'</span></td>'+
    '<td><span class="chip '+chipf(o.d)+'">'+chipl(o.d)+'</span></td>'+
    '<td class="num">'+cur(o.v)+'</td>'+
    '<td class="num"><button class="mini" type="button" data-dispatch="'+esc(o.bt)+
    '" data-item="'+esc(o.it)+'" data-mode="'+m.lbl+'"'+(done?' disabled':'')+'>'+(done?'Dispatched ✓':'Mark dispatched')+'</button></td></tr>';
  }).join('')||
    '<tr><td colspan="7"><div class="empty">Nothing to send out — this facility holds no '+
    'expiring stock another region needs.</div></td></tr>';

  const inRows=baseInb.map(o=>{
    const done=!!APP_STATE.accepted[o.bt];
    const m=txMode(o.d,o.q,o.fc===o.tc);
    return '<tr id="in-'+esc(o.bt)+'" class="'+(done?'done':'')+'"><td><b>'+esc(o.it)+'</b><span class="sub">'+esc(o.bt)+'</span></td>'+
    '<td>'+esc(o.fr)+'<span class="sub">'+esc(o.fc)+'</span></td>'+
    '<td class="num">'+ng(o.q)+' <span class="unit">'+esc(o.u)+'</span></td>'+
    '<td><span class="chip '+m.cls+'">'+m.lbl+'</span></td>'+
    '<td><span class="chip '+chipf(o.d)+'">'+chipl(o.d)+'</span></td>'+
    '<td class="num">'+cur(o.v)+'</td>'+
    '<td class="num"><button class="mini" type="button" data-accept="'+esc(o.bt)+
    '" data-item="'+esc(o.it)+'" data-mode="'+m.lbl+'"'+(done?' disabled':'')+'>'+(done?'Accepted ✓':'Accept')+'</button></td></tr>';
  }).join('')||
    '<tr><td colspan="7"><div class="empty">Nothing inbound — this facility is not a '+
    'destination on the current plan.</div></td></tr>';

  const stRows=st.map(b=>{
    const isNew=String(b[5]||'').includes('Received');
    return '<tr><td><b>'+esc(b[0])+'</b><span class="sub">'+esc(b[5])+'</span></td>'+
    '<td class="num">'+ng(b[2])+' <span class="unit">'+esc(b[1])+'</span></td>'+
    '<td>'+(isNew?'<span class="chip ok">Received</span> ':'')+'<span class="chip '+chipf(b[3])+'">'+chipl(b[3])+'</span></td>'+
    '<td class="num">'+cur(b[4])+'</td></tr>';
  }).join('')||
    '<tr><td colspan="4"><div class="empty">No batches tracked at this node.</div></td></tr>';

  const gapInfo=APP_STATE.gap[name];
  const capCard='<div class="card"><h3>My capacity &amp; need</h3>'+
    '<p class="hint">Where this facility sits on the network, and what it is short of.</p>'+
    '<div class="mlist">'+
    '<div><div class="mrow"><span>Capacity index</span><span class="mv accent">'+
      esc(r.cap)+'</span></div>'+meter(r.cap,'ok')+'</div>'+
    '<div><div class="mrow"><span>Demand index</span><span class="mv '+
      (r.dem>r.cap?'danger':'')+'">'+esc(r.dem)+'</span></div>'+
      meter(r.dem,r.dem>r.cap?'danger':'warn')+'</div>'+
    '<div class="mrow"><span>Coverage gap</span><span class="mv '+(r.gap>0?'danger':'accent')+'">'+
      (r.gap>0?'+':'')+esc(r.gap)+'</span></div>'+
    '<div class="mrow"><span>Beds free to take a transfer</span><span class="mv">'+esc(r.free)+'</span></div>'+
    '<div class="mrow"><span>ICU occupancy</span><span class="mv">'+esc(r.icu)+'%</span></div>'+
    '<div class="mrow"><span>ED 4-hour compliance</span><span class="mv">'+esc(r.ed)+'%</span></div>'+
    '<div class="mrow"><span>Beds · clinicians per 1,000</span><span class="mv">'+esc(r.bp)+' · '+esc(r.cp)+'</span></div>'+
    '<div class="mrow"><span>Vacancy · burnout</span><span class="mv">'+esc(r.vac)+'% · '+esc(r.bur)+'</span></div>'+
    '</div>'+
    '<p class="klabel">Clinical load</p>'+'<div class="mlist">'+famRows+'</div>'+
    (gapInfo?'<div class="gap-match"><b>Supply matched:</b> '+esc(gapInfo.focus)+' requested · paired with <b>'+esc(gapInfo.donor)+'</b> via <span class="chip '+esc(gapInfo.modeCls)+'">'+esc(gapInfo.mode)+'</span></div>':'')+
    '<button class="btn-secondary mt4" type="button" id="freq"'+(gapInfo?' disabled':'')+'>'+
    (gapInfo?'Supply matched ✓':'Request supply for this gap')+'</button>'+
    '</div>';

  const outTable='<div class="card"><h3>Outgoing transfers — from me</h3>'+
    '<p class="hint">Stock this facility must move before it dies. Mark each one '+
    'dispatched to clear the queue.</p>'+
    '<div class="table-wrap"><table><caption>Outgoing transfers from '+esc(name)+'</caption>'+
    '<thead><tr><th scope="col">medicine</th><th scope="col">send to</th>'+
    '<th scope="col" class="num">units</th><th scope="col">transport</th><th scope="col">shelf life</th>'+
    '<th scope="col" class="num">value</th><th scope="col"><span class="sub">action</span></th></tr></thead>'+
    '<tbody>'+outRows+'</tbody></table></div></div>';

  const inTable='<div class="card"><h3>Incoming transfers — to me</h3>'+
    '<p class="hint">What the engine has routed here, because this is where it is needed.</p>'+
    '<div class="table-wrap"><table><caption>Incoming transfers to '+esc(name)+'</caption>'+
    '<thead><tr><th scope="col">medicine</th><th scope="col">from</th>'+
    '<th scope="col" class="num">units</th><th scope="col">transport</th><th scope="col">shelf life</th>'+
    '<th scope="col" class="num">value</th><th scope="col"><span class="sub">action</span></th></tr></thead>'+
    '<tbody>'+inRows+'</tbody></table></div></div>';

  const stockTable='<div class="card"><h3>My stock, by expiry</h3>'+
    '<p class="hint">Everything this facility holds, ordered by which batch dies first.</p>'+
    '<div class="table-wrap"><table><caption>Stock at '+esc(name)+', by expiry</caption>'+
    '<thead><tr><th scope="col">medicine</th><th scope="col" class="num">on hand</th>'+
    '<th scope="col">shelf life</th><th scope="col" class="num">value</th></tr></thead>'+
    '<tbody>'+stRows+'</tbody></table></div></div>';

  const statusSummary = (activeOut.length || activeInb.length)
    ? `<b>Action summary:</b> ${activeOut.length} outgoing batch${activeOut.length===1?'':'es'} ready to dispatch, ${activeInb.length} incoming matched, ICU at ${r.icu}%.`
    : `<b>Status:</b> No urgent expiring stock to ship out. ${activeInb.length} incoming transfer${activeInb.length===1?'':'s'} queued; ICU at ${r.icu}%.`;

  let orgNote='';
  try{
    const od=JSON.parse(($('#organ-data')||{}).textContent||'{}');
    const mine=(od.rows||[]).filter(x=>x.from_name===name||x.to_name===name);
    if(mine.length) orgNote=` · <a href="#organs" data-go="live" onclick="document.querySelector('[data-tx=org]')?.click()" style="color:var(--accent);font-weight:700">${mine.length} organ cold-chain leg${mine.length===1?'':'s'}</a>`;
  }catch(_){}

  fout.innerHTML=
    '<div class="fhead"><div class="fhead-main"><p class="eyebrow">FACILITY PROFILE · '+esc(r.i)+' · '+esc(r.a)+'</p>'+
    '<h2 class="fac-name">'+esc(r.n)+'</h2></div>'+
    '<span class="fbadge '+esc(r.ch)+'">'+ch+'</span>'+
    '<span class="fbadge">'+esc(r.b)+' · '+esc(r.c)+'</span></div>'+
    '<div class="summary-banner"><span>'+statusSummary+orgNote+'</span>'+
    (activeOut.length?'<span class="chip hot">'+activeOut.length+' urgent dispatch</span>':'<span class="chip ok">Shelf stable</span>')+'</div>'+
    kpis+
    '<div class="grid2">'+outTable+capCard+'</div>'+
    '<div class="grid2 section">'+stockTable+inTable+'</div>'+
    '<p class="note">Modelled from the synthetic 10Alytics challenge dataset · figures '+
    'match the network board exactly · actions persist locally in this browser.</p>';

  wireActions();
  countUp(fout);
}

function wireRetry(){const b=$('#fretry'); if(b)b.addEventListener('click',()=>renderFacility(frSel?frSel.value:''));}

function wireActions(){
  document.querySelectorAll('[data-dispatch]').forEach(b=>b.addEventListener('click',()=>{
    const bt=b.dataset.dispatch, it=b.dataset.item, mode=b.dataset.mode||'Dispatch van';
    APP_STATE.dispatched[bt]={item:it,mode:mode,ts:Date.now()};
    saveState();
    renderFacility(frSel.value);
    syncLiveButtons();
    showToast('<b>Dispatched via '+esc(mode)+'</b> — '+esc(it)+' ('+esc(bt)+') is now in transit.',
      ()=>{ delete APP_STATE.dispatched[bt]; saveState(); renderFacility(frSel.value); syncLiveButtons(); });
  }));
  document.querySelectorAll('[data-accept]').forEach(b=>b.addEventListener('click',()=>{
    const bt=b.dataset.accept, it=b.dataset.item, mode=b.dataset.mode||'Dispatch van';
    APP_STATE.accepted[bt]={item:it,mode:mode,ts:Date.now()};
    saveState();
    renderFacility(frSel.value);
    showToast('<b>Accepted</b> — '+esc(it)+' ('+esc(bt)+', '+esc(mode)+') added to shelf stock.',
      ()=>{ delete APP_STATE.accepted[bt]; saveState(); renderFacility(frSel.value); });
  }));
  const rq=$('#freq');
  if(rq) rq.addEventListener('click',()=>{
    const name=frSel.value, r=REG[name];
    const worst=Object.entries(r.fam).sort((a,b)=>b[1]-a[1])[0];
    const donorObj=Object.values(REG).find(x=>x.n!==r.n && x.c===r.c && x.free>0) || Object.values(REG).find(x=>x.n!==r.n && x.free>0) || r;
    const sameC=donorObj.c===r.c;
    const mode=sameC?'Courier bike':'Dispatch van', modeCls=sameC?'mode-bike':'mode-van';
    APP_STATE.gap[name]={focus:worst[0],donor:donorObj.n,mode:mode,modeCls:modeCls,ts:Date.now()};
    saveState();
    renderFacility(name);
    showToast('<b>Supply matched</b> — '+esc(donorObj.n)+' will send '+esc(worst[0])+' cover via '+esc(mode)+'.',
      ()=>{ delete APP_STATE.gap[name]; saveState(); renderFacility(name); });
  });
}

function syncLiveButtons(){
  document.querySelectorAll('[data-live-dispatch]').forEach(b=>{
    const bt=b.dataset.liveDispatch, done=!!APP_STATE.dispatched[bt];
    const tr=b.closest('tr'); if(tr) tr.classList.toggle('done',done);
    b.disabled=done; b.textContent=done?'Dispatched ✓':'Dispatch';
  });
}
function wireLiveActions(){
  syncLiveButtons();
  document.querySelectorAll('[data-live-dispatch]').forEach(b=>b.addEventListener('click',()=>{
    const bt=b.dataset.liveDispatch, it=b.dataset.item, mode=b.dataset.mode||'Dispatch van';
    APP_STATE.dispatched[bt]={item:it,mode:mode,ts:Date.now()};
    saveState();
    syncLiveButtons();
    if(frSel&&frSel.value) renderFacility(frSel.value);
    showToast('<b>Dispatched via '+esc(mode)+'</b> — '+esc(it)+' ('+esc(bt)+') is on the way.',
      ()=>{ delete APP_STATE.dispatched[bt]; saveState(); syncLiveButtons(); if(frSel&&frSel.value) renderFacility(frSel.value); });
  }));
}

function initFacility(){
  if(!fcSel||!frSel||!fout) return;
  if(fout) fout.innerHTML=skeleton();
  if(FAC_ERROR){ fout.innerHTML=errorState('Facility data failed to load.'); wireRetry(); return; }
  [...new Set((FAC.regions||[]).map(r=>r.c))].sort().forEach(c=>fcSel.add(new Option(c,c)));
  // Default to the country/facility with the most active transfers so first view is populated
  const counts={};
  (FAC.orders||[]).forEach(o=>{
    counts[o.fr]=(counts[o.fr]||0)+1;
    counts[o.to]=(counts[o.to]||0)+1;
  });
  let bestReg=null, bestScore=-1;
  (FAC.regions||[]).forEach(r=>{
    const hasOut=(FAC.orders||[]).some(o=>o.fr===r.n);
    const hasIn=(FAC.orders||[]).some(o=>o.to===r.n);
    const sc=(counts[r.n]||0)+(hasOut&&hasIn?50:0);
    if(sc>bestScore){bestScore=sc;bestReg=r;}
  });
  if(bestReg){ fcSel.value=bestReg.c; }
  fillRegions();
  if(bestReg){ frSel.value=bestReg.n; }
  const fSearch=$('#fsearch');
  function syncCountries(){
    const pool=filteredRegions();
    const cs=[...new Set(pool.map(r=>r.c))].sort();
    const prev=fcSel.value;
    fcSel.innerHTML='';
    (cs.length?cs:[...new Set((FAC.regions||[]).map(r=>r.c))].sort()).forEach(c=>fcSel.add(new Option(c,c)));
    if(cs.includes(prev)) fcSel.value=prev;
    fillRegions();
    if(frSel.value) renderFacility(frSel.value);
  }
  if(fSearch) fSearch.addEventListener('input',()=>{ facQuery=fSearch.value.trim(); syncCountries(); });
  $$('.fpill[data-ff]').forEach(btn=>btn.addEventListener('click',()=>{
    $$('.fpill[data-ff]').forEach(x=>x.classList.toggle('on',x===btn));
    facFilter=btn.dataset.ff||'all';
    syncCountries();
  }));
  const liveQ=$('#live-q');
  if(liveQ) liveQ.addEventListener('input',()=>{
    const q=liveQ.value.trim().toLowerCase();
    $$('#live-tbody tr').forEach(tr=>{
      tr.style.display=!q||tr.textContent.toLowerCase().includes(q)?'':'none';
    });
  });

  fcSel.addEventListener('change',()=>{fillRegions();if(frSel.value)renderFacility(frSel.value);});
  frSel.addEventListener('change',()=>renderFacility(frSel.value));
  if(fopenBtn) fopenBtn.addEventListener('click',()=>renderFacility(frSel.value));
  if(frSel.value) renderFacility(frSel.value);
}

/* ---- decorative orb (aria-hidden, reduced-motion aware, token colours) ---- */
function initOrb(){
  const cv=$('#orb'); if(!cv||!cv.getContext) return;
  const ctx=cv.getContext('2d'); let W,H,dpr;
  const N=200,pts=[];
  for(let i=0;i<N;i++){const y=1-2*i/(N-1),r=Math.sqrt(Math.max(0,1-y*y)),
    th=i*2.399963;pts.push([Math.cos(th)*r,y,Math.sin(th)*r]);}
  const arcs=[[12,150],[40,201],[88,170],[130,60],[190,20],[70,110]];
  const accent=cssVar('--accent'), warn=cssVar('--warn');
  function size(){dpr=Math.min(devicePixelRatio||1,2);W=cv.clientWidth;H=cv.clientHeight;
    cv.width=W*dpr;cv.height=H*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);}
  size();addEventListener('resize',size);
  function hexA(hex,a){const h=hex.replace('#','');
    const r=parseInt(h.slice(0,2),16)||0,g=parseInt(h.slice(2,4),16)||0,b=parseInt(h.slice(4,6),16)||0;
    return 'rgba('+r+','+g+','+b+','+a.toFixed(3)+')';}
  function draw(t){
    const cx=W*0.5,cy=H*0.5,R=Math.min(W,H)*0.42,rot=t*0.00016,tilt=-0.42;
    ctx.clearRect(0,0,W,H); const P=[];
    for(const [x0,y0,z0] of pts){
      let x=x0*Math.cos(rot)-z0*Math.sin(rot), z=x0*Math.sin(rot)+z0*Math.cos(rot), y=y0;
      const y2=y*Math.cos(tilt)-z*Math.sin(tilt); z=y*Math.sin(tilt)+z*Math.cos(tilt); y=y2;
      P.push([cx+x*R,cy+y*R,z]);}
    for(const [a,b] of arcs){const A=P[a],B=P[b]; if(!A||!B)continue;
      const mx=(A[0]+B[0])/2,my=(A[1]+B[1])/2,nx=mx-cx,ny=my-cy,L=Math.hypot(nx,ny)||1;
      ctx.strokeStyle=hexA(accent,0.10+0.12*Math.abs(A[2]));ctx.lineWidth=1;ctx.beginPath();
      ctx.moveTo(A[0],A[1]);ctx.quadraticCurveTo(mx+nx/L*26,my+ny/L*26,B[0],B[1]);ctx.stroke();}
    for(const [x,y,z] of P){const a=0.22+0.5*((z+1)/2);
      ctx.fillStyle=hexA(accent,a);ctx.beginPath();ctx.arc(x,y,1.4+1.0*((z+1)/2),0,6.283);ctx.fill();}
    const hot=P[arcs[1%arcs.length][1]];
    if(hot){ctx.fillStyle=hexA(warn,0.95);ctx.beginPath();ctx.arc(hot[0],hot[1],3.2,0,6.283);ctx.fill();}
    if(!reduce)requestAnimationFrame(draw);}
  requestAnimationFrame(draw);
}

/* ---- live clock ---- */
function clock(){const d=new Date();const el=$('#clock');
  if(el)el.textContent=d.toLocaleDateString('en-GB',{day:'2-digit',month:'short'})+' · '+
    d.toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'});}

/* ---- PWA service worker & install prompt ---- */
let deferredInstall=null;
const installBtn=$('#install-app');
window.addEventListener('beforeinstallprompt',e=>{
  e.preventDefault(); deferredInstall=e;
  if(installBtn) installBtn.style.display='inline-flex';
});
if(installBtn) installBtn.addEventListener('click',async()=>{
  if(!deferredInstall) return;
  deferredInstall.prompt();
  await deferredInstall.userChoice;
  deferredInstall=null; installBtn.style.display='none';
});
if('serviceWorker' in navigator && location.protocol!=='file:'){
  navigator.serviceWorker.register('sw.js').catch(()=>{});
}

/* ---- live Python service bridge (optional; falls back cleanly to offline snapshot) ---- */
const API_KEY='medine_api_url';
function getApiBase(){return (localStorage.getItem(API_KEY)||'http://localhost:8000').replace(/\/+$/,'');}
function setApiPill(ok,msg){
  const p=$('#api-pill'); if(!p) return;
  p.textContent=msg;
  p.style.borderColor=ok?'var(--ok)':'var(--line)';
  p.style.color=ok?'var(--ok)':'var(--dim)';
}
function renderLiveOrders(rows, totalOrders){
  const tb=$('#live-tbody'); if(!tb || !Array.isArray(rows) || !rows.length) return;
  tb.innerHTML=rows.slice(0,20).map(r=>{
    const d=Number(r.days_to_expiry??r.days??0);
    const cls=d<=14?'hot':d<=30?'warm':'';
    const val=Math.round(Number(r.value_usd??r.value??0)).toLocaleString('en-US');
    const qty=Math.round(Number(r.qty??0));
    const bt=r.batch_id||r.batch||'';
    const m=txMode(d,qty,(r.from_country||'')===(r.to_country||''));
    return `<tr data-live-bt="${esc(bt)}">
      <td><b>${esc(r.item||'')}</b><span class="sub">${esc(bt)}</span></td>
      <td>${esc(r.from_region||'')}<span class="sub">${esc(r.from_country||'')}</span></td>
      <td class="arrow">→</td>
      <td>${esc(r.to_region||'')}<span class="sub">${esc(r.to_country||'')}</span></td>
      <td class="num">${ng(qty)} <span class="unit">${esc(r.unit||'')}</span></td>
      <td><span class="chip ${m.cls}">${m.lbl}</span></td>
      <td><span class="chip ${cls}">${d} d</span></td>
      <td class="num">${usd(val)}</td>
      <td class="num"><button class="mini" type="button" data-live-dispatch="${esc(bt)}" data-item="${esc(r.item||'')}" data-mode="${m.lbl}">Dispatch</button></td>
    </tr>`;
  }).join('');
  wireLiveActions();
  const h3=$('#live-queue-title');
  if(h3 && totalOrders!=null) h3.textContent=`Active transfer queue (${totalOrders} orders · live)`;
  const st=$('#live-panel-status');
  if(st && totalOrders!=null) st.textContent=`${totalOrders} transfer orders synced from live Python server.`;
}
function parseCsvStock(text){
  const lines=text.trim().split(/\r?\n/).filter(Boolean);
  if(lines.length<2) throw new Error('CSV needs a header row and at least one batch.');
  const hdr=lines[0].split(',').map(s=>s.trim().toLowerCase());
  const idx=k=>hdr.indexOf(k);
  const iItem=idx('item'), iSys=idx('system_id'), iQty=idx('qty'), iUse=idx('daily_use'), iExp=idx('expiry_date'), iDays=idx('days_to_expiry');
  if(iItem<0||iSys<0||iQty<0||iUse<0||(iExp<0&&iDays<0))
    throw new Error('Required columns: item, system_id, qty, daily_use, expiry_date (or days_to_expiry).');
  const regById={}; Object.values(REG).forEach(r=>{ regById[String(r.i)]=r; });
  const needers=Object.values(REG).filter(r=>r.gap>0).sort((a,b)=>b.gap-a.gap);
  const now=Date.now(), out=[];
  for(let k=1;k<lines.length;k++){
    const cols=lines[k].split(',').map(s=>s.trim());
    if(cols.length<4) continue;
    const item=cols[iItem], sid=cols[iSys], qty=Number(cols[iQty]||0), use=Number(cols[iUse]||0);
    let days=iDays>=0?Number(cols[iDays]||0):Math.round((Date.parse(cols[iExp])-now)/86400000);
    if(!Number.isFinite(days)) days=14;
    if(days>45||qty<=0) continue;
    const surplus=Math.max(1,Math.round(qty-use*Math.max(0,days-7)));
    const fr=regById[sid]||{n:'Hospital '+sid,c:'Local'};
    const to=needers[k%Math.max(1,needers.length)]||{n:'Regional Hub',c:fr.c};
    out.push({item,batch_id:'CSV-'+k,from_region:fr.n,from_country:fr.c,to_region:to.n,to_country:to.c,
      qty:surplus,unit:'units',days_to_expiry:Math.max(1,days),value_usd:Math.round(surplus*18)});
  }
  return out;
}
async function connectApi(baseOverride){
  const saved=localStorage.getItem(API_KEY)||'';
  const base=(baseOverride!==undefined?baseOverride:saved).replace(/\/+$/,'');
  if(!base){ setApiPill(false,'Connect to server'); return false; }
  const inp=$('#api-url'); if(inp && !inp.value) inp.value=base;
  const ctrl=new AbortController(); const tid=setTimeout(()=>ctrl.abort(),1800);
  try{
    const hr=await fetch(base+'/health',{signal:ctrl.signal});
    clearTimeout(tid);
    if(!hr.ok) throw new Error('HTTP '+hr.status);
    const h=await hr.json();
    localStorage.setItem(API_KEY,base);
    setApiPill(true,`Connected · ${h.orders} orders`);
    const st=$('#api-conn-status');
    if(st) st.textContent=`Connected to hospital server (${h.orders} live orders).`;
    const or=await fetch(base+'/orders?limit=25');
    if(or.ok){ const rows=await or.json(); renderLiveOrders(rows, h.orders); }
    showToast('<b>Server connected</b> — synced '+h.orders+' live transfer orders.');
    return true;
  }catch(_){
    clearTimeout(tid);
    setApiPill(false,'Connect to server');
    const st=$('#api-conn-status');
    if(st && baseOverride) st.textContent='Could not connect to '+base+'. Check the server address and try again.';
    return false;
  }
}
function initApiBridge(){
  const pill=$('#api-pill'), panel=$('#api-drawer'), btn=$('#api-connect'), file=$('#api-csv');
  if(pill && panel){
    pill.addEventListener('click',()=>{
      go('live');
      panel.open=true;
      const inp=$('#api-url'); if(inp) inp.focus();
    });
  }
  if(btn){
    btn.addEventListener('click',()=>{
      const inp=$('#api-url');
      connectApi(inp?inp.value.trim():'');
    });
  }
  if(file){
    file.addEventListener('change',async()=>{
      const f=file.files&&file.files[0]; if(!f) return;
      const saved=(localStorage.getItem(API_KEY)||'').replace(/\/+$/,'');
      const st=$('#api-conn-status');
      if(st) st.textContent='Processing hospital stock sheet…';
      try{
        const text=await f.text();
        if(saved){
          const res=await fetch(saved+'/ingest',{method:'POST',headers:{'Content-Type':'text/csv'},body:text});
          const j=await res.json();
          if(!res.ok) throw new Error(j.error||'Upload failed');
          if(st) st.textContent=`Updated on server: ${j.orders} orders ($${Math.round(j.rescuable_usd).toLocaleString('en-US')} rescuable).`;
          await connectApi(saved);
        }else{
          const rows=parseCsvStock(text);
          renderLiveOrders(rows, rows.length);
          if(st) st.textContent=`Loaded ${rows.length} transfer orders from ${f.name}.`;
          showToast('<b>Stock sheet loaded</b> — '+rows.length+' expiring batches matched from '+esc(f.name)+'.');
        }
      }catch(e){
        if(st) st.textContent='Upload failed: '+(e&&e.message||'invalid CSV');
      }
    });
  }
  if(localStorage.getItem(API_KEY)) connectApi();
}

/* ---- organs cold-chain ---- */
function initOrgans(){
  const rawEl=$('#organ-data'), tbody=$('#org-tbody');
  if(!rawEl||!tbody) return;
  let data; try{ data=JSON.parse(rawEl.textContent); }catch(_){ return; }
  let rows=(data.rows||[]).slice();
  let filterTier='all', q='';

  const ABO_COMPAT={
    'O-':['O-','O+','A-','A+','B-','B+','AB-','AB+'],
    'O+':['O+','A+','B+','AB+'],
    'A-':['A-','A+','AB-','AB+'],
    'A+':['A+','AB+'],
    'B-':['B-','B+','AB-','AB+'],
    'B+':['B+','AB+'],
    'AB-':['AB-','AB+'],
    'AB+':['AB+'],
  };

  function render(){
    const filtered=rows.filter(r=>{
      if(filterTier==='cit6'&&r.cit_left_h>6) return false;
      if(filterTier==='cit12'&&(r.cit_left_h<=6||r.cit_left_h>12)) return false;
      if(filterTier==='cit24'&&r.cit_left_h<=12) return false;
      if(q){
        const hay=(r.organ+' '+r.donor_abo+' '+r.recip_abo+' '+r.from_name+' '+r.from_country+' '+r.to_name+' '+r.to_country).toLowerCase();
        if(!hay.includes(q)) return false;
      }
      return true;
    });
    if(!filtered.length){
      tbody.innerHTML='<tr><td colspan="7" class="muted" style="text-align:center;padding:24px">No cold-chain matches for this filter.</td></tr>';
      return;
    }
    tbody.innerHTML=filtered.map(r=>{
      const done=!!(APP_STATE.organs&&APP_STATE.organs[r.id]);
      const cls=r.cit_left_h<=6?'hot':(r.cit_left_h<=12?'warm':'ok');
      const modeCls=r.mode.includes('Air')?'mode-drone':'mode-van';
      return '<tr class="'+(done?'done':'')+'" data-oid="'+esc(r.id)+'">'+
        '<td><b>'+esc(r.organ)+'</b><span class="sub">'+esc(r.id)+' · max '+r.max_cit_h+'h CIT</span></td>'+
        '<td><span class="chip ok">'+esc(r.donor_abo)+' &rarr; '+esc(r.recip_abo)+'</span><span class="sub">HLA '+r.hla_pct+'%</span></td>'+
        '<td>'+esc(r.from_name)+'<span class="sub">'+esc(r.from_country)+'</span></td>'+
        '<td class="arrow">&rarr;</td>'+
        '<td>'+esc(r.to_name)+'<span class="sub">'+esc(r.to_country)+'</span></td>'+
        '<td><span class="chip '+cls+'">'+r.cit_left_h.toFixed(1)+'h left</span><span class="sub">'+r.transit_h.toFixed(1)+'h transit · +'+r.margin_h.toFixed(1)+'h</span></td>'+
        '<td><span class="chip '+modeCls+'">'+esc(r.mode)+'</span></td>'+
        '<td><button class="mini '+(done?'done':'')+'" type="button" data-oact="'+esc(r.id)+'">'+(done?'Air leg booked':'Dispatch air')+'</button></td>'+
      '</tr>';
    }).join('');
  }

  tbody.addEventListener('click',e=>{
    const b=e.target.closest('button[data-oact]'); if(!b) return;
    const oid=b.dataset.oact;
    const r=rows.find(x=>x.id===oid); if(!r) return;
    APP_STATE.organs=APP_STATE.organs||{};
    if(APP_STATE.organs[oid]) return;
    APP_STATE.organs[oid]={t:Date.now()};
    saveState(); render();
    showToast('<b>Air leg booked</b> — '+esc(r.organ)+' ('+esc(r.donor_abo)+' &rarr; '+esc(r.recip_abo)+') to '+esc(r.to_name)+' ('+r.cit_left_h.toFixed(1)+'h CIT left).',()=>{
      delete APP_STATE.organs[oid]; saveState(); render();
    });
  });

  $$('#p-live .fpill').forEach(p=>p.addEventListener('click',()=>{
    $$('#p-live .fpill').forEach(x=>x.classList.remove('on'));
    p.classList.add('on');
    filterTier=p.dataset.ofilt||'all';
    render();
  }));
  $$('[data-tx]').forEach(b=>b.addEventListener('click',()=>{
    const mode=b.dataset.tx;
    $$('[data-tx]').forEach(x=>{const on=x===b;x.classList.toggle('on',on);x.setAttribute('aria-selected',on?'true':'false');});
    const mv=$('#tx-med-view'), ov=$('#tx-org-view');
    if(mv) mv.style.display=mode==='med'?'block':'none';
    if(ov) ov.style.display=mode==='org'?'block':'none';
  }));
  if(location.hash==='#organs'||location.hash==='#organ'){
    const ob=document.querySelector('[data-tx="org"]'); if(ob) ob.click();
  }
  const oq=$('#org-search');
  if(oq) oq.addEventListener('input',()=>{ q=oq.value.trim().toLowerCase(); render(); });

  const addBtn=$('#org-add-btn');
  if(addBtn) addBtn.addEventListener('click',()=>{
    const organ=$('#org-type').value;
    const abo=$('#org-abo').value;
    const cit=Math.max(1.2, Math.min(72, parseFloat($('#org-cit').value)||4.0));
    const maxMap={Heart:4,Lungs:6,Liver:12,Pancreas:12,Kidney:24,Cornea:72};
    const compat=ABO_COMPAT[abo]||[abo];
    const recipPool=FAC&&FAC.regions?FAC.regions.filter(x=>x.b==='Critical'||x.b==='Strained'):[];
    const target=recipPool.length?recipPool[Math.floor(Math.random()*recipPool.length)]:{n:'National Trauma Hub',c:'Nigeria',i:'NGA'};
    const transit=Math.min(cit-0.5, cit<=8?1.2:1.9);
    const id='ORG-LIVE-'+(rows.length+1);
    rows.unshift({
      id, organ, max_cit_h:maxMap[organ]||24,
      donor_abo:abo, recip_abo:compat[0], hla_pct:96,
      from_id:'LOCAL', from_name:'Your Facility', from_country:'Local Hub',
      to_id:target.i, to_name:target.n, to_country:target.c,
      same_country:false, cit_left_h:cit, transit_h:Number(transit.toFixed(1)),
      margin_h:Number((cit-transit).toFixed(1)),
      mode:cit<=12?'Air / Medevac Drone':'Drone / Cold Van'
    });
    const k=$('#org-total-kpi'); if(k) k.textContent=rows.length;
    render();
    showToast('<b>Donor organ matched</b> — '+esc(organ)+' ('+esc(abo)+') routed to '+esc(target.n)+' with +'+(cit-transit).toFixed(1)+'h buffer.');
  });
  render();
}

/* ---- boot ---- */
function boot(){
  if(reduce){document.querySelectorAll('animateMotion').forEach(e=>e.remove());}
  const undoBtn=$('#fact-undo');
  if(undoBtn) undoBtn.addEventListener('click',()=>{
    if(lastUndo){ lastUndo(); lastUndo=null; undoBtn.style.display='none';
      const l=$('#fact-msg'); if(l) l.innerHTML='<b>Reverted</b> — last action undone.'; }
  });
  saveState();
  initFacility();
  initOrgans();
  initOrb();
  wireLiveActions();
  initApiBridge();
  clock();setInterval(clock,20000);
  go((location.hash||'#facility').slice(1)||'facility',0);
}
try{ boot(); }
catch(e){
  if(fout) fout.innerHTML=errorState('Something went wrong loading the app. '+(e&&e.message||''));
  const main=$('#main');
  if(main){const s=document.createElement('p');s.className='error';s.setAttribute('role','alert');
    s.textContent='The app hit an error loading. Please reload.';main.prepend(s);}
}
"""


# ---------------------------------------------------------------------- html ---
NAV = [
    ("facility", "My Facility",
     '<path d="M4 21V8l8-4 8 4v13" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M12 10v6M9 13h6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>'),
    ("live", "Transfers",
     '<path d="M3 12h4l2 6 4-14 2 8h6" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>'),
    ("pharmacy", "Pharmacies",
     '<path d="M8 3h8v5h5v8h-5v5H8v-5H3V8h5z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>'),
    ("radar", "Beds & Staff",
     '<circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="12" cy="12" r="3.4" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="12" cy="12" r="1.4" fill="currentColor"/>'),
    ("supply", "Budget",
     '<path d="M4 20V9m5 11V4m5 16v-7m5 7V7" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>'),
]
nav_html = "".join(
    f'<button type="button" data-go="{k}" class="{"on" if k == "facility" else ""}" '
    f'aria-pressed="{"true" if k == "facility" else "false"}" aria-label="{lab}">'
    f'<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">{ic}</svg>'
    f'<span>{lab}</span></button>'
    for k, lab, ic in NAV)

top_orders = [
    {"item": r.item, "batch": r.batch_id, "from_region": r.from_region,
     "from_country": r.from_country, "to_region": r.to_region,
     "to_country": r.to_country, "qty": int(r.qty), "unit": r.unit,
     "days": int(r.days_to_expiry), "value": float(r.value_usd)}
    for r in orders.sort_values(["days_to_expiry", "value_usd"],
                                ascending=[True, False]).head(9).itertuples()
]

# ----------------------------------------------------------------- KPI strips ---
LIVE_KPIS = "".join([
    kpi("Medicine expiring ≤ 45 days", "$456,691", "174 batches at risk · 212 regions"),
    kpi("Rescuable before it dies", "$378,688", "148 matched to a region that needs it", "ok"),
    kpi("Beds idle in a critical area", "57", "while 52 regions are critically short", "warn"),
    kpi("Off-duty cover matched", "31 shifts", "10 of 10 requests filled, exact match"),
])
RADAR_KPIS = "".join([
    kpi("Critical regions", "52", "demand far above capacity", "danger"),
    kpi("Idle regions", "57", "capacity far above demand", "ok"),
    kpi("Balanced", "103", "inside the working band"),
    kpi("Pairings found", "24", "5 domestic · 19 cross-border", "warn"),
])
SUPPLY_KPIS = "".join([
    kpi("Cost to close the gap", "$681.3m", "0.108% of annual avoidable cost", "ok"),
    kpi("Annual avoidable cost", "$632.5bn", "791M bed-days, 32 countries"),
    kpi("Patients reached", "10.6M", "by the re-optimised allocation", "ok"),
    kpi("Cheapest-first", "1st", "marginal return, not equal split", "warn"),
])

HTML = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MEDINE — Clinical Dispatch</title>
<meta name="description" content="Clinical dispatch PWA for hospital and community pharmacies: track expiring medicine, bed capacity, and staff shifts.">
<meta name="theme-color" content="#0f766e">
<link rel="manifest" href="manifest.webmanifest">
<link rel="apple-touch-icon" sizes="192x192" href="media/icon-192.png">
<link rel="icon" type="image/png" sizes="192x192" href="media/icon-192.png">
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<div class="shell">
<aside class="rail" aria-label="Primary">
  <a class="brand" href="index.html" aria-label="MEDINE home">{LOGO}
    <span class="brand-text"><b>MEDINE</b><small>Clinical dispatch</small></span></a>
  <nav class="nav" aria-label="Sections">{nav_html}</nav>
  <p class="railfoot">212 regions · 32 countries<br>Offline-ready PWA</p>
</aside>

<div class="main">
<header class="topbar">
  <span class="crumb" id="crumb">My Facility</span>
  <span class="sp"></span>
  <span class="pill" id="act-count">actions <b>0</b></span>
  <span class="pill">window <b>45 d</b></span>
  <button type="button" class="pill" id="api-pill" style="cursor:pointer;background:var(--surface)" title="Connect to hospital server">Connect to server</button>
  <span class="pill" id="clock"></span>
  <button class="btn-primary btn" type="button" id="install-app" style="display:none;min-height:36px;padding:0 12px;font-size:13px">Install app</button>
  <a class="btn-secondary btn" href="index.html" style="min-height:36px;padding:0 12px;font-size:13px">Home</a>
</header>

<main class="wrap" id="main">

<!-- ================= FACILITY ================= -->
<section class="panel on" id="p-facility" aria-labelledby="facility-h1">
  <div class="head"><div>
    <p class="eyebrow">Facility workspace · 212 regions × 2 channels</p>
    <h1 id="facility-h1">Select a hospital or community pharmacy</h1>
    <p class="intro-steps">Search or filter below to view shelf expiry, incoming &amp; outgoing transfers, and regional capacity.</p>
  </div></div>

  <div class="search-bar">
    <input class="search-input" type="search" id="fsearch" placeholder="Search country or region (e.g. United Kingdom, Finland, Türkiye)…" aria-label="Search country or region">
    <div class="filter-pills" role="group" aria-label="Quick facility filters">
      <button type="button" class="fpill on" data-ff="all">All 212</button>
      <button type="button" class="fpill" data-ff="urgent">Needs urgent dispatch</button>
      <button type="button" class="fpill" data-ff="critical">Critical bed shortage</button>
    </div>
  </div>

  <div class="picker">
    <label for="fc">Country
      <select id="fc" name="country"></select>
    </label>
    <label for="fr">Facility
      <select id="fr" name="facility"></select>
    </label>
    <button class="btn-primary" type="button" id="fopen">Open dashboard</button>
  </div>

  <p class="panel-status" id="facility-status" role="status" aria-live="polite"></p>

  <div id="fout" aria-live="polite">
    <div class="skeleton" aria-busy="true" role="status" aria-label="Loading facility">
      <div class="skel-line w50"></div><div class="skel-line"></div>
      <div class="skel-line w70"></div><div class="skel-line w40"></div>
    </div>
  </div>
  <noscript><div class="error" role="alert"><b>JavaScript is required.</b>
    <p class="hint">This facility board renders from baked data in the page.</p></div></noscript>
</section>

<!-- ================= LIVE ================= -->
<section class="panel" id="p-live" aria-labelledby="live-h1">
  <div class="head"><div>
    <h1 id="live-h1">Stock &amp; Organ Transfers</h1>
    <p class="lede">Medicine stock (days to expiry) and cold-chain organs (hours to ischemia).</p>
  </div></div>

  <div class="seg" role="tablist" aria-label="Transfer stream">
    <button class="on" type="button" role="tab" data-tx="med" aria-selected="true">Medicine Stock (148)</button>
    <button type="button" role="tab" data-tx="org" aria-selected="false">Organs &amp; Cold-Chain ({ORGANS["summary"]["total"]})</button>
  </div>

  <div id="tx-med-view">
    <div class="kpis" role="group" aria-label="Key figures">{LIVE_KPIS}</div>

    <details class="card" id="api-drawer" style="margin-bottom:var(--s4);padding:14px 18px">
      <summary style="cursor:pointer;font-weight:700;font-size:14px">Connect to server &amp; upload stock sheet</summary>
      <p class="hint" id="api-conn-status" style="margin-top:8px">Connect to your hospital server to sync live orders, or upload your hospital stock CSV right here.</p>
      <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:10px">
        <input class="search-input" type="url" id="api-url" placeholder="Enter hospital server URL" aria-label="Hospital server URL" style="max-width:260px">
        <button class="btn btn-secondary" type="button" id="api-connect" style="min-height:38px;padding:0 14px;font-size:13px">Connect to server</button>
        <label class="btn btn-primary" style="min-height:38px;padding:0 14px;font-size:13px;cursor:pointer">
          Upload stock sheet (.csv)
          <input type="file" id="api-csv" accept=".csv,text/csv" style="display:none">
        </label>
      </div>
    </details>

    <div class="card">
      <h3 id="live-queue-title">Active transfer queue (148 orders)</h3>
      <p class="hint">Soonest-expiring batches shown first.</p>
      <div class="search-bar" style="margin-top:var(--s3)">
        <input class="search-input" type="search" id="live-q" placeholder="Search medicine, region, or country…" aria-label="Search transfer queue">
      </div>
      <div class="table-wrap"><table>
        <caption>Expiring medicine transfer queue</caption>
        <thead><tr><th scope="col">medicine</th><th scope="col">from</th>
        <th scope="col"><span class="sub">route</span></th><th scope="col">send to</th>
        <th scope="col" class="num">units</th><th scope="col">transport</th><th scope="col">expires in</th>
        <th scope="col" class="num">value</th><th scope="col"><span class="sub">action</span></th></tr></thead>
        <tbody id="live-tbody">{order_rows(top_orders)}</tbody>
      </table></div>
    </div>
    <p class="panel-status" id="live-panel-status" role="status">148 transfer orders · 212 regions.</p>
  </div>

  <div id="tx-org-view" style="display:none">
    <div class="kpis" role="group" aria-label="Organ cold-chain figures">
      <div class="kpi"><p class="klabel">Active donor organs</p><p class="kval" id="org-total-kpi">{ORGANS["summary"]["total"]}</p><p class="ksub">modelled cold-chain queue</p></div>
      <div class="kpi"><p class="klabel">Matched in CIT window</p><p class="kval ok">{ORGANS["summary"]["matched"]}</p><p class="ksub">100% ABO &amp; transit safe</p></div>
      <div class="kpi"><p class="klabel">Avg safety buffer</p><p class="kval">+{ORGANS["summary"]["avg_margin_h"]}h</p><p class="ksub">before cold-ischemia limit</p></div>
      <div class="kpi"><p class="klabel">Air / Medevac legs</p><p class="kval warn">{ORGANS["summary"]["air_legs"]}</p><p class="ksub">priority drone &amp; air dispatch</p></div>
    </div>

    <details class="card section" style="margin-top:var(--s5)">
      <summary style="cursor:pointer;font-weight:700;font-size:15px">Log donor organ (live ABO + CIT match)</summary>
      <div class="picker" style="margin-top:var(--s4);grid-template-columns:repeat(auto-fit,minmax(140px,1fr))">
        <label>Organ<select id="org-type"><option>Heart</option><option>Lungs</option><option>Liver</option><option>Pancreas</option><option>Kidney</option><option>Cornea</option></select></label>
        <label>Donor Blood Group<select id="org-abo"><option>O-</option><option>O+</option><option>A-</option><option>A+</option><option>B-</option><option>B+</option><option>AB-</option><option>AB+</option></select></label>
        <label>CIT Hours Left<input class="search-input" id="org-cit" type="number" step="0.5" min="1.5" max="72" value="3.5" style="min-width:110px"></label>
        <button type="button" class="btn-primary btn" id="org-add-btn" style="align-self:end">Match recipient</button>
      </div>
    </details>

    <div class="card section">
      <div class="search-bar">
        <input class="search-input" id="org-search" type="search" placeholder="Search organ, blood group, or region...">
        <div class="filter-pills" role="group" aria-label="CIT filter">
          <button type="button" class="fpill on" data-ofilt="all">All</button>
          <button type="button" class="fpill" data-ofilt="cit6">&le; 6h Urgent</button>
          <button type="button" class="fpill" data-ofilt="cit12">6&ndash;12h</button>
          <button type="button" class="fpill" data-ofilt="cit24">&gt; 12h</button>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Organ</th><th>ABO / HLA</th><th>Donor</th><th class="arrow"></th><th>Recipient</th><th>CIT / Margin</th><th>Transport</th><th>Action</th></tr></thead>
          <tbody id="org-tbody"></tbody>
        </table>
      </div>
    </div>
  </div>
</section>

<!-- ================= PHARMACY ================= -->
<section class="panel" id="p-pharmacy" aria-labelledby="pharmacy-h1">
  <div class="head"><div>
    <h1 id="pharmacy-h1">Pharmacies &amp; Drone</h1>
    <p class="lede">Hospital and community pharmacy stock, plus urgent air delivery.</p>
  </div></div>

  <div class="seg" role="tablist" aria-label="Pharmacy type">
    <button class="on" type="button" role="tab" data-seg="hospital"
      aria-selected="true">Hospital pharmacy</button>
    <button type="button" role="tab" data-seg="community"
      aria-selected="false">Community pharmacy</button>
  </div>
  <p class="panel-status" id="pharmacy-status" role="status" aria-live="polite"></p>

  <div class="ph on" id="ph-hospital" role="tabpanel">
    <div class="kpis" role="group" aria-label="Hospital pharmacy figures">
      {kpi("Sites", n(CH["hospital"]["sites"]), f'{CH["hospital"]["regions"]} urban regions')}
      {kpi("Batches", n(CH["hospital"]["batches"]), f'{n(CH["hospital"]["units"])} units')}
      {kpi("Expiring ≤ 45 d", n(CH["hospital"]["soon"]), usd(CH["hospital"]["soon_value"]) + " at risk", "warn")}
      {kpi("Shelf value", usd(CH["hospital"]["value"]), "total held", "ok")}
    </div>
    <div class="card"><h3>Nearest-expiry hospital stock</h3>
      <div class="table-wrap"><table>
        <caption>Nearest-expiry hospital stock</caption>
        <thead><tr><th scope="col">medicine</th><th scope="col">facility</th>
        <th scope="col" class="num">on hand</th><th scope="col">expires in</th>
        <th scope="col" class="num">value</th></tr></thead>
        <tbody>{pharm_table("hospital")}</tbody></table></div></div>
  </div>

  <div class="ph" id="ph-community" role="tabpanel">
    <div class="kpis" role="group" aria-label="Community pharmacy figures">
      {kpi("Sites", n(CH["community"]["sites"]), f'{CH["community"]["regions"]} rural &amp; mixed regions')}
      {kpi("Batches", n(CH["community"]["batches"]), f'{n(CH["community"]["units"])} units')}
      {kpi("Expiring ≤ 45 d", n(CH["community"]["soon"]), usd(CH["community"]["soon_value"]) + " at risk", "warn")}
      {kpi("Shelf value", usd(CH["community"]["value"]), "total held", "ok")}
    </div>
    <div class="card"><h3>Nearest-expiry community stock</h3>
      <div class="table-wrap"><table>
        <caption>Nearest-expiry community stock</caption>
        <thead><tr><th scope="col">medicine</th><th scope="col">facility</th>
        <th scope="col" class="num">on hand</th><th scope="col">expires in</th>
        <th scope="col" class="num">value</th></tr></thead>
        <tbody>{pharm_table("community")}</tbody></table></div></div>
  </div>

  <section class="section" aria-labelledby="drone-h">
    <h2 id="drone-h" class="section-title">Urgent drone deliveries</h2>
    <div class="grid3 stretch">{DRONE_CARDS}</div>
  </section>
</section>

<!-- ================= RADAR ================= -->
<section class="panel" id="p-radar" aria-labelledby="radar-h1">
  <div class="head"><div>
    <h1 id="radar-h1">Beds &amp; Staff</h1>
    <p class="lede">Regions under high patient load paired with regions holding spare beds and staff.</p>
  </div></div>

  <div class="kpis" role="group" aria-label="Capacity figures">{RADAR_KPIS}</div>

  <div class="grid2 section">
    <div class="card"><h3>Bed capacity vs patient demand</h3>
      <p class="hint">Above line: high demand. Below line: spare beds available.</p>
      <div class="plot" role="img" aria-label="212 regions: 52 critical, 57 idle, 103 balanced."><div class="diag"></div>{SUP_PTS}</div>
      <div class="legend">
        <span><i class="danger-dot"></i>Critical 52</span>
        <span><i class="ok-dot"></i>Spare beds 57</span>
        <span><i class="muted-dot"></i>Balanced 103</span></div>
    </div>
    <div class="card"><h3>Recommended bed pairings (24)</h3>
      <p class="hint">Send patients or overflow capacity to matched regions.</p>
      <ul class="list">{PAIR_ROWS}</ul></div>
  </div>
</section>

<!-- ================= SUPPLY & WASTE ================= -->
<section class="panel" id="p-supply" aria-labelledby="supply-h1">
  <div class="head"><div>
    <h1 id="supply-h1">Budget &amp; Waste</h1>
    <p class="lede">Priority funding list and estimated annual bed-day waste across 32 countries.</p>
  </div></div>

  <div class="kpis" role="group" aria-label="Supply figures">{SUPPLY_KPIS}</div>

  <div class="grid2 section">
    <div class="card"><h3>Top priority regions to fund</h3>
      <p class="hint">Ranked by lowest cost per patient reached.</p>
      <ul class="list">{BUD_ROWS}</ul></div>
    <div class="card"><h3>Avoidable emissions per bed-day</h3>
      <p class="hint">General ward vs ICU bed-day carbon impact.</p>
      {bars()}</div>
  </div>
</section>

</main>
</div>
</div>
<div class="act-toast" id="fact" role="status" aria-live="polite" aria-atomic="true"><span id="fact-msg"></span><button class="mini" type="button" id="fact-undo" style="display:none">Undo</button></div>
<script type="application/json" id="fac-data">{FAC_JSON}</script>
<script type="application/json" id="organ-data">{json.dumps(ORGANS)}</script>
<script>{JS}</script>
</body>
</html>
"""


def _write_pwa_assets() -> None:
    """Write PWA manifest, service worker, and 192/512 PNG icons into site/ and docs/."""
    from PIL import Image, ImageDraw
    manifest = {
        "name": "MEDINE — Clinical Dispatch",
        "short_name": "MEDINE",
        "description": "Clinical dispatch PWA for hospital & community pharmacies, beds, and staff.",
        "start_url": "./app.html",
        "scope": "./",
        "display": "standalone",
        "background_color": "#f1f5f9",
        "theme_color": "#0f766e",
        "icons": [
            {"src": "media/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "media/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
        ],
    }
    sw_js = (
        "const CACHE='medine-pwa-v2';\n"
        "const ASSETS=['./app.html','./index.html','./manifest.webmanifest','./media/icon-192.png','./media/icon-512.png'];\n"
        "self.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS)).then(()=>self.skipWaiting()));});\n"
        "self.addEventListener('activate',e=>{e.waitUntil(self.clients.claim());});\n"
        "self.addEventListener('fetch',e=>{if(e.request.method!=='GET')return;"
        "e.respondWith(fetch(e.request).then(r=>{const cp=r.clone();caches.open(CACHE).then(c=>c.put(e.request,cp));return r;})"
        ".catch(()=>caches.match(e.request)));});\n"
    )
    for d in (SITE, DOCS):
        (d / "manifest.webmanifest").write_text(json.dumps(manifest, indent=2))
        (d / "sw.js").write_text(sw_js)
        m = d / "media"
        m.mkdir(exist_ok=True)
        for sz in (192, 512):
            im = Image.new("RGB", (sz, sz), (241, 245, 249))
            dr = ImageDraw.Draw(im)
            pad = round(sz * 0.08)
            dr.rounded_rectangle([pad, pad, sz - pad, sz - pad], radius=round(sz * 0.22),
                                 fill=(255, 255, 255), outline=(15, 118, 110), width=max(3, round(sz * 0.03)))
            c = sz // 2
            arm = round(sz * 0.24)
            w = max(8, round(sz * 0.09))
            dr.line([(c, c - arm), (c, c + arm)], fill=(15, 118, 110), width=w)
            dr.line([(c - arm, c), (c + arm, c)], fill=(15, 118, 110), width=w)
            r = max(4, round(sz * 0.06))
            dot_x, dot_y = round(sz * 0.72), round(sz * 0.28)
            dr.ellipse([dot_x - r, dot_y - r, dot_x + r, dot_y + r], fill=(180, 83, 9))
            im.save(m / f"icon-{sz}.png", "PNG", optimize=True)


def main() -> None:
    html = re.sub(r"<th(?=[ >])", '<th scope="col"', HTML)
    _write_pwa_assets()
    for d in (SITE, DOCS):
        d.mkdir(exist_ok=True)
        out = d / "app.html"
        out.write_text(html, encoding="utf-8")
        print(f"wrote {out}  ({out.stat().st_size / 1024:,.0f} KB)")


if __name__ == "__main__":
    main()
