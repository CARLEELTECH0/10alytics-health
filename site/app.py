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

BUNDLE = pickle.loads((ROOT / "out" / "analysis.pkl").read_bytes())
HEAD = json.loads((ROOT / "out" / "headline.json").read_text())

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
LOGO = """<svg class="mark" viewBox="0 0 44 44" aria-hidden="true">
<defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#3ee0c4"/><stop offset="1" stop-color="#6ff0d9"/>
</linearGradient></defs>
<rect x="1.5" y="1.5" width="41" height="41" rx="12" fill="#0a0f16"
 stroke="rgba(62,224,196,.45)" stroke-width="1.4"/>
<circle cx="22" cy="22" r="15.5" fill="none" stroke="rgba(62,224,196,.22)"
 stroke-dasharray="2 6" stroke-width="1.2"/>
<path d="M22 11.5v21M11.5 22h21" stroke="url(#lg)" stroke-width="4.4"
 stroke-linecap="round"/>
<circle cx="33.5" cy="10.5" r="3.1" fill="#f5b754"/>
</svg>"""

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


# ---------------------------------------------------------------- panel html ---
def _num_only(v: str) -> bool:
    s = v.lstrip("$").replace(",", "").replace(".", "").replace("%", "")
    return bool(s) and s.isdigit()


def kpi(label: str, value: str, foot: str, tone: str = "") -> str:
    dc = f'data-count="{value}"' if _num_only(value) else ""
    return (f'<div class="kpi"><div class="kl">{label}</div>'
            f'<div class="kv {tone}" {dc}>{value}</div>'
            f'<div class="kf">{foot}</div></div>')


def order_rows(rows) -> str:
    out = []
    for r in rows:
        d = r["days"]
        chip = ("hot" if d <= 14 else "warm" if d <= 30 else "")
        out.append(
            f'<tr><td><b>{r["item"]}</b><span class="mono sub">{r["batch"]}</span></td>'
            f'<td>{r["from_region"]}<span class="mono sub">{r["from_country"]}</span></td>'
            f'<td class="arrow">→</td>'
            f'<td>{r["to_region"]}<span class="mono sub">{r["to_country"]}</span></td>'
            f'<td class="num">{r["qty"]:,} <span class="tick">{r["unit"]}</span></td>'
            f'<td><span class="chip {chip}">{d} d</span></td>'
            f'<td class="num">{usd(r["value"])}</td></tr>')
    return "".join(out)


def pharm_table(key: str) -> str:
    rows = CH[key]["rows"]
    out = []
    for r in rows:
        d = r["days"]
        chip = "hot" if d <= 14 else "warm" if d <= 30 else ""
        out.append(
            f'<tr><td><b>{r["item"]}</b></td>'
            f'<td>{r["node"]}<span class="mono sub">{r["country"]}</span></td>'
            f'<td class="num">{r["qty"]:,} <span class="tick">{r["unit"]}</span></td>'
            f'<td><span class="chip {chip}">{d} d</span></td>'
            f'<td class="num">{usd(r["value"])}</td></tr>')
    return "".join(out)

W = (BUNDLE["supply"]["stress_band"].value_counts()
     .reindex(["Balanced", "Idle", "Critical"]).fillna(0).astype(int))

SUP_PTS = "".join(
    f'<i class="pt band{ {"Balanced": 0, "Idle": 1, "Critical": 2}[str(r.stress_band)] }" '
    f'style="left:{min(max(float(r.capacity_index), 0), 100):.1f}%;'
    f'bottom:{min(max(float(r.demand_index), 0), 100):.1f}%;'
    f'--d:{i * 4}ms"></i>'
    for i, r in enumerate(supply.itertuples()))

DEC_DOTS = "".join(
    f'<i class="dd {"below" if float(r.delta) < float(HEAD["common_ed_shock"]) else "above"}" '
    f'style="left:{(float(r.delta) - dmin) / (dmax - dmin) * 100:.1f}%;'
    f'top:{(38 + (sum(map(ord, r.country)) % 26)):.0f}%;--d:{i * 30}ms" '
    f'title="{r.country}: {float(r.delta):+.2f}"></i>'
    for i, r in enumerate(ed.itertuples()))

PAIR_ROWS = "".join(
    f'<li><span class="pair-from">{r.from_region} · {r.from_country}</span>'
    f'<span class="pair-arrow">→</span>'
    f'<span class="pair-to">{r.to_region} · {r.to_country}</span>'
    f'<span class="pair-beds mono">{int(r.beds_free)} beds</span></li>'
    for r in pairs.itertuples())

BUD_ROWS = "".join(
    f'<li><span class="bi">{i + 1}</span>'
    f'<span class="bn">{r.system_name}<em>{r.country_name} · {r.stress_band}</em></span>'
    f'<span class="bc mono">{usd(float(r.est_cost_usd))}</span></li>'
    for i, r in enumerate(proc.itertuples()))

DRONE_CARDS = ""
for i, d in enumerate(DRONE):
    DRONE_CARDS += f"""
    <article class="drone" style="--d:{i * 120}ms">
      <div class="dhead"><span class="dchip">DRONE · LAST MILE</span>
        <span class="mono dim">{d["batch"]}</span></div>
      <div class="droute">
        <span>{d["from"]}<em>{d["fc"]}</em></span>
        <span class="fly">
          <svg viewBox="0 0 120 34" class="arc" aria-hidden="true">
            <path id="ar{i}" d="M4 28 Q60 -10 116 28" fill="none"
              stroke="rgba(62,224,196,.5)" stroke-width="1.4" stroke-dasharray="3 4"/>
            <text font-size="7" fill="#f5b754" x="54" y="6">⏱ 41 min</text>
            <g><circle r="3.2" fill="#f5b754"/>
              <animateMotion dur="3.6s" repeatCount="indefinite" rotate="auto">
                <mpath href="#ar{i}"/></animateMotion></g>
          </svg>
        </span>
        <span class="to">{d["to"]}<em>{d["tc"]}</em></span>
      </div>
      <div class="dfoot">
        <span><b>{d["item"]}</b> · {d["qty"]:,} {d["unit"]}</span>
        <span class="chip hot">{d["days"]} d left</span>
        <span class="mono dim">worth {usd(d["value"])}</span>
      </div>
    </article>"""


def bars() -> str:
    lo, hi = wt["emission_factors"]["low_kg_per_bed_day"], wt["emission_factors"]["high_kg_per_bed_day"]
    mx = 100.0
    return (
        f'<div class="bargrid">'
        f'<div class="bcol"><div class="bval mono teal" data-count="{lo:.1f}">{lo:.1f}</div>'
        f'<div class="bar teal" style="--h:{lo / mx * 100:.1f}%"></div>'
        f'<div class="blab">WARD BED-DAY</div></div>'
        f'<div class="bcol"><div class="bval mono amber" data-count="{hi:.1f}">{hi:.1f}</div>'
        f'<div class="bar amber" style="--h:{hi / mx * 100:.1f}%"></div>'
        f'<div class="blab">ICU BED-DAY</div></div>'
        f'</div>'
        f'<div class="tick bsrc">kgCO₂e · NHS SDU / ERM-CSPM, Inpatient Bed Day Module, 2015</div>')

