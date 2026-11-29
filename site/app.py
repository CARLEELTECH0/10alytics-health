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
ML = json.loads((ROOT / "out" / "ml_metrics.json").read_text())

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


def order_rows(rows) -> str:
    out = []
    for r in rows:
        d = r["days"]
        chip = ("hot" if d <= 14 else "warm" if d <= 30 else "")
        out.append(
            f'<tr><td><b>{r["item"]}</b><span class="sub">{r["batch"]}</span></td>'
            f'<td>{r["from_region"]}<span class="sub">{r["from_country"]}</span></td>'
            f'<td class="arrow" aria-label="to">→</td>'
            f'<td>{r["to_region"]}<span class="sub">{r["to_country"]}</span></td>'
            f'<td class="num">{r["qty"]:,} <span class="unit">{r["unit"]}</span></td>'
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


def ml_panel_html() -> str:
    ch = ML["chosen"]
    ln = ML["linear_baseline"]
    nv = ML["naive_mean_baseline"]
    rf = ML["random_forest"]
    cv5 = ML.get("cv5_oof", ch)
    kpis = "".join([
        kpi("Chosen model", "HistGradientBoosting", "scikit-learn · 12 features", "ok"),
        kpi("Holdout R²", f"{ch['r2']:.3f}", f"vs Linear {ln['r2']:.3f} · Naive {nv['r2']:.3f}", "ok"),
        kpi("Holdout RMSE", f"{ch['rmse']:.2f} wks", f"MAE {ch['mae']:.2f} wks · n={ML['n_test']:,}"),
        kpi("5-fold OOF R²", f"{cv5['r2']:.3f}", f"RMSE {cv5['rmse']:.2f} wks · n={ML['n']:,}", "warn"),
    ])
    models = [
        ("Naive mean baseline", nv["r2"], nv["rmse"], "warn"),
        ("Linear regression", ln["r2"], ln["rmse"], ""),
        ("Random forest (200 trees)", rf["r2"], rf["rmse"], "ok"),
        ("HistGradientBoosting (chosen)", ch["r2"], ch["rmse"], "ok"),
    ]
    def _meter(pct: float, cls: str = "") -> str:
        w = max(0.0, min(100.0, float(pct)))
        return f'<div class="meter"><i class="{cls}" style="width:{w:.1f}%"></i></div>'

    model_rows = "".join(
        f'<div><div class="mrow"><span>{name}</span>'
        f'<span class="mv mono">R² {r2:+.3f} · RMSE {rmse:.2f}w</span></div>'
        f'{_meter(max(0.0, r2 * 100.0), cls)}</div>'
        for name, r2, rmse, cls in models
    )
    imps = ML.get("feature_importances", {})
    labels = ML.get("feature_labels", {})
    top_imps = list(imps.items())[:7]
    max_imp = max((v for _, v in top_imps), default=1.0) or 1.0
    imp_rows = "".join(
        f'<div><div class="mrow"><span>{labels.get(f, f)}</span>'
        f'<span class="mv mono">{v:.3f}</span></div>'
        f'{_meter(v / max_imp * 100.0, "ok" if i < 3 else "")}</div>'
        for i, (f, v) in enumerate(top_imps)
    )
    return kpis, model_rows, imp_rows


ML_KPIS, ML_MODELS_HTML, ML_IMPS_HTML = ml_panel_html()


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
  background:#ecfdf5;border:1px solid rgba(5,150,105,.35);border-radius:var(--r-md);
  padding:var(--s3) var(--s4);margin-bottom:var(--s4);font-size:13.5px;color:var(--text)}
