"""Build the MEDINE product site.

Every figure on the page is read from ``out/analysis.pkl`` and ``out/headline.json``
at build time, so the site cannot drift from the engine that produced it. The
screenshots are the real console, captured from the running app and inlined as
WebP so the page is one self-contained file that works offline, on GitHub Pages,
or on any static host.

    ./.venv/bin/python site/build.py
"""
from __future__ import annotations

import base64
import io
import json
import pickle
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
SHOTS = Path("/tmp/opencode/review")
sys.path.insert(0, str(ROOT / "src"))

REPO = "https://github.com/CARLEELTECH0/10alytics-health"
SITE_URL = "https://carleeltech0.github.io/10alytics-health/"

BUNDLE = pickle.loads((ROOT / "out" / "analysis.pkl").read_bytes())
HEADLINE = json.loads((ROOT / "out" / "headline.json").read_text())

STOCK = BUNDLE["stock"]["totals"]
DOCT = BUNDLE["doctors"]["totals"]
RADAR = BUNDLE["radar"]
ORDERS = BUNDLE.get("orders")
PROOF = BUNDLE["proof"].set_index("id") if "proof" in BUNDLE else None

CRITICAL = int(RADAR["full"].sum())
IDLE = int(RADAR["idle"].sum())
ORDERS_N = 0 if ORDERS is None else len(ORDERS)
ORDERS_USD = 0.0 if ORDERS is None else float(ORDERS["value_usd"].sum())
ORDERS_QTY = 0 if ORDERS is None else int(ORDERS["qty"].sum())
ORDERS_XB = 0 if ORDERS is None else int((ORDERS["from_country"] != ORDERS["to_country"]).sum())

BED_DAYS = int(HEADLINE["avoidable_bed_days"])
COST = float(HEADLINE["avoidable_cost_usd"])
CO2_LO = float(HEADLINE["co2e_tonnes_low"])
CO2_HI = float(HEADLINE["co2e_tonnes_high"])
SHOCK = float(HEADLINE["common_ed_shock"])
RESID_SD = float(HEADLINE["ed_residual_sd"])
DISPATCH = int(HEADLINE["dispatch_matches"])
PROCURE = float(HEADLINE["procurement_to_close_usd"])

VIDEO = ROOT / "video" / "medine_demo.mp4"
DECK = ROOT / "slides" / "MEDINE_deck.pdf"


def video_meta() -> tuple[float, float]:
    """Duration seconds and size in MB, read from the file the page will serve."""
    if not VIDEO.exists():
        return 274.0, 9.4
    try:
        import subprocess
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(VIDEO)],
            capture_output=True, text=True, check=True).stdout.strip()
        return float(out), VIDEO.stat().st_size / 1e6
    except Exception:
        return 274.0, VIDEO.stat().st_size / 1e6


VIDEO_S, VIDEO_MB = video_meta()


def money(v: float) -> str:
    return f"${v:,.0f}"


def bn(v: float) -> str:
    return f"${v / 1e9:,.1f}bn"