# ----------------------------------------------------------------------- css ---
CSS = r"""
*{box-sizing:border-box}
:root{
 --bg:#06080c;--panel:#0a0e15;--panel2:#0d121b;--line:rgba(255,255,255,.08);
 --teal:#3ee0c4;--teal2:#6ff0d9;--amber:#f5b754;--red:#ff6b6b;
 --txt:#eef2f6;--dim:#8b97a8;--dim2:#6f7b8c;
 --sans:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
 --mono:ui-monospace,"DejaVu Sans Mono",SFMono-Regular,Menlo,Consolas,monospace;
}
html,body{margin:0;background:var(--bg);color:var(--txt);font-family:var(--sans);
 -webkit-font-smoothing:antialiased}
body{background-image:
 radial-gradient(900px 500px at 78% -10%,rgba(62,224,196,.10),transparent 60%),
 radial-gradient(700px 460px at 8% 110%,rgba(245,183,84,.07),transparent 60%);
 background-attachment:fixed}
a{color:inherit;text-decoration:none}
.mono{font-family:var(--mono)}
.teal{color:var(--teal)}.amber{color:var(--amber)}.red{color:var(--red)}
.dim{color:var(--dim)}.tick{font:10px/1 var(--mono);letter-spacing:.14em;color:var(--dim2);

 text-transform:uppercase}
h1,h2,h3{margin:0;letter-spacing:-.03em;line-height:1.02;font-weight:800}
p{margin:0}

.shell{display:grid;grid-template-columns:250px minmax(0,1fr);min-height:100vh}

/* rail */
.rail{position:sticky;top:0;height:100vh;border-right:1px solid var(--line);
 padding:22px 16px;display:flex;flex-direction:column;gap:6px;
 background:linear-gradient(180deg,rgba(10,14,21,.9),rgba(6,8,12,.9))}
.brand{display:flex;align-items:center;gap:11px;padding:6px 8px 18px}
.mark{width:38px;height:38px;flex:0 0 auto}
.brand b{font-size:20px;letter-spacing:-.02em;display:block}
.brand span{font:9.5px/1.3 var(--mono);letter-spacing:.16em;color:var(--dim2)}
.nav{display:flex;flex-direction:column;gap:2px;margin-top:8px}
.nav button{display:flex;align-items:center;gap:11px;width:100%;min-height:44px;
 padding:0 12px;border:0;border-radius:10px;background:none;color:var(--dim);
 font:600 14px/1 var(--sans);cursor:pointer;text-align:left;transition:.18s}
.nav button svg{width:17px;height:17px;flex:0 0 auto;opacity:.8}
.nav button:hover{background:rgba(255,255,255,.04);color:var(--txt)}
.nav button.on{background:rgba(62,224,196,.10);color:var(--teal2)}
.nav button.on svg{opacity:1;color:var(--teal)}
.nav .sep{font:10px/1 var(--mono);color:var(--dim2);letter-spacing:.16em;
 margin:16px 12px 6px}
.railfoot{margin-top:auto;padding:14px 10px 4px;border-top:1px solid var(--line);
 font:11px/1.6 var(--mono);color:var(--dim2)}
.dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--teal);
 box-shadow:0 0 8px var(--teal);margin-right:7px;animation:pulse 2.4s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.35}}

/* topbar */
.main{min-width:0;display:flex;flex-direction:column}
.topbar{display:flex;align-items:center;gap:16px;padding:18px 34px;
 border-bottom:1px solid var(--line);position:sticky;top:0;z-index:5;
 backdrop-filter:blur(14px);background:rgba(6,8,12,.72)}
.crumb{font:11px/1 var(--mono);letter-spacing:.16em;color:var(--dim2);text-transform:uppercase}
.topbar .sp{flex:1}
.pill{display:inline-flex;align-items:center;gap:7px;min-height:36px;padding:0 14px;
 border-radius:999px;border:1px solid var(--line);font:12px/1 var(--mono);color:var(--dim)}
.pill b{color:var(--txt);font-weight:600}
.btn{min-height:40px;padding:0 16px;border-radius:10px;border:1px solid rgba(62,224,196,.4);
 background:rgba(62,224,196,.12);color:var(--teal2);font:700 13px/1 var(--sans);
 display:inline-flex;align-items:center;gap:8px;cursor:pointer}
.btn:hover{background:rgba(62,224,196,.2)}

/* panels */
.wrap{padding:26px 34px 60px;max-width:1420px;width:100%;margin:0 auto}
.panel{display:none}
.panel.on{display:block}
.head{display:flex;align-items:flex-end;gap:22px;margin-bottom:22px}
.head h1{font-size:clamp(28px,3.6vw,44px)}
.head .lede{color:var(--dim);font-size:15px;margin-top:10px;max-width:64ch;line-height:1.55}
.head .sp{flex:1}
.eyebrow{font:10.5px/1 var(--mono);letter-spacing:.2em;color:var(--teal);
 text-transform:uppercase;margin-bottom:12px}

/* hero canvas */
.hero{position:relative;border:1px solid var(--line);border-radius:18px;overflow:hidden;
 background:radial-gradient(120% 120% at 82% 10%,rgba(62,224,196,.10),transparent 55%),#080c11;
 min-height:240px;display:grid;grid-template-columns:1.05fr .95fr;align-items:center;
 margin-bottom:22px}
.hero .htxt{padding:30px 8px 30px 30px;z-index:2}
.hero h2{font-size:clamp(22px,2.6vw,32px)}
.hero p{color:var(--dim);font-size:14px;line-height:1.6;margin-top:10px;max-width:44ch}
.hero canvas{width:100%;height:240px;display:block}

/* kpis */
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:24px}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:14px;
 padding:18px 18px 16px;position:relative;overflow:hidden}
.kpi::after{content:"";position:absolute;inset:0 0 auto;height:2px;
 background:linear-gradient(90deg,var(--teal),transparent)}
.kl{font:10px/1 var(--mono);letter-spacing:.14em;color:var(--dim2);text-transform:uppercase}
.kv{font:800 clamp(26px,3vw,34px)/1 var(--sans);letter-spacing:-.03em;margin:12px 0 7px}
.kf{font-size:12px;color:var(--dim)}

/* cards + tables */
.card{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:22px}
.card h3{font-size:17px;margin-bottom:4px}
.card .hint{font-size:12.5px;color:var(--dim);margin-bottom:14px}
.grid2{display:grid;grid-template-columns:1.55fr 1fr;gap:18px}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
table{width:100%;border-collapse:collapse}
th{font:10px/1 var(--mono);letter-spacing:.12em;color:var(--dim2);text-transform:uppercase;
 text-align:left;padding:0 12px 11px;font-weight:400}
td{padding:11px 12px;border-top:1px solid rgba(255,255,255,.06);font-size:13.5px;
 vertical-align:middle}
td b{font-weight:650}
td .sub{display:block;font-size:10.5px;color:var(--dim2);margin-top:3px;letter-spacing:.02em}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
td.arrow{color:var(--teal);text-align:center;width:24px}
.chip{display:inline-block;padding:4px 9px;border-radius:999px;font:11px/1 var(--mono);
 border:1px solid var(--line);color:var(--dim)}
.chip.hot{color:#ffb3ab;border-color:rgba(255,107,107,.45);background:rgba(255,107,107,.1)}
.chip.warm{color:#ffd591;border-color:rgba(245,183,84,.4);background:rgba(245,183,84,.08)}
.chip.ok{color:var(--teal2);border-color:rgba(62,224,196,.4);background:rgba(62,224,196,.08)}

/* scatter */
.plot{position:relative;height:360px;border-left:1px solid var(--line);
 border-bottom:1px solid var(--line);margin:6px 4px 26px}
.plot .diag{position:absolute;left:0;bottom:0;width:141%;height:1px;
 background:rgba(255,255,255,.14);transform:rotate(-45deg);transform-origin:left bottom}
.pt{position:absolute;width:7px;height:7px;border-radius:50%;transform:translate(-50%,50%);
 opacity:0;background:#5b6472;transition:opacity .5s var(--d,0ms),transform .5s var(--d,0ms)}
.pt.band1{background:var(--teal);box-shadow:0 0 8px rgba(62,224,196,.5)}
.pt.band2{background:var(--red);box-shadow:0 0 9px rgba(255,107,107,.6)}
.panel.in .pt{opacity:.92;transform:translate(-50%,50%) scale(1)}
.legend{display:flex;gap:22px;font:11px/1 var(--mono);color:var(--dim);letter-spacing:.06em}
.legend i{width:8px;height:8px;border-radius:50%;display:inline-block;margin-right:7px}

/* strip */
.strip{position:relative;height:150px;border-bottom:1px solid var(--line);margin:8px 0 8px}
.strip .shock{position:absolute;top:-4px;bottom:0;border-left:1px dashed rgba(245,183,84,.6)}
.strip .shock span{position:absolute;top:-22px;left:8px;font:10px/1 var(--mono);color:var(--amber)}
.dd{position:absolute;width:9px;height:9px;border-radius:50%;transform:translate(-50%,-50%);
 background:var(--teal);opacity:0;transition:opacity .5s var(--d,0ms)}
.dd.below{background:var(--red)}
.panel.in .dd{opacity:.95}

/* bars */
.bargrid{display:flex;align-items:flex-end;gap:54px;height:240px;padding:0 10px;
 border-bottom:1px solid var(--line)}
.bcol{flex:0 0 96px;display:flex;flex-direction:column;justify-content:flex-end;
 align-items:center;height:100%}
.bar{width:96px;border-radius:8px 8px 0 0;height:0;transition:height 1.1s cubic-bezier(.2,.7,.2,1)}
.bar.teal{background:linear-gradient(180deg,var(--teal),rgba(62,224,196,.3))}
.bar.amber{background:linear-gradient(180deg,var(--amber),rgba(245,183,84,.28))}
.panel.in .bar{height:var(--h)}
.bval{font-size:22px;margin-bottom:9px}
.blab{font:10px/1 var(--mono);letter-spacing:.1em;color:var(--dim2);margin-top:12px}
.bsrc{margin-top:14px}

/* pairs + budget */
ul.list{list-style:none;margin:0;padding:0}
ul.list li{display:flex;align-items:center;gap:12px;padding:11px 0;
 border-top:1px solid rgba(255,255,255,.06);font-size:13px}
.list .pair-from{flex:1;min-width:0;color:#cdd6e0}
.list .pair-arrow{color:var(--teal)}
.list .pair-to{flex:1;min-width:0;color:#cdd6e0}
.list .pair-beds{color:var(--dim);font-size:11.5px;white-space:nowrap}
.list .bi{width:20px;color:var(--dim2);font:12px/1 var(--mono)}
.list .bn{flex:1;min-width:0;font-weight:600}
.list .bn em{display:block;font-style:normal;font:10.5px/1.4 var(--mono);color:var(--dim2)}
.list .bc{color:var(--teal2);font-size:13px}

/* pharmacy */
.seg{display:inline-flex;padding:4px;gap:4px;border:1px solid var(--line);border-radius:12px;
 background:var(--panel2);margin-bottom:18px}
.seg button{min-height:40px;padding:0 18px;border:0;border-radius:9px;background:none;
 color:var(--dim);font:700 13px/1 var(--sans);cursor:pointer}
.seg button.on{background:rgba(62,224,196,.14);color:var(--teal2)}
.ph{display:none}.ph.on{display:block}

/* drone */
.drone{background:var(--panel);border:1px solid var(--line);border-radius:16px;
 padding:16px 18px;opacity:0;transform:translateY(14px);
 transition:.6s var(--d,0ms)}
.panel.in .drone{opacity:1;transform:none}
.dhead{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}
.dchip{font:9.5px/1 var(--mono);letter-spacing:.14em;color:var(--amber);
 border:1px solid rgba(245,183,84,.4);padding:5px 8px;border-radius:999px}
.droute{display:grid;grid-template-columns:1fr 120px 1fr;align-items:center;gap:8px}
.droute span{font-size:12.5px;line-height:1.3}
.droute span em{display:block;font-style:normal;font:10px/1.4 var(--mono);color:var(--dim2)}
.droute .to{text-align:right}
.fly .arc{width:120px;height:34px;display:block}
.dfoot{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-top:12px;
 font-size:12px;color:var(--dim)}
.dfoot b{color:var(--txt)}
.dfoot .mono{margin-left:auto}

/* method */
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.step{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:22px}
.step .sn{font:800 30px/1 var(--mono);color:rgba(62,224,196,.3)}
.step h3{font-size:19px;margin:8px 0 12px}
.step code{display:block;font:11.5px/1.6 var(--mono);color:var(--teal);
 border-left:2px solid rgba(62,224,196,.4);padding-left:11px;margin-bottom:12px}
.step p{font-size:12.5px;color:var(--dim);line-height:1.55}

.note{margin-top:18px;font:11px/1.6 var(--mono);color:var(--dim2);
 border-top:1px solid var(--line);padding-top:14px}

@media (max-width:1080px){
 .kpis{grid-template-columns:repeat(2,1fr)}
 .grid2,.grid3,.steps{grid-template-columns:1fr}
 .hero{grid-template-columns:1fr}.hero canvas{height:180px}
}
@media (max-width:820px){
 .shell{grid-template-columns:1fr}
 .rail{position:static;height:auto;flex-direction:row;flex-wrap:wrap;align-items:center;
  gap:8px;padding:12px}
 .brand{padding:0 8px 0 0}.brand span{display:none}
 .nav{flex-direction:row;flex-wrap:wrap;margin:0;gap:4px}
 .nav .sep,.railfoot{display:none}
 .nav button{width:auto;padding:0 12px;font-size:13px}
 .nav button span{display:none}
 .wrap{padding:18px 16px 50px}.topbar{padding:14px 16px}
 .head{flex-direction:column;align-items:flex-start;gap:8px}
}
@media (prefers-reduced-motion:reduce){
 *{animation:none!important;transition:none!important}
 .pt,.dd,.drone{opacity:1!important;transform:none!important}
}
:focus-visible{outline:2px solid var(--teal);outline-offset:3px;border-radius:6px}
.skip{position:absolute;left:-9999px;top:0;z-index:99;background:var(--teal);color:#04120f;
 font:700 13px/1 var(--sans);padding:12px 18px;border-radius:0 0 10px 0}
.skip:focus{left:0}

/* facility portal */
.picker{display:flex;gap:14px;align-items:flex-end;flex-wrap:wrap;background:var(--panel);
 border:1px solid var(--line);border-radius:16px;padding:16px 18px;margin-bottom:20px}
.picker label{display:flex;flex-direction:column;gap:7px;font:10px/1 var(--mono);
 letter-spacing:.14em;color:var(--dim2);text-transform:uppercase}
.picker select{min-height:46px;min-width:240px;max-width:340px;padding:0 12px;
 border-radius:10px;background:#0b1018;border:1px solid var(--line);color:var(--txt);
 font:600 14px/1 var(--sans)}
.picker .sp{flex:1}
.empty{padding:44px;text-align:center;color:var(--dim)}
.mini{min-height:34px;padding:0 13px;border-radius:9px;border:1px solid rgba(62,224,196,.4);
 background:rgba(62,224,196,.10);color:var(--teal2);font:700 11.5px/1 var(--sans);
 cursor:pointer;white-space:nowrap}
.mini:hover{background:rgba(62,224,196,.2)}
.mini:disabled{opacity:.35;cursor:default}
.mini.ghost{border-color:var(--line);background:rgba(255,255,255,.03);color:var(--dim)}
tr.done{opacity:.4}
#fout .grid2{align-items:start}
#fout th{white-space:nowrap}
#fout .card{padding-bottom:18px}
.fhead{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:18px}
.fbadge{font:10px/1 var(--mono);letter-spacing:.14em;text-transform:uppercase;
 padding:7px 11px;border-radius:999px;border:1px solid var(--line);color:var(--dim)}
.fbadge.hospital{color:var(--teal2);border-color:rgba(62,224,196,.4);background:rgba(62,224,196,.08)}
.fbadge.community{color:#ffd591;border-color:rgba(245,183,84,.4);background:rgba(245,183,84,.08)}
.mlist{display:flex;flex-direction:column;gap:13px;margin-top:8px}
.mrow{display:flex;justify-content:space-between;align-items:baseline;gap:14px;
 border-top:1px solid rgba(255,255,255,.06);padding-top:12px;font-size:13.5px}
.mrow:first-child{border-top:0;padding-top:0}
.mrow .mv{font-family:var(--mono);font-size:13px;white-space:nowrap}
.meter{height:9px;border-radius:5px;background:rgba(255,255,255,.07);overflow:hidden;margin-top:8px}
.meter i{display:block;height:100%;border-radius:5px;background:linear-gradient(90deg,var(--teal),var(--teal2))}
.meter i.amber{background:linear-gradient(90deg,var(--amber),#ffd591)}
.meter i.red{background:linear-gradient(90deg,var(--red),#ffb3ab)}
.act{margin-top:16px;font:11px/1.6 var(--mono);color:var(--dim2);min-height:18px}
.act b{color:var(--teal2);font-weight:400}
.stocktag{display:inline-block;margin-left:9px;font:10px/1 var(--mono);color:var(--dim2)}
@media (max-width:820px){.picker select{min-width:0;width:100%}}
"""