.act-toast.show{display:flex}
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
.fhead-main{min-width:0;flex:1}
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
  .rail{position:static;height:auto;flex-direction:row;flex-wrap:wrap;align-items:center;
    gap:var(--s2);padding:var(--s3);border-right:0;border-bottom:1px solid var(--border)}
  .brand{padding:0}.brand-text small{display:none}
  .nav{flex-direction:row;flex-wrap:wrap;margin:0;gap:var(--s1);width:100%}
  .nav button{width:auto;min-height:40px;padding:0 var(--s3);font-size:13px}
  .nav button span{display:none}
  .railfoot{display:none}
  .wrap{padding:var(--s4) var(--s4) var(--s10)}
  .topbar{padding:var(--s3) var(--s4)}
  .picker{grid-template-columns:1fr}
  .kpis{grid-template-columns:1fr 1fr}
}
@media (max-width:480px){
  .kpis{grid-template-columns:1fr}
  .kpi{border-right:0;border-bottom:1px solid var(--border)}
  .kpi:last-child{border-bottom:0}
  .topbar .pill{display:none}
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
const titles={facility:'Facility Workspace',live:'Stock & Rescue',pharmacy:'Pharmacy & Drone',
  radar:'Beds & Clinicians',supply:'Supply & Budget',waste:'Waste & Carbon',ml:'ML Forecast',method:'Methodology'};
function go(id,push){
  const panel=$('#p-'+id); if(!panel) return;
  $$('.panel').forEach(p=>p.classList.toggle('on',p.id==='p-'+id));
  $$('.nav button').forEach(b=>{const on=b.dataset.go===id;
    b.classList.toggle('on',on);b.setAttribute('aria-pressed',on?'true':'false');});
  const c=$('#crumb'); if(c)c.textContent=titles[id]||'MEDINE';
  if(push)history.replaceState(null,'','#'+id);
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

function renderFacility(name){
  if(!fout) return;
  if(FAC_ERROR){ fout.innerHTML=errorState('Facility data failed to load.'); wireRetry(); return; }
  const r=REG[name];
  if(!r){ fout.innerHTML=errorState('No facility named "'+name+'".'); wireRetry(); return; }

  const st=(FAC.stock[name]||[]).slice();
  const soon=st.filter(b=>b[3]>0&&b[3]<=45);
  const exp=st.filter(b=>b[3]<=0).length;
  const val=st.reduce((s,b)=>s+b[4],0), sval=soon.reduce((s,b)=>s+b[4],0);
  const units=st.reduce((s,b)=>s+b[2],0);
  const inb=(FAC.orders||[]).filter(o=>o.to===name).sort((a,b)=>a.d-b.d);
  const out=(FAC.orders||[]).filter(o=>o.fr===name).sort((a,b)=>a.d-b.d);
  const ch=r.ch==='community'?'Community pharmacy':'Hospital pharmacy';

  const kpis='<div class="kpis">'+
    K('On the shelf', esc(ng(st.length))+' batches', esc(ng(units))+' units · '+esc(ng(r.hc))+' sites')+
    K('Value held', usd(val), 'list-price basis','ok')+
    K('Expiring ≤ 45 days', esc(ng(soon.length)),
      usd(sval)+' exposed'+(exp?' · '+esc(ng(exp))+' already expired':''),
      soon.length||exp?'warn':'')+
    K('Transfers', out.length+' out · '+inb.length+' in',
      out.length?'action list below':'nothing queued')+'</div>';

  const famRows=Object.entries(r.fam).map(([k,v])=>
    '<div class="mrow"><span class="cap">'+esc(k)+
    '</span><span class="mv">'+esc(v)+'</span></div>').join('');

  const outRows=out.map(o=>
    '<tr id="out-'+esc(o.bt)+'"><td><b>'+esc(o.it)+'</b><span class="sub">'+esc(o.bt)+'</span></td>'+
    '<td>'+esc(o.to)+'<span class="sub">'+esc(o.tc)+'</span></td>'+
    '<td class="num">'+ng(o.q)+' <span class="unit">'+esc(o.u)+'</span></td>'+
    '<td><span class="chip '+chipf(o.d)+'">'+chipl(o.d)+'</span></td>'+
    '<td class="num">'+usd(o.v)+'</td>'+
    '<td class="num"><button class="mini" type="button" data-dispatch="'+esc(o.bt)+
    '" data-item="'+esc(o.it)+'">Mark dispatched</button></td></tr>').join('')||
    '<tr><td colspan="6"><div class="empty">Nothing to send out — this facility holds no '+
    'expiring stock another region needs.</div></td></tr>';

  const inRows=inb.map(o=>
    '<tr id="in-'+esc(o.bt)+'"><td><b>'+esc(o.it)+'</b><span class="sub">'+esc(o.bt)+'</span></td>'+
    '<td>'+esc(o.fr)+'<span class="sub">'+esc(o.fc)+'</span></td>'+
    '<td class="num">'+ng(o.q)+' <span class="unit">'+esc(o.u)+'</span></td>'+
    '<td><span class="chip '+chipf(o.d)+'">'+chipl(o.d)+'</span></td>'+
    '<td class="num">'+usd(o.v)+'</td>'+
    '<td class="num"><button class="mini" type="button" data-accept="'+esc(o.bt)+
    '" data-item="'+esc(o.it)+'">Accept</button></td></tr>').join('')||
    '<tr><td colspan="6"><div class="empty">Nothing inbound — this facility is not a '+
    'destination on the current plan.</div></td></tr>';

  const stRows=st.map(b=>
    '<tr><td><b>'+esc(b[0])+'</b><span class="sub">'+esc(b[5])+'</span></td>'+
    '<td class="num">'+ng(b[2])+' <span class="unit">'+esc(b[1])+'</span></td>'+
    '<td><span class="chip '+chipf(b[3])+'">'+chipl(b[3])+'</span></td>'+
    '<td class="num">'+usd(b[4])+'</td></tr>').join('')||
    '<tr><td colspan="4"><div class="empty">No batches tracked at this node.</div></td></tr>';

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
    '<button class="btn-secondary mt4" type="button" id="freq">'+
    'Request supply for this gap</button>'+
    '</div>';

  const outTable='<div class="card"><h3>Outgoing transfers — from me</h3>'+
    '<p class="hint">Stock this facility must move before it dies. Mark each one '+
    'dispatched to clear the queue.</p>'+
    '<div class="table-wrap"><table><caption>Outgoing transfers from '+esc(name)+'</caption>'+
    '<thead><tr><th scope="col">medicine</th><th scope="col">send to</th>'+
    '<th scope="col" class="num">units</th><th scope="col">shelf life</th>'+
    '<th scope="col" class="num">value</th><th scope="col"><span class="sub">action</span></th></tr></thead>'+
    '<tbody>'+outRows+'</tbody></table></div></div>';

  const inTable='<div class="card"><h3>Incoming transfers — to me</h3>'+
    '<p class="hint">What the engine has routed here, because this is where it is needed.</p>'+
    '<div class="table-wrap"><table><caption>Incoming transfers to '+esc(name)+'</caption>'+
    '<thead><tr><th scope="col">medicine</th><th scope="col">from</th>'+
    '<th scope="col" class="num">units</th><th scope="col">shelf life</th>'+
    '<th scope="col" class="num">value</th><th scope="col"><span class="sub">action</span></th></tr></thead>'+
    '<tbody>'+inRows+'</tbody></table></div></div>';

  const stockTable='<div class="card"><h3>My stock, by expiry</h3>'+
    '<p class="hint">Everything this facility holds, ordered by which batch dies first.</p>'+
    '<div class="table-wrap"><table><caption>Stock at '+esc(name)+', by expiry</caption>'+
    '<thead><tr><th scope="col">medicine</th><th scope="col" class="num">on hand</th>'+
    '<th scope="col">shelf life</th><th scope="col" class="num">value</th></tr></thead>'+
    '<tbody>'+stRows+'</tbody></table></div></div>';

  const statusSummary = (out.length || inb.length)
    ? `<b>Action summary:</b> ${out.length} outgoing batch${out.length===1?'':'es'} ready to dispatch, ${inb.length} incoming matched, ICU at ${r.icu}%.`
    : `<b>Status:</b> No urgent expiring stock to ship out. ${inb.length} incoming transfer${inb.length===1?'':'s'} queued; ICU at ${r.icu}%.`;

  fout.innerHTML=
    '<div class="fhead"><div class="fhead-main"><p class="eyebrow">'+esc(r.i)+' · '+esc(r.a)+'</p>'+
    '<h2 class="fac-name">'+esc(r.n)+'</h2></div>'+
    '<span class="fbadge '+esc(r.ch)+'">'+ch+'</span>'+
    '<span class="fbadge">'+esc(r.b)+' · '+esc(r.c)+'</span></div>'+
    '<div class="summary-banner"><span>'+statusSummary+'</span>'+
    (out.length?'<span class="chip hot">'+out.length+' urgent dispatch</span>':'<span class="chip ok">Shelf stable</span>')+'</div>'+
    kpis+
    '<div class="act-toast" id="fact" role="status" aria-live="polite" aria-atomic="true"><span id="fact-msg"></span>'+
    '<button class="mini" type="button" id="fact-undo" style="display:none">Undo</button></div>'+
    '<div class="grid2">'+outTable+capCard+'</div>'+
    '<div class="grid2 section">'+stockTable+inTable+'</div>'+
    '<p class="note">Modelled from the synthetic 10Alytics challenge dataset · figures '+
    'match the network board exactly · actions are simulated locally in this browser.</p>';

  wireActions();
  countUp(fout);
}

function wireRetry(){const b=$('#fretry'); if(b)b.addEventListener('click',()=>renderFacility(frSel?frSel.value:''));}

let actionCount=0, lastUndo=null;
function bumpActions(delta){
  actionCount=Math.max(0,actionCount+delta);
  const el=$('#act-count');
  if(el) el.innerHTML='actions <b>'+actionCount+'</b>';
}

function wireActions(){
  const box=$('#fact'), log=$('#fact-msg'), undo=$('#fact-undo');
  const say=(t,fn)=>{
    if(log)log.innerHTML=t;
    if(box)box.classList.add('show');
    lastUndo=fn||null;
    if(undo){ undo.style.display=fn?'inline-flex':'none'; }
  };
  if(undo) undo.addEventListener('click',()=>{
    if(lastUndo){ lastUndo(); lastUndo=null; undo.style.display='none';
      if(log) log.innerHTML='<b>Reverted</b> — last action undone.'; }
  });
  document.querySelectorAll('[data-dispatch]').forEach(b=>b.addEventListener('click',()=>{
    const tr=b.closest('tr'); if(tr)tr.classList.add('done'); b.disabled=true;
    bumpActions(1);
    say('<b>Dispatched</b> — '+esc(b.dataset.item)+' ('+esc(b.dataset.dispatch)+') queued for '+
        esc(REG[frSel.value].n)+'. Stock freed from this shelf.',
        ()=>{ if(tr)tr.classList.remove('done'); b.disabled=false; bumpActions(-1); });
  }));
  document.querySelectorAll('[data-accept]').forEach(b=>b.addEventListener('click',()=>{
    const tr=b.closest('tr'); if(tr)tr.classList.add('done'); b.disabled=true;
    bumpActions(1);
    say('<b>Accepted</b> — '+esc(b.dataset.item)+' ('+esc(b.dataset.accept)+') added to '+
        esc(REG[frSel.value].n)+'. Batch is now on this shelf, not in transit.',
        ()=>{ if(tr)tr.classList.remove('done'); b.disabled=false; bumpActions(-1); });
  }));
  const rq=$('#freq');
  if(rq) rq.addEventListener('click',()=>{
    rq.disabled=true;
    bumpActions(1);
    const r=REG[frSel.value];
    const worst=Object.entries(r.fam).sort((a,b)=>b[1]-a[1])[0];
    say('<b>Request logged</b> — '+esc(r.n)+' is short on '+esc(worst[0])+
        ' capacity; routed to the allocation queue.',
        ()=>{ rq.disabled=false; bumpActions(-1); });
  });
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

/* ---- boot ---- */
function boot(){
  if(reduce){document.querySelectorAll('animateMotion').forEach(e=>e.remove());}
  initFacility();
  initOrb();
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
    ("facility", "Facility workspace",
     '<path d="M4 21V8l8-4 8 4v13" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M12 10v6M9 13h6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>'),
    ("live", "Stock & rescue",
     '<path d="M3 12h4l2 6 4-14 2 8h6" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>'),
    ("pharmacy", "Pharmacy & drone",
     '<path d="M8 3h8v5h5v8h-5v5H8v-5H3V8h5z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>'),
    ("radar", "Beds & clinicians",
     '<circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="12" cy="12" r="3.4" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="12" cy="12" r="1.4" fill="currentColor"/>'),
    ("supply", "Supply & budget",
     '<path d="M4 20V9m5 11V4m5 16v-7m5 7V7" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>'),
    ("waste", "Waste & carbon",
     '<path d="M12 3c4 5 6 8 6 11a6 6 0 01-12 0c0-3 2-6 6-11z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>'),
    ("ml", "ML forecast",
     '<path d="M4 17l5-5 4 3 7-8" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><circle cx="20" cy="7" r="1.8" fill="currentColor"/>'),
    ("method", "Methodology",
     '<path d="M4 6h16M4 12h10M4 18h16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>'),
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
<title>MEDINE — facility board &amp; network</title>
<meta name="description" content="MEDINE is a healthcare liquidity and dispatch board: it finds the medicine, beds and clinicians about to go to waste, and moves each one to where it is needed — hospital pharmacy, community pharmacy and drone last-mile included.">
<meta name="theme-color" content="#f4f1ea">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 44 44'><rect width='44' height='44' rx='10' fill='%23fbf9f4'/><path d='M22 11v22M11 22h22' stroke='%230f766e' stroke-width='4.2' stroke-linecap='round'/></svg>">
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<div class="shell">
<aside class="rail" aria-label="Primary">
  <a class="brand" href="index.html" aria-label="MEDINE home">{LOGO}
    <span class="brand-text"><b>MEDINE</b><small>Liquidity &amp; dispatch</small></span></a>
  <nav class="nav" aria-label="Sections">{nav_html}</nav>
  <p class="railfoot">212 regions · 32 countries<br>as of 28 Nov 2026</p>
</aside>

<div class="main">
<header class="topbar">
  <span class="crumb" id="crumb">Facility Workspace</span>
  <span class="sp"></span>
  <span class="pill" id="act-count">actions <b>0</b></span>
  <span class="pill">scan window <b>45 d</b></span>
  <span class="pill" id="clock"></span>
  <a class="btn-secondary btn" href="index.html">← Site</a>
  <a class="btn-secondary btn" href="MEDINE_deck.pdf">Deck</a>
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
    <p class="eyebrow">Network dispatch · live</p>
    <h1 id="live-h1">Active dispatch board</h1>
    <p class="lede">Expiring pharmacy batches, idle bed capacity, and clinician shift matches across 212 regions.</p>
  </div></div>

  <div class="hero">
    <div>
      <h2>Dispatch queue &amp; routing</h2>
      <p>FEFO 45-day stock scanner, regional bed pairings, and clinician shift coverage.</p>
      <p class="mt3">
        <button class="btn-primary" type="button" data-go="facility">Go to my facility</button></p>
    </div>
    <canvas id="orb" aria-hidden="true"></canvas>
  </div>

  <h2 class="section-title">By the numbers</h2>
  <div class="kpis" role="group" aria-label="Key figures">{LIVE_KPIS}</div>

  <section class="section" aria-labelledby="live-rescue">
    <h2 id="live-rescue" class="section-title">Rescue board</h2>
    <div class="card">
      <h3>Expiring stock routed to the region that needs it</h3>
      <p class="hint">Ordered by which batch dies first, never by which pile is biggest.
      Destinations are scored <span class="mono accent">level_z + surge_z</span> inside the
      batch's own clinical family.</p>
      <div class="search-bar" style="margin-top:var(--s3)">
        <input class="search-input" type="search" id="live-q" placeholder="Filter rescue orders by medicine, region, or country…" aria-label="Filter rescue orders">
      </div>
      <div class="table-wrap"><table>
        <caption>Rescue board — expiring stock routed to the region that needs it</caption>
        <thead><tr><th scope="col">medicine</th><th scope="col">held at</th>
        <th scope="col"><span class="sub">route</span></th><th scope="col">send to</th>
        <th scope="col" class="num">units</th><th scope="col">shelf life</th>
        <th scope="col" class="num">value</th></tr></thead>
        <tbody id="live-tbody">{order_rows(top_orders)}</tbody>
      </table></div>
      <p class="note">Model output over the synthetic 10Alytics challenge dataset
      (2018–2024, 32 countries, 212 fictional regions). Not real-world evidence.</p>
    </div>
  </section>

  <section class="section" aria-labelledby="live-doing">
    <h2 id="live-doing" class="section-title">What the board is doing</h2>
    <div class="card">
      <p class="hint">Three failure modes, one engine.</p>
      <ul class="list">
        <li><span class="accent">Medicine</span> expires on a shelf 20 km from the ward
          that needs it.</li>
        <li><span class="warn">Beds</span> sit empty while the next region turns patients
          away.</li>
        <li><span class="danger">Clinicians</span> are off duty, 18 minutes from a full
          department.</li>
      </ul>
      <p class="note">148 orders emitted · 125,100 units moved · 11 cross-border.
      Every one is a visibility failure, not a shortage.</p>
    </div>
  </section>
  <p class="panel-status" role="status">Live board loaded · 148 orders · 212 regions.</p>
</section>

<!-- ================= PHARMACY ================= -->
<section class="panel" id="p-pharmacy" aria-labelledby="pharmacy-h1">
  <div class="head"><div>
    <p class="eyebrow">Pharmacy channel · where medicine actually sits</p>
    <h1 id="pharmacy-h1">Hospital and community pharmacy, in one network.</h1>
    <p class="lede">A hospital-only view sees the ward fridge. It misses the community
    shelf, where most dispensable stock waits — and expires. MEDINE treats every pharmacy
    as a node: stock in, demand out, drone for the last mile.</p>
  </div></div>

  <div class="seg" role="tablist" aria-label="Pharmacy channel">
    <button class="on" type="button" role="tab" data-seg="hospital"
      aria-selected="true">Hospital pharmacy</button>
    <button type="button" role="tab" data-seg="community"
      aria-selected="false">Community pharmacy</button>
  </div>
  <p class="panel-status" id="pharmacy-status" role="status" aria-live="polite"></p>

  <div class="ph on" id="ph-hospital" role="tabpanel">
    <h2 class="section-title">Hospital pharmacy</h2>
    <div class="kpis" role="group" aria-label="Hospital pharmacy figures">
      {kpi("Stockholding sites", n(CH["hospital"]["sites"]), f'{CH["hospital"]["regions"]} regions · metropolitan + urban')}
      {kpi("Batches on the shelf", n(CH["hospital"]["batches"]), f'{n(CH["hospital"]["units"])} units tracked')}
      {kpi("Expiring ≤ 45 days", n(CH["hospital"]["soon"]), usd(CH["hospital"]["soon_value"]) + " exposed", "warn")}
      {kpi("Shelf value at risk", usd(CH["hospital"]["value"]), "list-price basis", "ok")}
    </div>
    <div class="card"><h3>Nearest-expiry stock, hospital pharmacy</h3>
      <p class="hint">Ranked by value at risk. Each row is a dispatch candidate, not a write-off.</p>
      <div class="table-wrap"><table>
        <caption>Nearest-expiry stock, hospital pharmacy</caption>
        <thead><tr><th scope="col">medicine</th><th scope="col">node</th>
        <th scope="col" class="num">on hand</th><th scope="col">shelf life</th>
        <th scope="col" class="num">value</th></tr></thead>
        <tbody>{pharm_table("hospital")}</tbody></table></div></div>
  </div>

  <div class="ph" id="ph-community" role="tabpanel">
    <h2 class="section-title">Community pharmacy</h2>
    <div class="kpis" role="group" aria-label="Community pharmacy figures">
      {kpi("Stockholding sites", n(CH["community"]["sites"]), f'{CH["community"]["regions"]} regions · rural + mixed')}
      {kpi("Batches on the shelf", n(CH["community"]["batches"]), f'{n(CH["community"]["units"])} units tracked')}
      {kpi("Expiring ≤ 45 days", n(CH["community"]["soon"]), usd(CH["community"]["soon_value"]) + " exposed", "warn")}
      {kpi("Shelf value at risk", usd(CH["community"]["value"]), "list-price basis", "ok")}
    </div>
    <div class="card"><h3>Nearest-expiry stock, community pharmacy</h3>
      <p class="hint">The shelf a hospital dashboard never sees. Same engine, same routing rules.</p>
      <div class="table-wrap"><table>
        <caption>Nearest-expiry stock, community pharmacy</caption>
        <thead><tr><th scope="col">medicine</th><th scope="col">node</th>
        <th scope="col" class="num">on hand</th><th scope="col">shelf life</th>
        <th scope="col" class="num">value</th></tr></thead>
        <tbody>{pharm_table("community")}</tbody></table></div></div>
  </div>

  <section class="section" aria-labelledby="drone-h">
    <h2 id="drone-h" class="section-title">Drone last-mile</h2>
    <div class="card">
      <h3>When a van is too slow</h3>
      <p class="hint">A batch that dies in days and a clinic two hours away by road is not a
      procurement problem. For small, time-critical payloads the last mile goes by drone;
      the engine prices the alternative and only flies when it beats the write-off.</p>
      <div class="grid3 stretch">{DRONE_CARDS}</div>
      <p class="note">Drone legs are a modelled option in this build: payload, range and ETA
      are illustrative, not a live flight plan.</p>
    </div>
  </section>
  <p class="panel-status" role="status">Pharmacy channel loaded.</p>
</section>

<!-- ================= RADAR ================= -->
<section class="panel" id="p-radar" aria-labelledby="radar-h1">
  <div class="head"><div>
    <p class="eyebrow">Capacity · 212 regions</p>
    <h1 id="radar-h1">Regional bed capacity radar</h1>
    <p class="lede">Plot every region by capacity against demand. The critical are not
    everywhere the idle are — <span class="accent">0 countries hold both</span> — so the fix
    is a movement plan, not a building programme.</p>
  </div></div>

  <h2 class="section-title">At a glance</h2>
  <div class="kpis" role="group" aria-label="Capacity figures">{RADAR_KPIS}</div>

  <div class="grid2 section">
    <div class="card"><h3>Demand vs capacity, every region</h3>
      <p class="hint">Above the diagonal: demand outruns capacity. Below: beds sit idle.</p>
      <div class="plot" role="img" aria-label="Scatter of 212 regions: capacity vs demand.
        52 critical, 57 idle, 103 balanced."><div class="diag"></div>{SUP_PTS}</div>
      <div class="legend">
        <span><i class="danger-dot"></i>Critical 52</span>
        <span><i class="ok-dot"></i>Idle 57</span>
        <span><i class="muted-dot"></i>Balanced 103</span></div>
    </div>
    <div class="card"><h3>Cross-border pairings</h3>
      <p class="hint">Each one sends spare beds where the need is highest.</p>
      <ul class="list">{PAIR_ROWS}</ul></div>
  </div>
  <p class="panel-status" role="status">Beds &amp; radar loaded · 24 pairings.</p>
</section>

<!-- ================= SUPPLY ================= -->
<section class="panel" id="p-supply" aria-labelledby="supply-h1">
  <div class="head"><div>
    <p class="eyebrow">Supply &amp; procurement · allocation</p>
    <h1 id="supply-h1">Supply &amp; budget allocation</h1>
    <p class="lede">MEDINE re-optimises the spend: rank every region by marginal return,
    buy the cheapest capacity first, and cost the whole gap line by line.</p>
  </div></div>

  <h2 class="section-title">The re-optimised allocation</h2>
  <div class="kpis" role="group" aria-label="Supply figures">{SUPPLY_KPIS}</div>

  <div class="grid2 section">
    <div class="card"><h3>Lowest cost per patient first</h3>
      <p class="hint">The cheapest capacity is bought before the dearest — the opposite of
      an equal-split budget.</p>
      <ul class="list">{BUD_ROWS}</ul></div>
    <div class="card"><h3>The three lanes</h3>
      <p class="hint">Every dollar is spent in the order that removes the most waste.</p>
      <ul class="list">
        <li><span class="accent">Don't waste</span> first — move stock that already exists.
          Costs a phone call, not a purchase order.</li>
        <li><span class="warn">Don't build</span> second — re-route patients to idle
          capacity before pouring concrete.</li>
        <li><span class="danger">Don't buy</span> last — only then procure, and only the
          residual the first two lanes could not absorb.</li>
      </ul></div>
  </div>
  <p class="panel-status" role="status">Supply &amp; budget loaded.</p>
</section>

<!-- ================= WASTE ================= -->
<section class="panel" id="p-waste" aria-labelledby="waste-h1">
  <div class="head"><div>
    <p class="eyebrow">Environment · cited emission factors</p>
    <h1 id="waste-h1">Avoidable bed-days &amp; emissions</h1>
    <p class="lede">Avoidable bed-days become cost and carbon through two published
    factors. The range is the honest part: it is a stated model, not a measurement.</p>
  </div></div>

  <h2 class="section-title">Emissions &amp; totals</h2>
  <div class="grid2">
    <div class="card"><h3>Emissions per bed-day</h3>
      <p class="hint">Low-intensity ward vs intensive care.</p>
      {bars()}</div>
    <div class="card"><h3>What it adds up to, per year</h3>
      <p class="big-num accent mono">30.0–70.8 Mt</p>
      <p class="klabel">CO₂e avoided each year</p>
      <ul class="list">
        <li><span>avoidable bed-days</span><span class="mono">791M</span></li>
        <li><span>avoidable cost</span><span class="mono">$632.5bn</span></li>
        <li><span>per 1,000 population</span><span class="mono">160.4 d</span></li>
        <li><span>cited factors</span><span class="mono">2 of them</span></li>
      </ul>
      <p class="note">No environmental columns exist in the dataset. Every figure here is a
      stated model with its source in SOURCES.md.</p></div>
  </div>

  <section class="section" aria-labelledby="waste-shock">
    <h2 id="waste-shock" class="section-title">Every country against the shared shock</h2>
    <div class="card">
      <p class="hint">Emergency 4-hour compliance, pre-pandemic to post. The common shock is
      the same for all 32; only the residual is a management number.</p>
      <div class="strip" role="img" aria-label="32 countries vs common shock
        {float(HEAD['common_ed_shock']):+.2f}"><div class="shock"
        style="left:{(float(HEAD['common_ed_shock']) - dmin) / (dmax - dmin) * 100:.1f}%">
        <span>common shock {float(HEAD['common_ed_shock']):+.2f}</span></div>{DEC_DOTS}</div>
      <div class="legend"><span><i class="danger-dot"></i>fell further than the pack</span>
      <span><i class="ok-dot"></i>held up better</span></div></div>
  </section>
  <p class="panel-status" role="status">Waste &amp; environment loaded.</p>
</section>

<!-- ================= ML FORECAST ================= -->
<section class="panel" id="p-ml" aria-labelledby="ml-h1">
  <div class="head"><div>
    <p class="eyebrow">Predictive ML · scikit-learn</p>
    <h1 id="ml-h1">Forecast elective-wait pressure before the queue backs up.</h1>
    <p class="lede">Trained on 5,936 country-quarters with an honest 20% held-out split and
    5-fold out-of-fold cross-validation. HistGradientBoosting reaches <span class="accent">R² 0.805</span>
    vs 0.414 for linear regression.</p>
  </div></div>

  <h2 class="section-title">Holdout &amp; cross-validation benchmarks</h2>
  <div class="kpis" role="group" aria-label="ML engine metrics">{ML_KPIS}</div>

  <div class="grid2 section">
    <div class="card"><h3>Model comparison (held-out 20% · n=1,188)</h3>
      <p class="hint">Honest evaluation against naive mean and linear baselines.</p>
      <div class="mlist">{ML_MODELS_HTML}</div></div>
    <div class="card"><h3>Top held-out permutation drivers (Δ R²)</h3>
      <p class="hint">Measured by permuting each feature on the held-out test slice.</p>
      <div class="mlist">{ML_IMPS_HTML}</div></div>
  </div>
  <p class="note">{ML.get("note", "")}</p>
  <p class="panel-status" role="status">ML forecast loaded.</p>
</section>

<!-- ================= METHOD ================= -->
<section class="panel" id="p-method" aria-labelledby="method-h1">
  <div class="head"><div>
    <p class="eyebrow">Method · three steps, then a dispatch</p>
    <h1 id="method-h1">Scoring &amp; dispatch methodology</h1>
    <p class="lede">Common pandemic shock separated from country-specific residuals before scoring destinations.</p>
  </div></div>

  <h2 class="section-title">How MEDINE scores</h2>
  <div class="steps">
    <div class="step"><p class="sn">01</p><h3>The common shock</h3>
      <code>shock = median(Δ) across all 32 countries</code>
      <p>−10.72 points, every country, no exceptions. This is the pandemic, not a
      management failure.</p></div>
    <div class="step"><p class="sn">02</p><h3>The residual</h3>
      <code>residual = own Δ − the shock</code>
      <p>A raw −13.0 fall is not actionable. A +7.0 residual is — it is the part a board
      can actually move.</p></div>
    <div class="step"><p class="sn">03</p><h3>The destination score</h3>
      <code>score = need + Δneed, per clinical family</code>
      <p>Scored inside the medicine's own family. Insulin never competes with morphine for
      a destination.</p></div>
  </div>

  <section class="section" aria-labelledby="method-acts">
    <h2 id="method-acts" class="section-title">Then the engine acts</h2>
    <div class="card">
      <p class="hint">Same inputs, three operational outputs.</p>
      <div class="grid3">
        <div><p class="klabel accent">Dispatch</p><p class="muted">148 orders across hospital
          and community pharmacy, 11 cross-border, drone for the urgent last mile.</p></div>
        <div><p class="klabel warn">Capacity</p><p class="muted">24 bed pairings and 31
          clinician shifts, matched by travel time.</p></div>
        <div><p class="klabel danger">Budget</p><p class="muted">A costed, line-by-line
          plan that closes the gap for 0.108% of the avoidable cost.</p></div>
      </div>
      <p class="note">Modelled from the synthetic 10Alytics challenge dataset · not
      real-world evidence · every external value cited.</p></div>
  </section>
  <p class="panel-status" role="status">Method loaded.</p>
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
    for d in (SITE, DOCS):
        d.mkdir(exist_ok=True)
        out = d / "app.html"
        out.write_text(html, encoding="utf-8")
        print(f"wrote {out}  ({out.stat().st_size / 1024:,.0f} KB)")


if __name__ == "__main__":
    main()