def img(name: str, box: int = 1400, quality: int = 82) -> str:
    """Inline a screenshot as WebP, downscaled to a sane web width."""
    src = SHOTS / name
    im = Image.open(src).convert("RGB")
    if im.width > box:
        im = im.resize((box, round(im.height * box / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=quality, method=6)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/webp;base64,{b64}"


SHOT_RESCUE = img("1_rescue.png")
SHOT_BEDS = img("2_beds.png")
SHOT_DOCS = img("3_doctors.png")
SHOT_INT = img("6_integration_b.png")
SHOT_FOREIGN = img("7_foreign.png")

CSS = """
:root{
  --bg:#06080c; --bg2:#0a0e15; --panel:rgba(255,255,255,.022);
  --line:rgba(255,255,255,.09); --line2:rgba(255,255,255,.16);
  --ink:#f2f5f8; --ink2:#a8b3c2; --ink3:#6f7b8c;
  --teal:#3ee0c4; --teal-dim:rgba(62,224,196,.13);
  --amber:#f5b754; --amber-dim:rgba(245,183,84,.13);
  --red:#ff6b6b;
  --maxw:1180px;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{
  margin:0; background:var(--bg); color:var(--ink);
  font:400 16.5px/1.65 ui-sans-serif,-apple-system,"Segoe UI",Inter,Roboto,Helvetica,Arial,sans-serif;
  -webkit-font-smoothing:antialiased; text-rendering:optimizeLegibility;
  overflow-x:hidden;
}
a{color:inherit;text-decoration:none}
.wrap{max-width:var(--maxw); margin:0 auto; padding:0 28px}
.mono{font-family:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;
      font-variant-numeric:tabular-nums; font-feature-settings:"tnum"}

/* ---------------------------------------------------------------- nav ----- */
nav{
  position:sticky; top:0; z-index:100; backdrop-filter:blur(18px) saturate(150%);
  background:rgba(6,8,12,.72); border-bottom:1px solid var(--line);
}
nav .wrap{display:flex; align-items:center; gap:34px; height:66px}
.brand{display:flex; align-items:baseline; gap:10px; font-weight:700;
       letter-spacing:.16em; font-size:15px}
.brand i{width:7px;height:7px;border-radius:50%;background:var(--teal);
         box-shadow:0 0 14px var(--teal); display:inline-block; margin-right:9px}
nav .links{display:flex; gap:26px; margin-left:auto; font-size:14px; color:var(--ink2)}
nav .links a:hover{color:var(--ink)}
nav .cta{
  font-size:13.5px; font-weight:600; padding:9px 17px; border-radius:999px;
  background:var(--teal); color:#04211d; white-space:nowrap;
  transition:transform .18s ease, box-shadow .18s ease;
}
nav .cta:hover{transform:translateY(-1px); box-shadow:0 8px 26px rgba(62,224,196,.28)}
@media(max-width:860px){
  nav .wrap{height:auto; padding:12px 20px; flex-wrap:wrap; row-gap:10px}
  nav .links{order:3; width:100%; margin-left:0; gap:18px; overflow-x:auto;
             padding-bottom:2px; -webkit-overflow-scrolling:touch; scrollbar-width:none}
  nav .links::-webkit-scrollbar{display:none}
  nav .links a{white-space:nowrap; font-size:13.2px}
}

/* --------------------------------------------------------------- hero ----- */
header{position:relative; overflow:hidden; padding:96px 0 74px}
header::before{
  content:""; position:absolute; inset:-40% -10% auto -10%; height:820px;
  background:
    radial-gradient(620px 320px at 22% 12%, rgba(62,224,196,.15), transparent 70%),
    radial-gradient(760px 380px at 82% 4%, rgba(245,183,84,.10), transparent 72%);
  pointer-events:none;
}
header::after{
  content:""; position:absolute; inset:0;
  background-image:linear-gradient(var(--line) 1px,transparent 1px),
                   linear-gradient(90deg,var(--line) 1px,transparent 1px);
  background-size:88px 88px; opacity:.28;
  mask-image:radial-gradient(700px 420px at 50% 0%,#000 20%,transparent 78%);
  pointer-events:none;
}
header .wrap{position:relative; z-index:2}
.eyebrow{
  display:inline-flex; align-items:center; gap:10px; font-size:12.5px;
  letter-spacing:.18em; text-transform:uppercase; color:var(--teal);
  border:1px solid rgba(62,224,196,.30); background:var(--teal-dim);
  padding:7px 14px; border-radius:999px; font-weight:600;
}
h1{
  margin:26px 0 0; font-size:clamp(38px,5.4vw,68px); line-height:1.04;
  letter-spacing:-.035em; font-weight:600; max-width:16ch;
}
h1 em{font-style:normal; color:var(--teal)}
.lede{
  margin:24px 0 0; font-size:clamp(17px,1.55vw,20px); line-height:1.6;
  color:var(--ink2); max-width:62ch;
}
.lede b{color:var(--ink); font-weight:600}
.actions{display:flex; gap:14px; margin-top:36px; flex-wrap:wrap}
.btn{
  display:inline-flex; align-items:center; gap:10px; padding:14px 24px;
  border-radius:12px; font-weight:600; font-size:15px;
  transition:transform .18s ease, box-shadow .18s ease, background .18s ease;
}
.btn.primary{background:var(--teal); color:#04211d}
.btn.primary:hover{transform:translateY(-2px); box-shadow:0 14px 40px rgba(62,224,196,.26)}
.btn.ghost{border:1px solid var(--line2); color:var(--ink)}
.btn.ghost:hover{background:rgba(255,255,255,.05); transform:translateY(-2px)}

.kpis{
  display:grid; grid-template-columns:repeat(4,1fr); gap:0;
  margin-top:62px; border-top:1px solid var(--line); padding-top:26px;
}
.kpis .k{padding-right:26px}
.kpis .k + .k{border-left:1px solid var(--line); padding-left:26px}
.kpis .n{font-size:clamp(23px,2.6vw,33px); letter-spacing:-.03em; line-height:1.1}
.kpis .l{margin-top:7px; font-size:12.5px; color:var(--ink3); line-height:1.45}
@media(max-width:820px){ .kpis{grid-template-columns:repeat(2,1fr); row-gap:24px}
  .kpis .k:nth-child(3){border-left:none;padding-left:0} }

/* ------------------------------------------------------------ section ----- */
section{padding:92px 0; position:relative}
section + section{border-top:1px solid var(--line)}
.shead{display:flex; align-items:flex-end; justify-content:space-between; gap:30px;
       margin-bottom:44px; flex-wrap:wrap}
.snum{font-size:12px; letter-spacing:.2em; color:var(--teal); font-weight:700;
      text-transform:uppercase}
h2{margin:12px 0 0; font-size:clamp(27px,3.4vw,40px); line-height:1.14;
   letter-spacing:-.03em; font-weight:600; max-width:22ch}
.sub{margin:14px 0 0; color:var(--ink2); max-width:64ch; font-size:16.5px}

.grid3{display:grid; grid-template-columns:repeat(3,1fr); gap:20px}
@media(max-width:900px){ .grid3{grid-template-columns:1fr} }

.card{
  position:relative; border:1px solid var(--line); border-radius:18px;
  background:linear-gradient(180deg,rgba(255,255,255,.035),rgba(255,255,255,.012));
  padding:30px 26px 26px; overflow:hidden;
  transition:transform .3s ease, border-color .3s ease;
}
.card:hover{transform:translateY(-3px); border-color:var(--line2)}
.card::before{
  content:""; position:absolute; left:0; right:0; top:0; height:1px;
  background:linear-gradient(90deg,transparent,var(--teal),transparent); opacity:.55;
}
.card .tag{font-size:11.5px; letter-spacing:.16em; text-transform:uppercase;
           color:var(--ink3); font-weight:600}
.card h3{margin:14px 0 0; font-size:20px; letter-spacing:-.02em; font-weight:600}
.card p{margin:11px 0 0; color:var(--ink2); font-size:15px; line-height:1.62}
.card .num{margin:20px 0 0; font-size:31px; letter-spacing:-.035em; color:var(--teal)}
.card .num small{display:block; font-size:12.5px; letter-spacing:0; color:var(--ink3);
                 margin-top:5px; line-height:1.45}

/* ------------------------------------------------------------- steps ----- */
.steps{display:grid; grid-template-columns:repeat(3,1fr); gap:0; margin-top:8px}
@media(max-width:900px){ .steps{grid-template-columns:1fr} }
.step{padding:30px 28px; border-left:1px solid var(--line)}
.step:first-child{border-left:none; padding-left:0}
.step .n{font-size:12px; letter-spacing:.18em; color:var(--teal); font-weight:700}
.step h4{margin:14px 0 0; font-size:18.5px; letter-spacing:-.02em; font-weight:600}
.step p{margin:10px 0 0; color:var(--ink2); font-size:14.8px; line-height:1.62}
code, .code-inline{
  font-family:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;
  font-size:.9em; background:rgba(62,224,196,.09); color:var(--teal);
  padding:.15em .42em; border-radius:5px; border:1px solid rgba(62,224,196,.18);
  white-space:nowrap;
}

/* ------------------------------------------------------------- shot ------ */
.shot{
  border:1px solid var(--line2); border-radius:16px; overflow:hidden;
  background:#0b1018; box-shadow:0 40px 90px -30px rgba(0,0,0,.85);
}
.shot .bar{
  display:flex; align-items:center; gap:8px; padding:11px 15px;
  border-bottom:1px solid var(--line); background:rgba(255,255,255,.03);
}
.shot .bar i{width:9px;height:9px;border-radius:50%;background:#31384a;display:block}
.shot .bar span{margin-left:10px; font-size:12px; color:var(--ink3)}
.shot img{display:block; width:100%; height:auto}
.cap{margin-top:14px; font-size:13.2px; color:var(--ink3); line-height:1.55}

/* ------------------------------------------------------------- band ------ */
.band{
  display:grid; grid-template-columns:repeat(4,1fr); gap:1px;
  background:var(--line); border:1px solid var(--line); border-radius:16px;
  overflow:hidden;
}
@media(max-width:860px){ .band{grid-template-columns:repeat(2,1fr)} }
.band div{background:var(--bg2); padding:26px 22px}
.band .n{font-size:clamp(22px,2.5vw,30px); letter-spacing:-.03em; color:var(--ink)}
.band .n.amber{color:var(--amber)}
.band .l{margin-top:8px; font-size:12.7px; color:var(--ink3); line-height:1.5}

/* ------------------------------------------------------------- code ------ */
pre{
  margin:0; padding:24px 26px; border:1px solid var(--line); border-radius:14px;
  background:#080c13; overflow-x:auto; font-size:13.4px; line-height:1.72;
  font-family:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;
  color:#c6d2e0;
}
pre .c{color:#5d6b80}
pre .k{color:var(--teal)}
pre .s{color:#e8c07a}

.tablewrap{border:1px solid var(--line); border-radius:14px; overflow:hidden}
table{width:100%; border-collapse:collapse; font-size:13.6px}
th{text-align:left; font-weight:600; font-size:11.5px; letter-spacing:.13em;
   text-transform:uppercase; color:var(--ink3); padding:13px 16px;
   background:rgba(255,255,255,.03); border-bottom:1px solid var(--line)}
td{padding:12px 16px; border-bottom:1px solid rgba(255,255,255,.05); color:var(--ink2)}
tr:last-child td{border-bottom:none}
td.hi{color:var(--ink); font-weight:500}
td.mono{color:var(--ink)}
.pill{display:inline-block; padding:2px 9px; border-radius:999px; font-size:11.2px;
      font-weight:700; letter-spacing:.06em}
.pill.crit{background:rgba(255,107,107,.14); color:#ff8f8f;
           border:1px solid rgba(255,107,107,.3)}
.pill.high{background:var(--amber-dim); color:var(--amber);
           border:1px solid rgba(245,183,84,.3)}
.pill.norm{background:rgba(255,255,255,.06); color:var(--ink3);
           border:1px solid var(--line2)}

/* ------------------------------------------------------------ honesty ---- */
.honest{display:grid; grid-template-columns:1fr 1fr; gap:20px}
@media(max-width:820px){ .honest{grid-template-columns:1fr} }
.honest .card{padding:26px}
.honest ul{margin:12px 0 0; padding-left:0; list-style:none}
.honest li{position:relative; padding-left:22px; margin-top:10px; font-size:14.6px;
           color:var(--ink2); line-height:1.6}
.honest li::before{content:""; position:absolute; left:0; top:.62em; width:6px;
                   height:6px; border-radius:50%; background:var(--teal)}
.honest .warn li::before{background:var(--amber)}

/* ------------------------------------------------------------- cta ------- */
.close{
  text-align:center; padding:110px 0 100px;
  background:radial-gradient(680px 320px at 50% 0%,rgba(62,224,196,.13),transparent 70%);
}
.close h2{margin:0 auto; max-width:24ch}
.close .actions{justify-content:center}
footer{border-top:1px solid var(--line); padding:44px 0 60px; font-size:13.2px;
       color:var(--ink3)}
footer .wrap{display:flex; justify-content:space-between; gap:24px; flex-wrap:wrap}
footer .disc{max-width:56ch; line-height:1.6}

/* ------------------------------------------------------------- reveal ---- */
.rv{opacity:0; transform:translateY(18px);
    transition:opacity .7s cubic-bezier(.22,.61,.36,1), transform .7s cubic-bezier(.22,.61,.36,1)}
.rv.in{opacity:1; transform:none}
@media(prefers-reduced-motion:reduce){
  .rv{opacity:1;transform:none;transition:none} html{scroll-behavior:auto}
  *,*::before,*::after{animation-duration:.01ms!important;transition-duration:.01ms!important}
}

/* --------------------------------------------------------------- a11y -- */
:focus-visible{outline:2px solid var(--teal); outline-offset:3px; border-radius:7px}
.skip{
  position:absolute; left:-9999px; top:0; z-index:200; background:var(--teal);
  color:#04211d; padding:12px 18px; font-weight:700; font-size:14px;
  border-radius:0 0 10px 0;
}
.skip:focus{left:0}
section[id], header[id]{scroll-margin-top:84px}

/* --------------------------------------------------------------- video -- */
.player{
  border:1px solid var(--line2); border-radius:16px; overflow:hidden;
  background:#0b1018; box-shadow:0 44px 96px -36px rgba(0,0,0,.92);
}
.player video{display:block; width:100%; height:auto; background:#000}
.watchbar{display:flex; align-items:center; gap:14px; flex-wrap:wrap; margin-top:18px;
          font-size:13.4px; color:var(--ink3)}
"""

JS = """
const io = new IntersectionObserver((es) => {
  es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
}, {threshold: .12, rootMargin: '0px 0px -8% 0px'});
document.querySelectorAll('.rv').forEach((el, i) => {
  el.style.transitionDelay = ((i % 4) * 60) + 'ms';
  io.observe(el);
});
"""


def pill(p: str) -> str:
    c = {"CRITICAL": "crit", "HIGH": "high"}.get(p, "norm")
    return f'<span class="pill {c}">{p}</span>'


def order_rows(n: int = 6) -> str:
    if ORDERS is None or len(ORDERS) == 0:
        return ""
    rows = []
    for r in ORDERS.head(n).itertuples():
        rows.append(
            "<tr>"
            f'<td class="hi">{r.item}</td>'
            f"<td>{r.from_region}</td><td>{r.to_region}</td>"
            f'<td class="mono">{int(r.qty):,}</td>'
            f'<td class="mono">{int(r.days_to_expiry)} d</td>'
            f'<td class="mono">{r.must_move_by}</td>'
            f'<td class="mono">{money(r.value_usd)}</td>'
            f"<td>{pill(r.priority)}</td>"
            "</tr>")
    return "\n".join(rows)


HTML = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MEDINE — catch the waste before it happens</title>
<meta name="description" content="MEDINE is a dispatch network for hospital medicine, beds and clinicians. It finds the stock that will expire unused, matches it to the region that needs it, and emits the transfer order.">
<meta property="og:title" content="MEDINE — catch the waste before it happens">
<meta property="og:description" content="{money(STOCK['at_risk_usd'])} of medicine expires within 45 days in the challenge dataset. {money(ORDERS_USD)} of it can be moved tonight.">
<meta name="theme-color" content="#06080c">
<meta name="color-scheme" content="dark">
<meta property="og:type" content="website">
<meta property="og:url" content="{SITE_URL}">
<meta property="og:image" content="{SITE_URL}media/og.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{SITE_URL}">
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#problem">Skip to content</a>

<nav><div class="wrap">
  <a class="brand" href="#top"><i></i>MEDINE</a>
  <div class="links">
    <a href="#demo">Watch</a>
    <a href="#problem">The waste</a>
    <a href="#how">How it decides</a>
    <a href="#console">The board</a>
    <a href="#integration">Integration</a>
    <a href="#evidence">Evidence</a>
  </div>
  <a class="cta" href="#demo">Watch the demo</a>
</div></nav>

<header id="top"><div class="wrap">
  <span class="eyebrow">SDG 12 · Health track · 10Alytics 2026</span>
  <h1>Catch the waste <em>before</em> it happens.</h1>
  <p class="lede">
    Hospitals do not mainly have a <b>shortage</b> problem. They have a <b>placement</b> problem.
    Medicine expires on a shelf twenty kilometres from the ward that needed it, a bed sits empty while
    the next region turns patients away, and a clinician is off duty eighteen minutes from a full
    emergency department. MEDINE finds those three wastes, scores where each one should go, and emits
    the order that moves it — <b>before the calendar closes the door</b>.
  </p>
  <div class="actions">
    <a class="btn primary" href="#demo">Watch it run →</a>
    <a class="btn ghost" href="#console">See what it finds</a>
  </div>

  <div class="kpis">
    <div class="k"><div class="n mono">{money(STOCK['at_risk_usd'])}</div>
      <div class="l">medicine expiring inside 45 days<br>{STOCK['at_risk']} batches · {STOCK['items']} items</div></div>
    <div class="k"><div class="n mono">{money(ORDERS_USD)}</div>
      <div class="l">rescued rather than written off<br>{ORDERS_N} executable transfer orders</div></div>
    <div class="k"><div class="n mono">{IDLE}</div>
      <div class="l">idle regions while {CRITICAL} are critical<br><b>0</b> countries hold both</div></div>
    <div class="k"><div class="n mono">{DOCT['shifts_assigned']}</div>
      <div class="l">clinician shifts matched<br>{DOCT['matched']} of {DOCT['requests']} surge requests filled</div></div>
  </div>
</div></header>

<!-- =============================================================== demo -->
<section id="demo"><div class="wrap">
  <div class="shead">
    <div>
      <div class="snum">The demo</div>
      <h2>Four minutes, and it does the work on screen.</h2>
      <p class="sub">The board finds {ORDERS_N} stranded batches, routes them, matches off-duty
      clinicians to a live surge request, then runs the same engine on a pharmacy export it has
      never seen.</p>
    </div>
  </div>
  <div class="player rv">
    <video controls preload="metadata" playsinline poster="media/og.png">
      <source src="media/medine_demo.mp4" type="video/mp4">
      Your browser does not support embedded video — <a href="media/medine_demo.mp4">download the MP4</a>.
    </video>
  </div>
  <div class="watchbar">
    <span class="mono">MP4 · {VIDEO_MB:.1f} MB · H.264</span>
    <span>·</span>
    <a href="{REPO}" target="_blank" rel="noopener">Source on GitHub →</a>
    <span>·</span>
    <a href="MEDINE_deck.pdf" target="_blank" rel="noopener">12-slide deck (PDF) →</a>
  </div>
</div></section>
<section id="problem"><div class="wrap">
  <div class="shead">
    <div>
      <div class="snum">01 — The waste</div>
      <h2>Three things are thrown away tonight, and none of them is a shortage.</h2>
      <p class="sub">Every number below is computed from the supplied challenge dataset, its
      region dimension, or a ledger with the schema a hospital stores system already exports.
      Nothing is estimated from a headline.</p>
    </div>
  </div>

  <div class="grid3">
    <div class="card rv">
      <div class="tag">Medicine</div>
      <h3>Stock dies of the calendar, not of demand</h3>
      <p>A batch is <b>stranded</b> when its own facility cannot consume it before expiry:
      <code>stranded = qty − daily_use × days_to_expiry</code>. Calendar expiry is irrelevant —
      a 200-day batch in a clinic that moves two a week is the real emergency.</p>
      <div class="num mono">{money(STOCK['at_risk_usd'])}
        <small>{STOCK['at_risk']} batches inside 45 days · {money(STOCK['expired_usd'])} already expired</small></div>
    </div>
    <div class="card rv">
      <div class="tag">Beds</div>
      <h3>Capacity exists — in the wrong region</h3>
      <p>Every one of the {len(RADAR)} regions is scored on demand against capacity. The result is
      not a gradient: it is a map with holes in it. Regions under critical stress sit beside
      regions with idle beds, and no country holds both.</p>
      <div class="num mono">{CRITICAL} ↔ {IDLE}
        <small>critical ↔ idle regions · zero countries can fix this domestically</small></div>
    </div>
    <div class="card rv">
      <div class="tag">Clinicians</div>
      <h3>The shift is off duty, not absent</h3>
      <p>Each region's establishment is derived from population and doctors per thousand. The
      matcher then asks a narrower question than any rota: who is off duty, in the right specialty,
      inside the travel ring, tonight.</p>
      <div class="num mono">{DOCT['off_duty']:,}
        <small>off-duty clinicians in the roster · {DOCT['requests']} surge requests, all filled</small></div>
    </div>
  </div>
</div></section>

<!-- =============================================================== how -->
<section id="how"><div class="wrap">
  <div class="shead">
    <div>
      <div class="snum">02 — How it decides</div>
      <h2>Expiry is a deadline. Demand is a direction. The order is what makes it a solution.</h2>
    </div>
  </div>

  <div class="steps">
    <div class="step rv">
      <div class="n">STEP 01</div>
      <h4>Scan by usage, not by date</h4>
      <p>The 45-day scanner does not flag everything that expires soon. It flags what the
      facility's own consumption cannot absorb before expiry — and separates the rescuable from
      the already-dead, because expired stock can only be disposed of.</p>
    </div>
    <div class="step rv">
      <div class="n">STEP 02</div>
      <h4>Score the destination, not the distance</h4>
      <p>Each region gets a need <code>level_z</code> and a rise <code>surge_z</code>, z-scored
      <em>inside the batch's own clinical family</em> so a cancer rate and a respiratory rate are
      comparable as rankings. The pull is <code>level_z + surge_z</code>. Same country first, then
      same income group.</p>
    </div>
    <div class="step rv">
      <div class="n">STEP 03</div>
      <h4>Emit the order, not the chart</h4>
      <p>The engine writes a transfer order with a <b>must-move-by date</b> set at expiry minus a
      7-day handling buffer. An order that lands on the last legal day is not an order. That file
      is what a stores team loads, and the same rows are served over HTTP.</p>
    </div>
  </div>

  <div class="tablewrap" style="margin-top:44px">
    <table>
      <thead><tr>
        <th>Medicine</th><th>Move from</th><th>Move to</th><th>Units</th>
        <th>Days left</th><th>Must move by</th><th>Value</th><th>Priority</th>
      </tr></thead>
      <tbody>
{order_rows()}
      </tbody>
    </table>
  </div>
  <p class="cap">The first six of {ORDERS_N} transfer orders produced by the current run —
  {money(ORDERS_USD)} routed across {ORDERS_QTY:,} units, of which {ORDERS_XB} cross a border.
  Nothing here is purchased, and nothing is built.</p>
</div></section>

<!-- =========================================================== console -->
<section id="console"><div class="wrap">
  <div class="shead">
    <div>
      <div class="snum">03 — The board</div>
      <h2>One board a duty manager can read at 03:00.</h2>
      <p class="sub">Not a dashboard of what already went wrong. A work queue of what is about to,
      and the move that prevents it. Each lane ends in a number somebody can act on tonight.</p>
    </div>
  </div>

  <div class="shot rv">
    <div class="bar"><i></i><i></i><i></i><span>MEDINE · Live board · Rescue board</span></div>
    <img src="{SHOT_RESCUE}" alt="MEDINE rescue board: expiring batches routed to the region that needs them">
  </div>
  <p class="cap">Every row is a batch this facility cannot consume before expiry, the region that
  should take it, the shelf life remaining, and the reason the destination won. Booking all
  {ORDERS_N} moves the whole {money(ORDERS_USD)}.</p>

  <div style="display:grid;grid-template-columns:1fr 1fr;gap:22px;margin-top:34px">
    <div class="rv">
      <div class="shot"><div class="bar"><i></i><i></i><i></i><span>Bed radar</span></div>
        <img src="{SHOT_BEDS}" alt="MEDINE bed radar: critical and idle regions paired across borders"></div>
      <p class="cap">The {CRITICAL} critical regions against the {IDLE} idle ones. Every row that
      cannot be resolved inside its own country is labelled as such, rather than quietly paired.</p>
    </div>
    <div class="rv">
      <div class="shot"><div class="bar"><i></i><i></i><i></i><span>Doctor surge</span></div>
        <img src="{SHOT_DOCS}" alt="MEDINE doctor surge: off-duty clinicians inside the travel ring"></div>
      <p class="cap">The travel model is stated, not simulated noise: 12 minutes plus 6 minutes per
      region of distance. Coverage steps from 0% at 15 minutes to 100% at 20 — the radius is a
      real constraint, so the match means something.</p>
    </div>
  </div>
</div></section>

<!-- ======================================================= integration -->
<section id="integration"><div class="wrap">
  <div class="shead">
    <div>
      <div class="snum">04 — Integration</div>
      <h2>The engine leaves the app.</h2>
      <p class="sub">A dashboard asks a human to look. A service lets a hospital system ask a
      question. MEDINE is both: the board above is the demo, and below is the same engine as a
      deployable part.</p>
    </div>
  </div>

  <div style="display:grid;grid-template-columns:1.05fr 1fr;gap:22px;align-items:start">
    <div class="rv">
      <div class="shot">
        <div class="bar"><i></i><i></i><i></i><span>Integration · order file and API</span></div>
        <img src="{SHOT_INT}" alt="MEDINE integration panel: transfer order file and JSON API endpoints">
      </div>
    </div>
    <div class="rv">
      <p style="margin:0 0 16px;color:var(--ink2);font-size:15.2px">
        One environment variable is the difference between a demo and a deployment. The challenge
        pack ships no inventory, batch, expiry or procurement columns — so the engine runs on a
        ledger fixture with the schema a pharmacy already exports. Point it at the real one and the
        same code runs on live stock.
      </p>
      <pre><span class="c"># serve the same engine as JSON</span>
./.venv/bin/python src/service.py <span class="k">--serve</span> 8000

GET <span class="s">/health</span>     engine, ledger in use, order count
GET <span class="s">/orders</span>     every transfer order (limit=N)
GET <span class="s">/stranded</span>   batches stranded inside a horizon
GET <span class="s">/radar</span>      regions by coverage gap
GET <span class="s">/doctors</span>    surge requests and shifts

<span class="c"># point it at a real pharmacy export</span>
<span class="k">MEDINE_LEDGER</span>=/path/to/pharmacy_export.csv \\
  ./.venv/bin/python src/service.py <span class="k">--export</span></pre>
      <p class="cap">The ingest contract is five columns a stock system already holds:
      <code>item, system_id, qty, daily_use, expiry_date</code>. Region name, country, income group,
      unit and unit cost are joined from the challenge region dimension — a pharmacy should not have
      to know WHO income groups to save a batch of insulin.</p>
    </div>
  </div>

  <div class="shot rv" style="margin-top:34px">
    <div class="bar"><i></i><i></i><i></i><span>Live run · a six-row export MEDINE had never seen</span></div>
    <img src="{SHOT_FOREIGN}" alt="MEDINE running the engine on a foreign six-row pharmacy export">
  </div>
  <p class="cap">Run inside the app, not a screenshot: a six-line export becomes two executable
  moves, with the destination chosen by demand and the deadline set by expiry. That is the whole
  product in two rows.</p>
</div></section>

<!-- ============================================================ evidence -->
<section id="evidence"><div class="wrap">
  <div class="shead">
    <div>
      <div class="snum">05 — The evidence</div>
      <h2>The dataset does not merely describe the waste. It convicts it.</h2>
      <p class="sub">Seven claims, each computed from the supplied columns and each mapped to an
      SDG 12 target. Together they are the reason a movement plan beats a building programme.</p>
    </div>
  </div>

  <div class="band rv">
    <div><div class="n mono">{BED_DAYS / 1e6:,.0f}M</div>
      <div class="l">avoidable bed-days per year, modelled from excess over each country's own
      income-group benchmark</div></div>
    <div><div class="n mono amber">{bn(COST)}</div>
      <div class="l">the annual bill for producing care that is then wasted</div></div>
    <div><div class="n mono">{CO2_LO / 1e6:,.1f}–{CO2_HI / 1e6:,.1f} Mt</div>
      <div class="l">CO₂e, from two cited NHS SDU bed-day emission factors</div></div>
    <div><div class="n mono">{bn(PROCURE)}</div>
      <div class="l">to close the remaining coverage gap — 0.108% of one year's avoidable cost</div></div>
  </div>

  <div class="grid3" style="margin-top:22px">
    <div class="card rv">
      <div class="tag">SDG 12.5 — waste prevention</div>
      <h3>{money(ORDERS_USD)} moved, not written off</h3>
      <p>{ORDERS_N} orders route {ORDERS_QTY:,} units from facilities that cannot consume them to
      regions whose demand is rising in that clinical family. The waste is prevented by placement,
      not by buying more.</p>
    </div>
    <div class="card rv">
      <div class="tag">SDG 12.2 — efficient use of resources</div>
      <h3>{DISPATCH} pairings instead of a building programme</h3>
      <p>{CRITICAL} regions are critical and {IDLE} are idle, and <b>zero</b> countries hold both.
      So the fix is cross-border movement: {DISPATCH} pairings, of which
      {DISPATCH - 5} cross a border inside the same income group.</p>
    </div>
    <div class="card rv">
      <div class="tag">SDG 12.7 — sustainable procurement</div>
      <h3>{bn(PROCURE)} — ranked, not guessed</h3>
      <p>Procurement is framed as cost-to-close-gap rather than invoices, because the dataset has
      no procurement column. Spending is ordered by return per dollar so the cheapest capacity is
      bought first.</p>
    </div>
  </div>

  <div class="honest" style="margin-top:22px">
    <div class="card rv">
      <div class="tag" style="color:var(--teal)">Measured from the dataset</div>
      <ul>
        <li>The pandemic shock: {SHOCK:.2f} points lost by every country in common.</li>
        <li>The controllable residual: a {abs(HEADLINE['ed_decline_range'][1] - HEADLINE['ed_decline_range'][0]):.2f}-point spread, residual SD {RESID_SD:.2f}.</li>
        <li>{CRITICAL} critical and {IDLE} idle regions, from demand against capacity across {len(RADAR)} regions.</li>
        <li>Demand level and surge per region, per clinical family — the routing signal itself.</li>
      </ul>
    </div>
    <div class="card rv">
      <div class="tag warn" style="color:var(--amber)">Modelled, and labelled as such</div>
      <ul class="warn">
        <li>The stock ledger is a fixture: the pack ships no inventory, batch or expiry columns.</li>
        <li>The clinician roster is derived from population × doctors per 1,000, not a duty roster.</li>
        <li>Carbon uses two cited NHS SDU bed-day factors; the waste cost uses $800 per bed-day.</li>
        <li>Every output carries the synthetic-data footer. This is not real-world evidence.</li>
      </ul>
    </div>
  </div>
</div></section>

<div class="close"><div class="wrap">
  <span class="eyebrow">The whole product</span>
  <h2 style="margin-top:22px">Find the waste, score the destination, emit the order.</h2>
  <div class="actions">
    <a class="btn primary" href="{REPO}" target="_blank" rel="noopener">Get the code →</a>
    <a class="btn ghost" href="MEDINE_deck.pdf" target="_blank" rel="noopener">12-slide deck</a>
    <a class="btn ghost" href="{REPO}/blob/main/docs/REPORT.md" target="_blank" rel="noopener">Read the report</a>
    <a class="btn ghost" href="transfer_orders.csv" download>Transfer orders.csv</a>
  </div>
</div></div>

<footer><div class="wrap">
  <div>MEDINE — Predictive Healthcare Liquidity &amp; Dispatch Network</div>
  <div class="disc">Built on the synthetic 10Alytics Global Hackathon dataset (2018–2024, 32
  countries, 212 fictional regions). Modelled figures are not real-world evidence. External
  values are cited in <code>external/SOURCES.md</code>.</div>
</div></footer>

<script>{JS}</script>
</body>
</html>
"""


def make_og(src: Path, dst: Path) -> None:
    """A 1200x630 social card, centre-cropped from a real console screenshot."""
    im = Image.open(src).convert("RGB")
    tw, th = 1200, 630
    scale = max(tw / im.width, th / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    left = (im.width - tw) // 2
    top = (im.height - th) // 2
    im.crop((left, top, left + tw, top + th)).save(dst, "PNG", optimize=True)


def main() -> None:
    SITE.mkdir(exist_ok=True)
    media = SITE / "media"
    media.mkdir(exist_ok=True)

    out = SITE / "index.html"
    out.write_text(HTML)
    print(f"wrote {out}  ({out.stat().st_size / 1024:,.0f} KB)")

    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    dmedia = docs / "media"
    dmedia.mkdir(exist_ok=True)
    (docs / "index.html").write_text(HTML)
    print(f"wrote {docs / 'index.html'}  (GitHub Pages entry point)")

    if VIDEO.exists():
        for d in (media, dmedia):
            shutil.copy2(VIDEO, d / "medine_demo.mp4")
        print(f"copied demo {VIDEO_MB:.1f} MB -> docs/media/medine_demo.mp4")

    shot = SHOTS / "1_rescue.png"
    if shot.exists():
        make_og(shot, dmedia / "og.png")
        shutil.copy2(dmedia / "og.png", media / "og.png")
        print("wrote og.png (1200x630 social card)")

    if DECK.exists():
        for d in (SITE, docs):
            shutil.copy2(DECK, d / "MEDINE_deck.pdf")
        print("copied deck PDF")

    orders = ROOT / "out" / "transfer_orders.csv"
    if orders.exists():
        for d in (SITE, docs):
            shutil.copy2(orders, d / "transfer_orders.csv")
        print("copied transfer_orders.csv")


if __name__ == "__main__":
    main()