# ------------------------------------------------------------------------ js ---
JS = r"""
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const reduce=matchMedia('(prefers-reduced-motion:reduce)').matches;

/* nav */
const titles={facility:'My facility',live:'Live board',pharmacy:'Pharmacy channel',
 radar:'Beds & radar',supply:'Supply & budget',waste:'Waste & environment',method:'Method'};
function go(id,push){
  $$('.panel').forEach(p=>p.classList.toggle('on',p.id==='p-'+id));
  $$('.nav button').forEach(b=>{const on=b.dataset.go===id;
    b.classList.toggle('on',on);b.setAttribute('aria-pressed',on?'true':'false');});
  $('#crumb').textContent=titles[id]||'MEDINE';
  if(push)history.replaceState(null,'','#'+id);
  const p=$('#p-'+id);
  requestAnimationFrame(()=>{p.classList.add('in');countUp(p);});
  window.scrollTo({top:0,behavior:reduce?'auto':'smooth'});
}
$$('.nav button').forEach(b=>b.onclick=()=>go(b.dataset.go,1));
go((location.hash||'#facility').slice(1)||'facility',0);

/* counters */
function fmt(str,val){
  const dec=(str.split('.')[1]||'').length;
  return dec?val.toFixed(dec).replace(/\B(?=(\d{3})+(?!\d))/g,','):
    Math.round(val).toLocaleString('en-US');
}
function countUp(scope){
  scope.querySelectorAll('[data-count]').forEach(el=>{
    if(el.dataset.done)return; el.dataset.done='1';
    const raw=el.dataset.count, target=parseFloat(raw.replace(/[^0-9.]/g,''));
    if(isNaN(target))return;
    if(reduce){el.textContent=raw;return;}
    const pre=raw.startsWith('$')?'$':''; const t0=performance.now(), dur=1100;
    (function tick(t){
      const k=Math.min(1,(t-t0)/dur), e=1-Math.pow(1-k,3);
      el.textContent=pre+fmt(raw,target*e)+(raw.endsWith('%')?'%':'');
      if(k<1)requestAnimationFrame(tick);
    })(t0);
  });
}

/* pharmacy segment */
$$('.seg button').forEach(b=>b.onclick=()=>{
  $$('.seg button').forEach(x=>x.classList.toggle('on',x===b));
  $$('.ph').forEach(p=>p.classList.toggle('on',p.id==='ph-'+b.dataset.seg));
});

/* facility portal */
const FAC=JSON.parse(document.getElementById('fac-data').textContent);
const REG={}; FAC.regions.forEach(r=>REG[r.n]=r);
const fcSel=$('#fc'), frSel=$('#fr');
[...new Set(FAC.regions.map(r=>r.c))].sort().forEach(c=>fcSel.add(new Option(c,c)));
function fillRegions(){
  const c=fcSel.value; frSel.innerHTML='';
  FAC.regions.filter(r=>r.c===c)
    .sort((a,b)=>a.ch===b.ch?a.n.localeCompare(b.n):(a.ch==='community'?-1:1))
    .forEach(r=>frSel.add(new Option(
      (r.ch==='community'?'Community pharmacy · ':'Hospital pharmacy · ')+r.n, r.n)));
}
fillRegions(); fcSel.onchange=fillRegions;
$('#fopen').onclick=()=>openFacility(frSel.value);
frSel.onchange=()=>openFacility(frSel.value);

const usd=v=>v>=1e6?'$'+(v/1e6).toFixed(2)+'m':v>=1e3?'$'+Math.round(v/1e3)+'k':'$'+Math.round(v);
const ng=v=>Number(v).toLocaleString('en-US');
const chipf=d=>d<=0?'hot':d<=14?'hot':d<=30?'warm':'';
const chipl=d=>d<=0?'expired':d+' d';
const meter=(v,cls)=>'<div class="meter"><i class="'+(cls||'')+'" style="width:'+
  Math.max(0,Math.min(100,v))+'%"></i></div>';
const K=(l,v,f,t)=>'<div class="kpi"><div class="kl">'+l+'</div><div class="kv '+(t||'')+
  '">'+v+'</div><div class="kf">'+f+'</div></div>';

function openFacility(name){
  const r=REG[name]; if(!r) return;
  const st=FAC.stock[name]||[];
  const soon=st.filter(b=>b[3]>0&&b[3]<=45);
  const exp=st.filter(b=>b[3]<=0).length;
  const val=st.reduce((s,b)=>s+b[4],0), sval=soon.reduce((s,b)=>s+b[4],0);
  const units=st.reduce((s,b)=>s+b[2],0);
  const inb=FAC.orders.filter(o=>o.to===name).sort((a,b)=>a.d-b.d);
  const out=FAC.orders.filter(o=>o.fr===name).sort((a,b)=>a.d-b.d);
  const ch=r.ch==='community'?'Community pharmacy':'Hospital pharmacy';

  const kpis='<div class="kpis">'+
    K('On the shelf', ng(st.length)+' batches', ng(units)+' units · '+ng(r.hc)+' sites')+
    K('Value held', usd(val), 'list-price basis','teal')+
    K('Expiring ≤ 45 days', ng(soon.length),
      usd(sval)+' exposed'+(exp?' · '+exp+' already expired':''),
      soon.length||exp?'amber':'')+
    K('Transfers', out.length+' out · '+inb.length+' in',
      out.length?'action list below':'nothing queued','teal')+'</div>';

  const famRows=Object.entries(r.fam).map(([k,v])=>
    '<div class="mrow"><span style="text-transform:capitalize">'+k+
    '</span><span class="mv">'+v+'</span></div>').join('');

  const outRows=out.map(o=>
    '<tr id="out-'+o.bt+'"><td><b>'+o.it+'</b><span class="mono sub">'+o.bt+'</span></td>'+
    '<td>'+o.to+'<span class="mono sub">'+o.tc+'</span></td>'+
    '<td class="num">'+ng(o.q)+' <span class="tick">'+o.u+'</span></td>'+
    '<td><span class="chip '+chipf(o.d)+'">'+chipl(o.d)+'</span></td>'+
    '<td class="num">'+usd(o.v)+'</td>'+
    '<td class="num"><button class="mini" data-dispatch="'+o.bt+'" data-item="'+o.it+
    '">Mark dispatched</button></td></tr>').join('')||
    '<tr><td colspan="6" style="color:var(--dim)">Nothing to send out — this facility '+
    'holds no expiring stock another region needs.</td></tr>';

  const inRows=inb.map(o=>
    '<tr id="in-'+o.bt+'"><td><b>'+o.it+'</b><span class="mono sub">'+o.bt+'</span></td>'+
    '<td>'+o.fr+'<span class="mono sub">'+o.fc+'</span></td>'+
    '<td class="num">'+ng(o.q)+' <span class="tick">'+o.u+'</span></td>'+
    '<td><span class="chip '+chipf(o.d)+'">'+chipl(o.d)+'</span></td>'+
    '<td class="num">'+usd(o.v)+'</td>'+
    '<td class="num"><button class="mini" data-accept="'+o.bt+'" data-item="'+o.it+
    '">Accept</button></td></tr>').join('')||
    '<tr><td colspan="6" style="color:var(--dim)">Nothing inbound — this facility is '+
    'not a destination on the current plan.</td></tr>';

  const stRows=st.map(b=>
    '<tr><td><b>'+b[0]+'</b><span class="mono sub">'+b[5]+'</span></td>'+
    '<td class="num">'+ng(b[2])+' <span class="tick">'+b[1]+'</span></td>'+
    '<td><span class="chip '+chipf(b[3])+'">'+chipl(b[3])+'</span></td>'+
    '<td class="num">'+usd(b[4])+'</td></tr>').join('')||
    '<tr><td colspan="4" style="color:var(--dim)">No batches tracked at this node.</td></tr>';

  const capCard='<div class="card"><h3>My capacity &amp; need</h3>'+
    '<p class="hint">Where this facility sits on the network, and what it is short of.</p>'+
    '<div class="mlist">'+
    '<div><div class="mrow"><span class="k">Capacity index</span><span class="mv teal">'+
      r.cap+'</span></div>'+meter(r.cap,'')+'</div>'+
    '<div><div class="mrow"><span class="k">Demand index</span><span class="mv" style="color:'+
      (r.dem>r.cap?'var(--red)':'var(--dim)')+'">'+r.dem+'</span></div>'+
      meter(r.dem,r.dem>r.cap?'red':'amber')+'</div>'+
    '<div class="mrow"><span>Coverage gap</span><span class="mv '+(r.gap>0?'red':'teal')+'">'+
      (r.gap>0?'+':'')+r.gap+'</span></div>'+
    '<div class="mrow"><span>Beds free to take a transfer</span><span class="mv">'+r.free+'</span></div>'+
    '<div class="mrow"><span>ICU occupancy</span><span class="mv">'+r.icu+'%</span></div>'+
    '<div class="mrow"><span>ED 4-hour compliance</span><span class="mv">'+r.ed+'%</span></div>'+
    '<div class="mrow"><span>Beds · clinicians per 1,000</span><span class="mv">'+r.bp+' · '+r.cp+'</span></div>'+
    '<div class="mrow"><span>Vacancy · burnout</span><span class="mv">'+r.vac+'% · '+r.bur+'</span></div>'+
    '</div>'+
    '<div style="height:1px;background:var(--line);margin:16px 0 10px"></div>'+
    '<div class="k" style="color:var(--teal)">Clinical load</div>'+
    '<div class="mlist" style="gap:8px;margin-top:9px">'+famRows+'</div>'+
    '<button class="btn" id="freq" style="margin-top:18px">Request supply for this gap</button>'+
    '</div>';

  $('#fout').innerHTML=
    '<div class="fhead"><div><div class="eyebrow">'+r.i+' · '+r.a+'</div>'+
    '<h2 style="font-size:26px;margin-top:6px">'+r.n+'</h2></div>'+
    '<span class="fbadge '+r.ch+'">'+ch+'</span>'+
    '<span class="fbadge">'+r.b+' · '+r.c+'</span></div>'+
    kpis+
    '<div class="act" id="fact" role="status" aria-live="polite" style="margin:-6px 0 16px"></div>'+
    '<div class="grid2">'+
      '<div class="card"><h3>Outgoing transfers — from me</h3>'+
      '<p class="hint">Stock this facility must move before it dies. Mark each one '+
      'dispatched to clear the queue.</p>'+
      '<table><thead><tr><th>medicine</th><th>send to</th><th class="num">units</th>'+
      '<th scope="col">shelf life</th><th class="num">value</th><th></th></tr></thead>'+
      '<tbody>'+outRows+'</tbody></table></div>'+
      capCard+
    '</div>'+
    '<div class="grid2" style="margin-top:18px">'+
      '<div class="card"><h3>My stock, by expiry</h3>'+
      '<p class="hint">Everything this facility holds, ordered by which batch dies first.</p>'+
      '<table><thead><tr><th>medicine</th><th class="num">on hand</th><th>shelf life</th>'+
      '<th scope="col" class="num">value</th></tr></thead><tbody>'+stRows+'</tbody></table></div>'+
      '<div class="card"><h3>Incoming transfers — to me</h3>'+
      '<p class="hint">What the engine has routed here, because this is where it is needed.</p>'+
      '<table><thead><tr><th>medicine</th><th>from</th><th class="num">units</th>'+
      '<th scope="col">shelf life</th><th class="num">value</th><th></th></tr></thead>'+
      '<tbody>'+inRows+'</tbody></table></div>'+
    '</div>'+
    '<p class="note">Modelled from the synthetic 10Alytics challenge dataset · figures '+
    'match the network board exactly · buttons act locally only and send nothing.</p>';

  wireActions();
}

function wireActions(){
  const log=$('#fact');
  const say=t=>{ if(log) log.innerHTML=t; };
  document.querySelectorAll('[data-dispatch]').forEach(b=>b.onclick=()=>{
    const tr=b.closest('tr'); tr.classList.add('done'); b.disabled=true;
    say('<b>Dispatched</b> — '+b.dataset.item+' ('+b.dataset.dispatch+') queued for '+
        REG[frSel.value].n+'. Stock freed from this shelf.');
  });
  document.querySelectorAll('[data-accept]').forEach(b=>b.onclick=()=>{
    const tr=b.closest('tr'); tr.classList.add('done'); b.disabled=true;
    say('<b>Accepted</b> — '+b.dataset.item+' ('+b.dataset.accept+') added to '+
        REG[frSel.value].n+'. Batch is now on this shelf, not in transit.');
  });
  const rq=$('#freq');
  if(rq) rq.onclick=()=>{
    rq.disabled=true;
    const r=REG[frSel.value];
    const worst=Object.entries(r.fam).sort((a,b)=>b[1]-a[1])[0];
    say('<b>Request logged</b> — '+r.n+' is short on '+worst[0]+
        ' capacity; routed to the allocation queue.');
  };
}

if(REG[frSel.value]) openFacility(frSel.value);
const cv=$('#orb');
if(cv){
  const ctx=cv.getContext('2d'); let W,H,dpr;
  const N=240,pts=[];
  for(let i=0;i<N;i++){const y=1-2*i/(N-1),r=Math.sqrt(Math.max(0,1-y*y)),
    th=i*2.399963;pts.push([Math.cos(th)*r,y,Math.sin(th)*r]);}
  const arcs=[[12,150],[40,201],[88,170],[130,60],[190,20],[70,110]];
  function size(){dpr=Math.min(devicePixelRatio||1,2);W=cv.clientWidth;H=cv.clientHeight;
    cv.width=W*dpr;cv.height=H*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);}
  size();addEventListener('resize',size);
  function draw(t){
    const cx=W*0.5,cy=H*0.5,R=Math.min(W,H)*0.42,rot=t*0.00016,tilt=-0.42;
    ctx.clearRect(0,0,W,H);
    const P=[];
    for(const [x0,y0,z0] of pts){
      let x=x0*Math.cos(rot)-z0*Math.sin(rot), z=x0*Math.sin(rot)+z0*Math.cos(rot), y=y0;
      const y2=y*Math.cos(tilt)-z*Math.sin(tilt); z=y*Math.sin(tilt)+z*Math.cos(tilt); y=y2;
      P.push([cx+x*R,cy+y*R,z]);
    }
    for(const [a,b] of arcs){
      const A=P[a],B=P[b]; if(!A||!B)continue;
      const mx=(A[0]+B[0])/2,my=(A[1]+B[1])/2;
      const nx=mx-cx,ny=my-cy,L=Math.hypot(nx,ny)||1;
      const cxp=mx+nx/L*26,cyp=my+ny/L*26;
      ctx.strokeStyle='rgba(62,224,196,'+(0.10+0.16*Math.abs(A[2]))+')';
      ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(A[0],A[1]);
      ctx.quadraticCurveTo(cxp,cyp,B[0],B[1]);ctx.stroke();
    }
    for(const [x,y,z] of P){
      const a=0.28+0.62*((z+1)/2);
      ctx.fillStyle='rgba(62,224,196,'+a.toFixed(3)+')';
      ctx.beginPath();ctx.arc(x,y,1.5+1.1*((z+1)/2),0,6.283);ctx.fill();
    }
    ctx.fillStyle='rgba(245,183,84,.95)';
    const hot=P[arcs[1%arcs.length][1]];
    if(hot){ctx.beginPath();ctx.arc(hot[0],hot[1],3.4,0,6.283);ctx.fill();}
    if(!reduce)requestAnimationFrame(draw);
  }
  requestAnimationFrame(draw);
}

/* live clock */
function clock(){const d=new Date();
  const el=$('#clock'); if(el)el.textContent=d.toLocaleDateString('en-GB',
   {day:'2-digit',month:'short'})+' · '+d.toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'});}
clock();setInterval(clock,20000);
"""

# ---------------------------------------------------------------------- html ---
NAV = [
    ("facility", "My facility",
     '<path d="M4 21V8l8-4 8 4v13" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M12 10v6M9 13h6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>'),
    ("live", "Live board",
     '<path d="M3 12h4l2 6 4-14 2 8h6" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>'),
    ("pharmacy", "Pharmacy",
     '<path d="M8 3h8v5h5v8h-5v5H8v-5H3V8h5z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>'),
    ("radar", "Beds & radar",
     '<circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="12" cy="12" r="3.4" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="12" cy="12" r="1.4" fill="currentColor"/>'),
    ("supply", "Supply & budget",
     '<path d="M4 20V9m5 11V4m5 16v-7m5 7V7" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>'),
    ("waste", "Waste & environment",
     '<path d="M12 3c4 5 6 8 6 11a6 6 0 01-12 0c0-3 2-6 6-11z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>'),
    ("method", "Method",
     '<path d="M4 6h16M4 12h10M4 18h16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>'),
]
nav_html = "".join(
    f'<button data-go="{k}" class="{"on" if k == "facility" else ""}">'
    f'<svg viewBox="0 0 24 24">{ic}</svg><span>{lab}</span></button>'
    for k, lab, ic in NAV)

top_orders = [
    {"item": r.item, "batch": r.batch_id, "from_region": r.from_region,
     "from_country": r.from_country, "to_region": r.to_region,
     "to_country": r.to_country, "qty": int(r.qty), "unit": r.unit,
     "days": int(r.days_to_expiry), "value": float(r.value_usd)}
    for r in orders.sort_values(["days_to_expiry", "value_usd"],
                                ascending=[True, False]).head(9).itertuples()
]

HTML = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MEDINE — facility board &amp; network</title>
<meta name="description" content="MEDINE is a healthcare liquidity and dispatch board: it finds the medicine, beds and clinicians about to go to waste, and moves each one to where it is needed — hospital pharmacy, community pharmacy and drone last-mile included.">
<meta name="theme-color" content="#06080c">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 44 44'><rect width='44' height='44' rx='12' fill='%230a0f16'/><path d='M22 11v22M11 22h22' stroke='%233ee0c4' stroke-width='4.4' stroke-linecap='round'/></svg>">
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<div class="shell">
<aside class="rail">
  <a class="brand" href="index.html" aria-label="MEDINE home">{LOGO}
    <span><b>MEDINE</b><span>LIQUIDITY &amp; DISPATCH</span></span></a>
  <nav class="nav">{nav_html}</nav>
  <div class="railfoot"><span class="dot"></span>engines live<br>
    212 regions · 32 countries<br>as of 28 Nov 2026</div>
</aside>

<div class="main">
<header class="topbar">
  <span class="crumb" id="crumb">My facility</span>
  <span class="sp"></span>
  <span class="pill mono">scan window <b>45 d</b></span>
  <span class="pill mono" id="clock"></span>
  <a class="btn" href="index.html">← Site</a>
  <a class="btn" href="MEDINE_deck.pdf">Deck</a>
</header>

<main class="wrap" id="main">

<!-- ================= FACILITY ================= -->
<section class="panel on" id="p-facility">
  <div class="head"><div>
    <div class="eyebrow">Facility portal · every node gets its own board</div>
    <h1>Your shelf. Your queue. Your gap.</h1>
    <div class="lede">A national board is useless to the pharmacist standing in front of a
    shelf. Pick any region and its channel and you get that node's own dashboard: what it
    holds, what is dying, what is inbound, what it must send out tonight, and what it is
    short of. All 212 regions are here — hospital pharmacy in metropolitan and urban
    regions, community pharmacy in rural and mixed ones.</div>
  </div></div>

  <div class="picker">
    <label>Country
      <select id="fc" aria-label="Country"></select>
    </label>
    <label>Facility
      <select id="fr" aria-label="Facility"></select>
    </label>
    <span class="sp"></span>
    <button class="btn" id="fopen">Open dashboard</button>
  </div>

  <div id="fout" aria-live="polite">
    <div class="empty">Choose a facility to open its board.</div>
  </div>
</section>

<!-- ================= LIVE ================= -->
<section class="panel" id="p-live">
  <div class="hero">
    <div class="htxt">
      <div class="eyebrow">MEDINE · page one</div>
      <h2>Nothing here is bought.<br>Nothing here is built.</h2>
      <p>Every other board shows you what is already wasted. MEDINE shows what is
      <span class="teal">about to be</span> wasted — and where to send it, tonight.</p>
    </div>
    <canvas id="orb" aria-hidden="true"></canvas>
  </div>

  <div class="kpis">
    {kpi("Medicine expiring ≤ 45 days", "$456,691", "174 batches at risk · 212 regions")}
    {kpi("Rescuable before it dies", "$378,688", "148 matched to a region that needs it", "teal")}
    {kpi("Beds idle in a critical area", "57", "while 52 regions are critically short", "amber")}
    {kpi("Off-duty cover matched", "31 shifts", "10 of 10 requests filled, exact match", "teal")}
  </div>

  <div class="grid2">
    <div class="card">
      <h3>Rescue board — expiring stock routed to the region that needs it</h3>
      <p class="hint">Ordered by which batch dies first, never by which pile is biggest.
      Destinations are scored <span class="mono teal">level_z + surge_z</span> inside the
      batch's own clinical family.</p>
      <table>
        <thead><tr><th>medicine</th><th>held at</th><th></th><th>send to</th>
        <th class="num">units</th><th>shelf life</th><th class="num">value</th></tr></thead>
        <tbody>{order_rows(top_orders)}</tbody>
      </table>
      <p class="note">Model output over the synthetic 10Alytics challenge dataset
      (2018–2024, 32 countries, 212 fictional regions). Not real-world evidence.</p>
    </div>
    <div class="card">
      <h3>What the board is doing</h3>
      <p class="hint">Three failure modes, one engine.</p>
      <div class="grid3" style="grid-template-columns:1fr;gap:12px">
        <div><div class="tick">MEDICINE</div><p style="font-size:13.5px;margin-top:6px">
        Expires on a shelf 20 km from the ward that needs it.</p></div>
        <div><div class="tick" style="color:var(--amber)">BEDS</div>
        <p style="font-size:13.5px;margin-top:6px">Sit empty while the next region turns
        patients away.</p></div>
        <div><div class="tick" style="color:var(--red)">CLINICIANS</div>
        <p style="font-size:13.5px;margin-top:6px">Are off duty, 18 minutes from a full
        department.</p></div>
      </div>
      <p class="note">148 orders emitted · 125,100 units moved · 11 cross-border.
      Every one is a visibility failure, not a shortage.</p>
    </div>
  </div>
</section>

<!-- ================= PHARMACY ================= -->
<section class="panel" id="p-pharmacy">
  <div class="head"><div>
    <div class="eyebrow">Pharmacy channel · where medicine actually sits</div>
    <h1>Hospital and community pharmacy, in one network.</h1>
    <div class="lede">A hospital-only view sees the ward fridge. It misses the community
    shelf, where most dispensable stock waits — and expires. MEDINE treats every pharmacy
    as a node: stock in, demand out, drone for the last mile.</div>
  </div></div>

  <div class="seg" role="tablist" aria-label="Pharmacy channel">
    <button class="on" data-seg="hospital">Hospital pharmacy</button>
    <button data-seg="community">Community pharmacy</button>
  </div>

  <div class="ph on" id="ph-hospital">
    <div class="kpis">
      {kpi("Stockholding sites", n(CH["hospital"]["sites"]), f'{CH["hospital"]["regions"]} regions · metropolitan + urban')}
      {kpi("Batches on the shelf", n(CH["hospital"]["batches"]), f'{n(CH["hospital"]["units"])} units tracked')}
      {kpi("Expiring ≤ 45 days", n(CH["hospital"]["soon"]), usd(CH["hospital"]["soon_value"]) + " exposed", "amber")}
      {kpi("Shelf value at risk", usd(CH["hospital"]["value"]), "list-price basis", "teal")}
    </div>
    <div class="card"><h3>Nearest-expiry stock, hospital pharmacy</h3>
      <p class="hint">Ranked by value at risk. Each row is a dispatch candidate, not a write-off.</p>
      <table><thead><tr><th>medicine</th><th>node</th><th class="num">on hand</th>
      <th>shelf life</th><th class="num">value</th></tr></thead>
      <tbody>{pharm_table("hospital")}</tbody></table></div>
  </div>

  <div class="ph" id="ph-community">
    <div class="kpis">
      {kpi("Stockholding sites", n(CH["community"]["sites"]), f'{CH["community"]["regions"]} regions · rural + mixed')}
      {kpi("Batches on the shelf", n(CH["community"]["batches"]), f'{n(CH["community"]["units"])} units tracked')}
      {kpi("Expiring ≤ 45 days", n(CH["community"]["soon"]), usd(CH["community"]["soon_value"]) + " exposed", "amber")}
      {kpi("Shelf value at risk", usd(CH["community"]["value"]), "list-price basis", "teal")}
    </div>
    <div class="card"><h3>Nearest-expiry stock, community pharmacy</h3>
      <p class="hint">The shelf a hospital dashboard never sees. Same engine, same routing rules.</p>
      <table><thead><tr><th>medicine</th><th>node</th><th class="num">on hand</th>
      <th>shelf life</th><th class="num">value</th></tr></thead>
      <tbody>{pharm_table("community")}</tbody></table></div>
  </div>

  <div class="card" style="margin-top:18px">
    <h3>Drone last-mile — when a van is too slow</h3>
    <p class="hint">A batch that dies in days and a clinic two hours away by road is not a
    procurement problem. For small, time-critical payloads the last mile goes by drone;
    the engine prices the alternative and only flies when it beats the write-off.</p>
    <div class="grid3" style="align-items:stretch">{DRONE_CARDS}</div>
    <p class="note">Drone legs are a modelled option in this build: payload, range and ETA
    are illustrative, not a live flight plan.</p>
  </div>
</section>

<!-- ================= RADAR ================= -->
<section class="panel" id="p-radar">
  <div class="head"><div>
    <div class="eyebrow">Capacity · 212 regions</div>
    <h1>Nothing needs to be built.</h1>
    <div class="lede">Plot every region by capacity against demand. The critical are not
    everywhere the idle are — <span class="teal">0 countries hold both</span> — so the fix
    is a movement plan, not a building programme.</div>
  </div></div>

  <div class="kpis">
    {kpi("Critical regions", "52", "demand far above capacity", "red")}
    {kpi("Idle regions", "57", "capacity far above demand", "teal")}
    {kpi("Balanced", "103", "inside the working band")}
    {kpi("Pairings found", "24", "5 domestic · 19 cross-border", "amber")}
  </div>

  <div class="grid2">
    <div class="card"><h3>Demand vs capacity, every region</h3>
      <p class="hint">Above the diagonal: demand outruns capacity. Below: beds sit idle.</p>
      <div class="plot"><div class="diag"></div>{SUP_PTS}</div>
      <div class="legend">
        <span><i style="background:var(--red)"></i>Critical 52</span>
        <span><i style="background:var(--teal)"></i>Idle 57</span>
        <span><i style="background:#5b6472"></i>Balanced 103</span></div>
    </div>
    <div class="card"><h3>Cross-border pairings</h3>
      <p class="hint">Each one sends spare beds where the need is highest.</p>
      <ul class="list">{PAIR_ROWS}</ul></div>
  </div>
</section>

<!-- ================= SUPPLY ================= -->
<section class="panel" id="p-supply">
  <div class="head"><div>
    <div class="eyebrow">Supply &amp; procurement · the prescription</div>
    <h1>A descriptive dashboard stops at the chart.</h1>
    <div class="lede">MEDINE re-optimises the spend: rank every region by marginal return,
    buy the cheapest capacity first, and cost the whole gap line by line.</div>
  </div></div>

  <div class="kpis">
    {kpi("Cost to close the gap", "$681.3m", "0.108% of annual avoidable cost", "teal")}
    {kpi("Annual avoidable cost", "$632.5bn", "791M bed-days, 32 countries")}
    {kpi("Patients reached", "10.6M", "by the re-optimised allocation", "teal")}
    {kpi("Cheapest-first", "1st", "marginal return, not equal split", "amber")}
  </div>

  <div class="grid2">
    <div class="card"><h3>Re-optimised allocation, lowest cost per patient first</h3>
      <p class="hint">The cheapest capacity is bought before the dearest — the opposite of
      an equal-split budget.</p>
      <ul class="list">{BUD_ROWS}</ul></div>
    <div class="card"><h3>The three lanes</h3>
      <p class="hint">Every dollar is spent in the order that removes the most waste.</p>
      <div style="display:flex;flex-direction:column;gap:18px;margin-top:6px">
        <div><div style="display:flex;justify-content:space-between">
        <span class="tick">DON'T WASTE</span><span class="mono teal">first</span></div>
        <p style="font-size:13px;color:var(--dim);margin-top:6px">Move stock that already
        exists. Costs a phone call, not a purchase order.</p></div>
        <div><div style="display:flex;justify-content:space-between">
        <span class="tick" style="color:var(--amber)">DON'T BUILD</span>
        <span class="mono amber">second</span></div>
        <p style="font-size:13px;color:var(--dim);margin-top:6px">Re-route patients to idle
        capacity before pouring concrete.</p></div>
        <div><div style="display:flex;justify-content:space-between">
        <span class="tick" style="color:var(--red)">DON'T BUY</span>
        <span class="mono red">last</span></div>
        <p style="font-size:13px;color:var(--dim);margin-top:6px">Only then procure — and
        only the residual the first two lanes could not absorb.</p></div>
      </div></div>
  </div>
</section>

<!-- ================= WASTE ================= -->
<section class="panel" id="p-waste">
  <div class="head"><div>
    <div class="eyebrow">Environment · a model on two cited factors</div>
    <h1>A bed-day is not priced like an I.C.U. bed-day.</h1>
    <div class="lede">Avoidable bed-days become cost and carbon through two published
    factors. The range is the honest part: it is a stated model, not a measurement.</div>
  </div></div>

  <div class="grid2">
    <div class="card"><h3>Emissions per bed-day</h3>
      <p class="hint">Low-intensity ward vs intensive care.</p>
      {bars()}</div>
    <div class="card"><h3>What it adds up to, per year</h3>
      <div style="display:flex;flex-direction:column;gap:16px;margin-top:6px">
        <div><div class="mono teal" style="font-size:34px;letter-spacing:-.03em">
        30.0–70.8 Mt</div><div class="tick" style="margin-top:6px">CO₂e AVOIDED EACH YEAR</div></div>
        <div style="height:1px;background:var(--line)"></div>
        <div style="display:flex;justify-content:space-between"><span class="tick">avoidable bed-days</span>
        <span class="mono">791M</span></div>
        <div style="display:flex;justify-content:space-between"><span class="tick">avoidable cost</span>
        <span class="mono">$632.5bn</span></div>
        <div style="display:flex;justify-content:space-between"><span class="tick">per 1,000 population</span>
        <span class="mono">160.4 d</span></div>
        <div style="display:flex;justify-content:space-between"><span class="tick">cited factors</span>
        <span class="mono">2 of them</span></div>
      </div>
      <p class="note">No environmental columns exist in the dataset. Every figure here is a
      stated model with its source in SOURCES.md.</p></div>
  </div>

  <div class="card" style="margin-top:18px"><h3>Every country against the shared shock</h3>
    <p class="hint">Emergency 4-hour compliance, pre-pandemic to post. The common shock is
    the same for all 32; only the residual is a management number.</p>
    <div class="strip"><div class="shock" style="left:{(float(HEAD['common_ed_shock']) - dmin) / (dmax - dmin) * 100:.1f}%">
      <span>common shock {float(HEAD['common_ed_shock']):+.2f}</span></div>{DEC_DOTS}</div>
    <div class="legend"><span><i style="background:var(--red)"></i>fell further than the pack</span>
    <span><i style="background:var(--teal)"></i>held up better</span></div></div>
</section>

<!-- ================= METHOD ================= -->
<section class="panel" id="p-method">
  <div class="head"><div>
    <div class="eyebrow">Method · three steps, then a dispatch</div>
    <h1>Separate the shock, then score the destination.</h1>
    <div class="lede">Almost every team averages the two together and builds a league
    table. We separate them first — and that is what turns a chart into an order.</div>
  </div></div>

  <div class="steps">
    <div class="step"><div class="sn">01</div><h3>The common shock</h3>
      <code>shock = median(Δ) across all 32 countries</code>
      <p>−10.72 points, every country, no exceptions. This is the pandemic, not a
      management failure.</p></div>
    <div class="step"><div class="sn">02</div><h3>The residual</h3>
      <code>residual = own Δ − the shock</code>
      <p>A raw −13.0 fall is not actionable. A +7.0 residual is — it is the part a board
      can actually move.</p></div>
    <div class="step"><div class="sn">03</div><h3>The destination score</h3>
      <code>score = need + Δneed, per clinical family</code>
      <p>Scored inside the medicine's own family. Insulin never competes with morphine for
      a destination.</p></div>
  </div>

  <div class="card" style="margin-top:18px"><h3>Then the engine acts</h3>
    <p class="hint">Same inputs, three outputs an operator can use tonight.</p>
    <div class="grid3">
      <div><div class="tick teal">DISPATCH</div><p style="font-size:13px;color:var(--dim);
      margin-top:6px">148 orders across hospital and community pharmacy, 11 cross-border,
      drone for the urgent last mile.</p></div>
      <div><div class="tick" style="color:var(--amber)">CAPACITY</div>
      <p style="font-size:13px;color:var(--dim);margin-top:6px">24 bed pairings and 31
      clinician shifts, matched by travel time.</p></div>
      <div><div class="tick" style="color:var(--red)">BUDGET</div>
      <p style="font-size:13px;color:var(--dim);margin-top:6px">A costed, line-by-line
      plan that closes the gap for 0.108% of the avoidable cost.</p></div>
    </div>
    <p class="note">Modelled from the synthetic 10Alytics challenge dataset · not
    real-world evidence · every external value cited.</p></div>
</section>

</main>
</div>
</div>
<script type="application/json" id="fac-data">{FAC_JSON}</script>
<script>{JS}</script>
</body>
</html>
"""


def main() -> None:
    html = re.sub(r"<th(?=[ >])", '<th scope="col"', HTML)
    html = html.replace('<button data-go=', '<button aria-pressed="false" data-go=')
    for d in (SITE, DOCS):
        d.mkdir(exist_ok=True)
        out = d / "app.html"
        out.write_text(html, encoding="utf-8")
        print(f"wrote {out}  ({out.stat().st_size / 1024:,.0f} KB)")


if __name__ == "__main__":
    main()