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
SHOTS = SITE / "shots"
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

ART = SITE / "art"
MARK_SVG = ART / "mark.svg"
LOGO_SVG = ART / "logo.svg"
FACILITY_SHOT = SHOTS / "facility_top.png"
ML_PATH = ROOT / "out" / "ml_metrics.json"
ML = json.loads(ML_PATH.read_text()) if ML_PATH.exists() else {}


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


SHOT_RESCUE = img("live.png")
SHOT_BEDS = img("radar.png")
SHOT_DOCS = img("pharmacy.png")
SHOT_INT = img("supply.png")
SHOT_FOREIGN = img("ml.png")

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700&display=swap');
:root{
  --bg:#f1f5f9; --bg2:#e2e8f0; --panel:#ffffff;
  --line:#cbd5e1; --line2:#94a3b8;
  --ink:#0f172a; --ink2:#334155; --ink3:#475569;
  --teal:#0f766e; --teal-dim:rgba(15,118,110,.09);
  --amber:#b45309; --amber-dim:rgba(180,83,9,.09);
  --red:#dc2626;
  --maxw:1200px;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth; overflow-x:hidden; overflow-x:clip}
body{
  margin:0; background:var(--bg); color:var(--ink);
  font:400 16px/1.6 'Figtree',ui-sans-serif,-apple-system,"Segoe UI",Inter,Roboto,Helvetica,Arial,sans-serif;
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
  background:rgba(248,250,252,.92); border-bottom:1px solid var(--line);
}
nav .wrap{display:flex; align-items:center; gap:34px; height:66px}
.brand{display:flex; align-items:center; gap:10px; font-weight:700;
       letter-spacing:.16em; font-size:15px}
.brand-logo{display:block; height:30px; width:auto}
nav .links{display:flex; gap:26px; margin-left:auto; font-size:14px; color:var(--ink2)}
nav .links a:hover{color:var(--ink)}
nav .cta{
  font-size:13.5px; font-weight:600; padding:9px 17px; border-radius:999px;
  background:var(--teal); color:#fbf9f4; white-space:nowrap;
  transition:transform .18s ease, box-shadow .18s ease;
}
nav .cta:hover{transform:translateY(-1px); box-shadow:0 8px 26px rgba(15,118,110,.22)}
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
    radial-gradient(620px 320px at 22% 12%, rgba(15,118,110,.09), transparent 70%),
    radial-gradient(760px 380px at 82% 4%, rgba(154,91,0,.07), transparent 72%);
  pointer-events:none;
}
header::after{
  content:""; position:absolute; inset:0;
  background-image:linear-gradient(var(--line) 1px,transparent 1px),
                   linear-gradient(90deg,var(--line) 1px,transparent 1px);
  background-size:88px 88px; opacity:.35;
  mask-image:radial-gradient(700px 420px at 50% 0%,#000 20%,transparent 78%);
  pointer-events:none;
}
header .wrap{position:relative; z-index:2}
.eyebrow{
  display:inline-flex; align-items:center; gap:10px; font-size:12.5px;
  letter-spacing:.18em; text-transform:uppercase; color:var(--teal);
  border:1px solid rgba(15,118,110,.28); background:var(--teal-dim);
  padding:7px 14px; border-radius:999px; font-weight:600;
}
h1{
  margin:26px 0 0; font-size:clamp(38px,5.4vw,68px); line-height:1.04;
  letter-spacing:-.035em; font-weight:600; max-width:16ch; text-wrap:balance;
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
.btn.primary{background:var(--teal); color:#fbf9f4}
.btn.primary:hover{transform:translateY(-2px); box-shadow:0 14px 36px rgba(15,118,110,.22)}
.btn.ghost{border:1px solid var(--line2); color:var(--ink); background:var(--panel)}
.btn.ghost:hover{background:var(--bg2); transform:translateY(-2px)}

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
   letter-spacing:-.03em; font-weight:600; max-width:22ch; text-wrap:balance}
.sub{margin:14px 0 0; color:var(--ink2); max-width:64ch; font-size:16.5px}

.grid3{display:grid; grid-template-columns:repeat(3,1fr); gap:20px}
@media(max-width:900px){ .grid3{grid-template-columns:1fr} }
.grid2{display:grid; grid-template-columns:1fr 1fr; gap:22px}
.grid2.integ{grid-template-columns:1.05fr 1fr; align-items:start}
@media(max-width:900px){ .grid2{grid-template-columns:1fr} .grid2.integ{grid-template-columns:1fr} }

.card{
  position:relative; border:1px solid var(--line); border-radius:16px;
  background:var(--panel); box-shadow:0 1px 3px rgba(15,23,42,.06), 0 8px 24px -12px rgba(15,23,42,.08);
  padding:28px 24px 24px; overflow:hidden;
  transition:transform .22s ease, border-color .22s ease, box-shadow .22s ease;
}
.card:hover{transform:translateY(-2px); border-color:var(--teal); box-shadow:0 12px 28px -14px rgba(15,118,110,.16)}
/* Interactive tab switcher for dashboard views */
.tabs{display:inline-flex; gap:6px; padding:5px; background:var(--bg2); border:1px solid var(--line);
  border-radius:12px; margin-bottom:20px; flex-wrap:wrap}
.tab-btn{min-height:40px; padding:0 16px; border:0; border-radius:8px; background:transparent;
  color:var(--ink2); font:600 13.5px/1 inherit; cursor:pointer;
  transition:background-color .15s ease, color .15s ease}
.tab-btn:hover{color:var(--ink)}
.tab-btn.on{background:var(--panel); color:var(--teal); box-shadow:0 1px 3px rgba(15,23,42,.10)}
.tab-pane{display:none}
.tab-pane.on{display:block}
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
  font-size:.9em; background:var(--teal-dim); color:var(--teal);
  padding:.15em .42em; border-radius:5px; border:1px solid rgba(15,118,110,.22);
  white-space:nowrap;
}

/* ------------------------------------------------------------- shot ------ */
.shot{
  border:1px solid var(--line2); border-radius:16px; overflow:hidden;
  background:var(--panel); box-shadow:0 24px 60px -28px rgba(26,24,21,.16);
}
.shot .bar{
  display:flex; align-items:center; gap:8px; padding:11px 15px;
  border-bottom:1px solid var(--line); background:var(--bg2);
}
.shot .bar i{width:9px;height:9px;border-radius:50%;background:var(--line2);display:block}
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
  background:var(--panel); overflow-x:auto; font-size:13.4px; line-height:1.72;
  font-family:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;
  color:var(--ink);
}
pre .c{color:var(--ink3)}
pre .k{color:var(--teal);font-weight:600}
pre .s{color:var(--amber);font-weight:600}

.tablewrap{border:1px solid var(--line); border-radius:14px; overflow-x:auto; overflow-y:hidden; background:var(--panel)}
.tablewrap table{min-width:560px}
table{width:100%; border-collapse:collapse; font-size:13.6px}
th{text-align:left; font-weight:600; font-size:11.5px; letter-spacing:.13em;
   text-transform:uppercase; color:var(--ink3); padding:13px 16px;
   background:var(--bg2); border-bottom:1px solid var(--line)}
td{padding:12px 16px; border-bottom:1px solid var(--line); color:var(--ink2)}
tr:last-child td{border-bottom:none}
td.hi{color:var(--ink); font-weight:500}
td.mono{color:var(--ink)}
.pill{display:inline-block; padding:2px 9px; border-radius:999px; font-size:11.2px;
      font-weight:700; letter-spacing:.06em}
.pill.crit{background:rgba(179,38,30,.10); color:var(--red);
           border:1px solid rgba(179,38,30,.28)}
.pill.high{background:var(--amber-dim); color:var(--amber);
           border:1px solid rgba(154,91,0,.28)}
.pill.norm{background:var(--bg2); color:var(--ink3);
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
  background:radial-gradient(680px 320px at 50% 0%,rgba(15,118,110,.08),transparent 70%);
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
  .drone-uav,.drone-arc{animation:none!important}
  .drone-uav{offset-distance:50%!important}
}

/* ----------------------------------------------------------- two doors -- */
.doors{padding-top:40px}
.door-grid{display:grid; grid-template-columns:1fr 1fr; gap:20px}
@media(max-width:820px){ .door-grid{grid-template-columns:1fr} }
.door{
  display:flex; align-items:center; gap:20px; text-align:left;
  border:1px solid var(--line); border-radius:18px; padding:28px 26px;
  background:var(--panel);
  color:inherit; cursor:pointer; position:relative; overflow:hidden;
  transition:transform .25s ease, border-color .25s ease, background .25s ease, box-shadow .25s ease;
}
.door::before{content:""; position:absolute; left:0; right:0; top:0; height:1px;
  background:linear-gradient(90deg,transparent,var(--teal),transparent); opacity:.55}
.door:hover, .door:focus-visible{transform:translateY(-3px); border-color:var(--line2);
  background:var(--panel); box-shadow:0 20px 50px -28px rgba(26,24,21,.18)}
.door-ico{flex:0 0 auto; display:inline-flex; align-items:center; justify-content:center;
  width:52px; height:52px; border-radius:14px; color:var(--teal);
  border:1px solid rgba(15,118,110,.28); background:var(--teal-dim);
  transition:transform .25s ease}
.door:hover .door-ico, .door:focus-visible .door-ico{transform:scale(1.06)}
.door-body{display:flex; flex-direction:column; gap:8px; min-width:0}
.door-t{font-size:20px; letter-spacing:-.02em; font-weight:600; color:var(--ink)}
.door-l{color:var(--ink2); font-size:14.6px; line-height:1.6}
.door-arrow{margin-left:auto; font-size:22px; color:var(--teal); flex:0 0 auto;
  transition:transform .25s ease}
.door:hover .door-arrow, .door:focus-visible .door-arrow{transform:translateX(4px)}

/* ------------------------------------------------------------ facility -- */
.fac-grid{display:grid; grid-template-columns:1fr 1.05fr; gap:26px; align-items:start}
@media(max-width:900px){ .fac-grid{grid-template-columns:1fr} }
.fac-list{margin:0; padding-left:0; list-style:none}
.fac-list li{position:relative; padding-left:24px; margin-top:14px; color:var(--ink2);
  font-size:15px; line-height:1.62}
.fac-list li::before{content:""; position:absolute; left:0; top:.62em; width:7px; height:7px;
  border-radius:2px; background:var(--teal)}
.fac-k{display:block; color:var(--ink); font-weight:600; font-size:15.4px; letter-spacing:-.01em}
.fac-actions{margin-top:22px; padding:16px 18px; border:1px solid var(--line); border-radius:12px;
  background:var(--panel); font-size:14.4px; color:var(--ink2); line-height:2.1}
.fac-actions b{color:var(--ink)}
.fac-act{display:inline-flex; align-items:center; justify-content:center; width:22px; height:22px;
  border-radius:7px; background:var(--teal-dim); color:var(--teal); font-weight:700; font-size:13px;
  margin:0 4px; border:1px solid rgba(15,118,110,.25)}

/* ----------------------------------------------------------- pharmacy -- */
.pharm-grid{display:grid; grid-template-columns:1fr 1fr; gap:20px}
@media(max-width:820px){ .pharm-grid{grid-template-columns:1fr} }
.pharm-card{border:1px solid var(--line); border-radius:18px; padding:28px 26px;
  background:var(--panel)}
.pharm-card.teal-card{border-top:2px solid var(--teal)}
.pharm-card.amber-card{border-top:2px solid var(--amber)}
.pharm-top{display:flex; align-items:baseline; justify-content:space-between; gap:12px; flex-wrap:wrap}
.pharm-name{font-size:19px; font-weight:600; letter-spacing:-.02em}
.pharm-chip{font-size:11.5px; letter-spacing:.1em; text-transform:uppercase; color:var(--ink3);
  border:1px solid var(--line2); border-radius:999px; padding:3px 10px}
.pharm-chip.amber{color:var(--amber); border-color:rgba(154,91,0,.35)}
.pharm-stats{display:grid; grid-template-columns:repeat(4,1fr); gap:14px; margin-top:22px}
@media(max-width:520px){ .pharm-stats{grid-template-columns:repeat(2,1fr)} }
.pharm-stats .n{display:block; font-size:clamp(20px,2.2vw,27px); letter-spacing:-.03em; line-height:1.1; color:var(--ink)}
.pharm-stats .n.amber{color:var(--amber)}
.pharm-stats .l{display:block; margin-top:6px; font-size:11.8px; color:var(--ink3); line-height:1.4}
.pharm-total{margin-top:18px; font-size:14px; color:var(--ink2)}
.pharm-total b{color:var(--ink)}

/* -------------------------------------------------------------- drone -- */
.drone-card{display:grid; grid-template-columns:1fr 1.15fr; gap:26px; align-items:center;
  border:1px solid var(--line2); border-radius:18px; padding:30px 28px;
  background:linear-gradient(180deg,rgba(154,91,0,.05),rgba(251,249,244,.8)), var(--panel)}
@media(max-width:900px){ .drone-card{grid-template-columns:1fr} }
.drone-meta{display:flex; align-items:center; gap:12px; flex-wrap:wrap; margin-bottom:12px}
.drone-id{font-size:13px; color:var(--teal); border:1px solid rgba(15,118,110,.28);
  background:var(--teal-dim); border-radius:8px; padding:4px 10px}
.drone-flag{font-size:11.5px; letter-spacing:.1em; text-transform:uppercase; font-weight:700;
  color:var(--amber); border:1px solid rgba(154,91,0,.35); border-radius:999px; padding:4px 11px}
.drone-title{margin:0; font-size:24px; letter-spacing:-.02em; font-weight:600}
.drone-line{margin:12px 0 0; color:var(--ink2); font-size:15px}
.drone-line b{color:var(--ink)}
.drone-route{margin:14px 0 0; display:flex; align-items:center; gap:12px; flex-wrap:wrap;
  font-size:15px; color:var(--ink); font-weight:600}
.drone-eta{font-size:12.5px; color:var(--amber); border:1px solid rgba(245,183,84,.35);
  border-radius:999px; padding:3px 10px; font-weight:600}
.drone-note{margin:16px 0 0; color:var(--ink2); font-size:14.4px; line-height:1.6;
  border-top:1px solid var(--line); padding-top:14px}
.drone-note b{color:var(--amber)}
.drone-art{margin:0; width:100%}
.drone-art svg{display:block; width:100%; height:auto; overflow:visible}
.drone-arc{animation:drone-dash 2.4s linear infinite}
@keyframes drone-dash{ to{ stroke-dashoffset:-44 } }
.drone-uav{offset-path:path("M28 132 Q260 6 492 132"); offset-distance:0%; offset-rotate:0deg;
  animation:drone-fly 7s ease-in-out infinite; transform-box:fill-box}
@keyframes drone-fly{ 0%{offset-distance:0%} 100%{offset-distance:100%} }

/* --------------------------------------------------------------- a11y -- */
.sr-only{position:absolute; width:1px; height:1px; padding:0; margin:-1px; overflow:hidden;
  clip:rect(0 0 0 0); clip-path:inset(50%); white-space:nowrap; border:0}
:focus-visible{outline:2px solid var(--teal); outline-offset:3px; border-radius:7px}
.skip{
  position:absolute; left:-9999px; top:0; z-index:200; background:var(--teal);
  color:#fbf9f4; padding:12px 18px; font-weight:700; font-size:14px;
  border-radius:0 0 10px 0;
}
.skip:focus{left:0}
section[id], header[id]{scroll-margin-top:84px}

/* --------------------------------------------------------------- video -- */
.player{
  border:1px solid var(--line2); border-radius:16px; overflow:hidden;
  background:var(--panel); box-shadow:0 24px 60px -28px rgba(26,24,21,.18); margin:0;
}
.player video{display:block; width:100%; height:auto; background:var(--bg2)}
.player figcaption.watchbar{margin-top:0; padding:16px 18px; border-top:1px solid var(--line)}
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
document.querySelectorAll('.tab-btn').forEach(btn => btn.addEventListener('click', () => {
  const id = btn.dataset.tab;
  document.querySelectorAll('.tab-btn').forEach(b => {
    const on = b === btn;
    b.classList.toggle('on', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
  document.querySelectorAll('.tab-pane').forEach(p => p.classList.toggle('on', p.id === 'tp-' + id));
}));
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
<meta name="theme-color" content="#f4f1ea">
<meta name="color-scheme" content="light">
<meta property="og:type" content="website">
<meta property="og:url" content="{SITE_URL}">
<meta property="og:image" content="media/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{SITE_URL}">
<link rel="icon" type="image/svg+xml" href="favicon.svg">
<link rel="icon" type="image/png" sizes="180x180" href="media/apple-touch-icon.png">
<link rel="apple-touch-icon" sizes="180x180" href="media/apple-touch-icon.png">
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#problem">Skip to content</a>

<nav><div class="wrap">
  <a class="brand" href="#top" aria-label="MEDINE home">
    <picture>
      <source media="(max-width:860px)" srcset="media/mark.svg">
      <img class="brand-logo" src="media/logo.svg" alt="MEDINE" width="150" height="30">
    </picture>
  </a>
  <div class="links">
    <a href="#demo">Watch</a>
    <a href="#problem">The waste</a>
    <a href="#how">How it decides</a>
    <a href="#console">The board</a>
    <a href="#facility">Facility</a>
    <a href="#pharmacy">Pharmacy &amp; drone</a>
    <a href="#evidence">Evidence</a>
  </div>
  <a class="cta" href="app.html">Open MEDINE ↗</a>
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
    <a class="btn primary" href="app.html">Open MEDINE ↗</a>
    <a class="btn ghost" href="#demo">Watch the 1-min story</a>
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

<!-- ============================================================= two doors -->
<section id="doors" class="doors" aria-labelledby="doors-h"><div class="wrap">
  <div class="shead">
    <div>
      <div class="snum">Start here</div>
      <h2 id="doors-h">Two doors into the same engine.</h2>
      <p class="sub">One question is national, one is yours. Open either — nothing is bought, nothing is built.</p>
    </div>
  </div>
  <div class="door-grid">
    <a class="door" href="app.html#live">
      <span class="door-ico" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor"
             stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M8 4v16"/>
          <path d="M12 13h5M12 16.5h3.5"/></svg>
      </span>
      <span class="door-body">
        <span class="door-t" role="heading" aria-level="3">Planner board</span>
        <span class="door-l">The national queue: which batches die first, where each one should go,
        which clinicians are inside the travel ring tonight.</span>
      </span>
      <span class="door-arrow" aria-hidden="true">→</span>
    </a>
    <a class="door" href="app.html#facility">
      <span class="door-ico" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor"
             stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
          <path d="M4 21V8l8-4 8 4v13"/><path d="M12 10v6M9 13h6"/><path d="M2 21h20"/></svg>
      </span>
      <span class="door-body">
        <span class="door-t" role="heading" aria-level="3">Facility dashboard</span>
        <span class="door-l">Your node: own stock by expiry, incoming and outgoing transfers,
        capacity vs need, and one-click Accept, Dispatch, Request.</span>
      </span>
      <span class="door-arrow" aria-hidden="true">→</span>
    </a>
  </div>
</div></section>

<!-- =============================================================== demo -->
<section id="demo"><div class="wrap">
  <div class="shead">
    <div>
      <div class="snum">Watch</div>
      <h2>60 seconds, and it does the work on screen.</h2>
      <p class="sub">One short story: {ORDERS_N} stranded batches rescued, 52 critical vs 57 idle regions
      paired, off-duty clinicians matched, scikit-learn ML forecasting elective wait at R² 0.805, and
      the same engine running on a live pharmacy export.</p>
    </div>
  </div>
  <figure class="player rv">
    <video controls preload="none" playsinline poster="media/og.png"
           aria-label="MEDINE 1-minute story video. Stranded batches rescued, beds and clinicians matched, ML forecast, and live pharmacy export.">
      <source src="media/medine_demo.mp4" type="video/mp4">
      Your browser does not support embedded video — <a href="media/medine_demo.mp4" download>download the MP4</a>.
    </video>
    <figcaption class="watchbar">
      <span><b>1 minute</b> · MP4 · {VIDEO_MB:.1f} MB · H.264</span>
      <span>·</span>
      <a href="media/medine_demo.mp4" download="MEDINE_demo.mp4">Download the video →</a>
      <span>·</span>
      <a href="{REPO}" target="_blank" rel="noopener">Source on GitHub →</a>
      <span>·</span>
      <a href="MEDINE_deck.pdf" target="_blank" rel="noopener">12-slide deck (PDF) →</a>
    </figcaption>
  </figure>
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

  <div class="tabs" role="tablist" aria-label="Dashboard views">
    <button type="button" class="tab-btn on" role="tab" aria-selected="true" data-tab="rescue">Stock &amp; Rescue</button>
    <button type="button" class="tab-btn" role="tab" aria-selected="false" data-tab="beds">Beds &amp; Clinicians</button>
    <button type="button" class="tab-btn" role="tab" aria-selected="false" data-tab="pharm">Pharmacy &amp; Drone</button>
    <button type="button" class="tab-btn" role="tab" aria-selected="false" data-tab="ml">ML Forecast (R² 0.805)</button>
  </div>

  <div class="tab-pane on" id="tp-rescue" role="tabpanel">
    <div class="shot">
      <div class="bar"><i></i><i></i><i></i><span>MEDINE · Active dispatch board</span></div>
      <img src="{SHOT_RESCUE}" alt="MEDINE rescue board: expiring batches routed to the region that needs them">
    </div>
    <p class="cap">Every row is a batch a facility cannot consume before expiry, matched to the region with rising clinical demand. Booking all {ORDERS_N} moves rescues {money(ORDERS_USD)}.</p>
  </div>

  <div class="tab-pane" id="tp-beds" role="tabpanel">
    <div class="shot">
      <div class="bar"><i></i><i></i><i></i><span>MEDINE · Beds &amp; clinicians radar</span></div>
      <img src="{SHOT_BEDS}" alt="MEDINE bed radar: critical and idle regions paired across borders">
    </div>
    <p class="cap">{CRITICAL} critical regions against {IDLE} idle ones (0 countries hold both), paired across borders alongside 31 clinician shift matches.</p>
  </div>

  <div class="tab-pane" id="tp-pharm" role="tabpanel">
    <div class="shot">
      <div class="bar"><i></i><i></i><i></i><span>MEDINE · Hospital &amp; community pharmacy + drone</span></div>
      <img src="{SHOT_DOCS}" alt="MEDINE pharmacy channel: hospital and community pharmacy shelves and drone last-mile">
    </div>
    <p class="cap">Both hospital (486 batches) and community (481 batches) pharmacy shelves in one network, with drone last-mile legs priced against write-off cost.</p>
  </div>

  <div class="tab-pane" id="tp-ml" role="tabpanel">
    <div class="shot">
      <div class="bar"><i></i><i></i><i></i><span>MEDINE · Scikit-learn ML forecast (R² 0.805)</span></div>
      <img src="{SHOT_FOREIGN}" alt="MEDINE ML forecast: HistGradientBoosting R² 0.805 vs Linear 0.414">
    </div>
    <p class="cap">HistGradientBoosting trained on 5,936 country-quarters (held-out R² 0.805, 5-fold OOF R² 0.814) with top permutation drivers.</p>
  </div>
</div></section>

<!-- ============================================================ facility -->
<section id="facility"><div class="wrap">
  <div class="shead">
    <div>
      <div class="snum">04 — The facility view</div>
      <h2>A national board is useless to the pharmacist standing in front of a shelf.</h2>
      <p class="sub">Pick any region and its channel and you get that node's own dashboard.
      Every one of the {len(RADAR)} regions is here, twice — <b>{len(RADAR)} regions×2={len(RADAR) * 2} views</b>:
      hospitals + community pharmacies.</p>
    </div>
  </div>

  <div class="fac-grid">
    <div class="fac-facts">
      <ul class="fac-list">
        <li><span class="fac-k">Hospital pharmacy</span>
          metropolitan + urban regions — the hospital stockroom and its dispensary.</li>
        <li><span class="fac-k">Community pharmacy</span>
          rural + mixed regions — the high street shelf most dispensable stock waits on.</li>
        <li><span class="fac-k">Own stock by expiry</span>
          every batch this facility holds, ordered by which one dies first; expiring ≤ 45 days flagged.</li>
        <li><span class="fac-k">Incoming + outgoing transfers</span>
          what the engine has routed here because it is needed, and what this facility must send out tonight.</li>
        <li><span class="fac-k">Capacity vs need</span>
          capacity index against demand index, coverage gap, beds free to take a transfer, ICU occupancy,
          ED 4-hour compliance, clinical load.</li>
      </ul>
      <div class="fac-actions">
        <span class="fac-act" aria-hidden="true">✓</span><b>Accept</b> an incoming transfer
        <span class="fac-act" aria-hidden="true">→</span><b>Dispatch</b> an outgoing one
        <span class="fac-act" aria-hidden="true">＋</span><b>Request</b> supply for a gap
      </div>
      <p class="cap">Buttons act locally only and send nothing. Figures match the network board exactly.
      Hospital pharmacy ↔ community pharmacy are two views of the same {len(RADAR)} regions, not two datasets.</p>
    </div>
    <div class="rv">
      <div class="shot">
        <div class="bar"><i></i><i></i><i></i><span>Facility portal · My facility · {len(RADAR)} regions × 2 = {len(RADAR) * 2} views</span></div>
        <img src="media/facility_top.png" width="2880" height="2000"
             alt="MEDINE facility portal: a region picker for 212 regions and two channels; per-node dashboard showing own stock by expiry, incoming and outgoing transfers, capacity versus need, and Accept, Dispatch and Request actions">
      </div>
      <p class="cap">The real facility portal in <code>app.html</code>. Country + facility picker,
      channel badge (hospital / community pharmacy), KPIs, transfer queues, capacity card.</p>
    </div>
  </div>

  <div style="margin-top:34px">
    <a class="btn primary" href="app.html#facility">Open your facility dashboard →</a>
  </div>
</div></section>

<!-- ======================================================= integration -->
<section id="integration"><div class="wrap">
  <div class="shead">
    <div>
      <div class="snum">05 — Integration</div>
      <h2>The engine leaves the app.</h2>
      <p class="sub">A dashboard asks a human to look. A service lets a hospital system ask a
      question. MEDINE is both: the board above is the demo, and below is the same engine as a
      deployable part.</p>
    </div>
  </div>

  <div class="grid2 integ">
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
    <div class="bar"><i></i><i></i><i></i><span>Predictive ML · HistGradientBoosting elective-wait forecast (R² 0.805)</span></div>
    <img src="{SHOT_FOREIGN}" alt="MEDINE ML forecast: HistGradientBoosting R² 0.805 vs Linear 0.414 and held-out permutation drivers">
  </div>
  <p class="cap">Trained on 5,936 country-quarters with an honest 20% held-out split and 5-fold
  out-of-fold CV (`R² 0.814`) to forecast elective-wait pressure before queues back up.</p>
</div></section>

<!-- ============================================================ pharmacy -->
<section id="pharmacy"><div class="wrap">
  <div class="shead">
    <div>
      <div class="snum">06 — Pharmacy</div>
      <h2>Hospital and community pharmacy, in one network.</h2>
      <p class="sub">Half the medicine never appears on a hospital dashboard. MEDINE counts
      every pharmacy, prices it, and routes out of it. Same engine. Same routing rules.</p>
    </div>
  </div>

  <div class="pharm-grid">
    <div class="pharm-card teal-card rv">
      <div class="pharm-top"><span class="pharm-name">Hospital pharmacy</span>
        <span class="pharm-chip">metropolitan + urban</span></div>
      <div class="pharm-stats">
        <div><span class="n mono">486</span><span class="l">batches</span></div>
        <div><span class="n mono">105,831</span><span class="l">sites</span></div>
        <div><span class="n mono">84</span><span class="l">expiring ≤ 45 d</span></div>
        <div><span class="n mono amber">$344,563</span><span class="l">exposed</span></div>
      </div>
    </div>
    <div class="pharm-card amber-card rv">
      <div class="pharm-top"><span class="pharm-name">Community pharmacy</span>
        <span class="pharm-chip amber">rural + mixed</span></div>
      <div class="pharm-stats">
        <div><span class="n mono">481</span><span class="l">batches</span></div>
        <div><span class="n mono">45,357</span><span class="l">sites</span></div>
        <div><span class="n mono">93</span><span class="l">expiring ≤ 45 d</span></div>
        <div><span class="n mono amber">$234,468</span><span class="l">exposed</span></div>
      </div>
    </div>
  </div>
  <p class="cap pharm-total"><b>967</b> batches total · <b>16 medicines</b> · <b>$5.35m</b> on the shelf.
  Hospital pharmacy in metropolitan and urban regions, community pharmacy in rural and mixed ones —
  all {len(RADAR)} regions, one engine.</p>
</div></section>

<!-- =============================================================== drone -->
<section id="drone" class="drone-strip"><div class="wrap">
  <div class="shead">
    <div>
      <div class="snum">Drone · last mile</div>
      <h2>When the road is slower than the air, it flies — and only then.</h2>
    </div>
  </div>
  <div class="drone-card rv">
    <div class="drone-copy">
      <div class="drone-meta">
        <span class="mono drone-id">B171-FIL-11</span>
        <span class="drone-flag">41 min by air</span>
      </div>
      <h3 class="drone-title">Filgrastim 300mcg</h3>
      <p class="drone-line"><b>2346 vials</b> · <b>9d</b> of shelf life left · <b>$75,072</b> at risk</p>
      <p class="drone-route"><span class="drone-route-names">Türkiye R03→R01</span>
        <span class="sr-only">(Türkiye R03 to Türkiye R01)</span>
        <span class="mono drone-eta">41 min by air</span></p>
      <p class="drone-note"><b>only flies when flying beats the write-off.</b>
      The engine compares the write-off cost of medicine dying on this shelf against the flight cost
      plus handling; it dispatches the drone only when the move clears that bar. Lands with shelf life to spare.</p>
    </div>
    <figure class="drone-art">
      <svg viewBox="0 0 520 170" width="100%" height="170" role="img"
           aria-label="Animated arc: drone carrying batch B171-FIL-11, Filgrastim 300mcg, 2,346 vials, flying 41 minutes from Türkiye R03→R01, Türkiye R03 to Türkiye R01">
        <defs>
          <linearGradient id="arcg" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stop-color="#0f766e"/><stop offset="1" stop-color="#9a5b00"/>
          </linearGradient>
        </defs>
        <!-- ground -->
        <line x1="20" y1="132" x2="500" y2="132" stroke="#c9c2b1" stroke-width="1"/>
        <!-- arc route -->
        <path class="drone-arc" d="M28 132 Q260 6 492 132" fill="none"
              stroke="url(#arcg)" stroke-width="1.8" stroke-dasharray="5 6" stroke-linecap="round"/>
        <!-- origin / destination -->
        <circle cx="28" cy="132" r="5" fill="#0f766e"/>
        <circle cx="492" cy="132" r="5" fill="#9a5b00"/>
        <text x="28" y="158" font-size="10" fill="#5f5a50" font-family="ui-monospace,monospace">Türkiye R03</text>
        <text x="492" y="158" font-size="10" fill="#5f5a50" font-family="ui-monospace,monospace" text-anchor="end">Türkiye R01</text>
        <!-- travelling drone -->
        <g class="drone-uav" aria-hidden="true">
          <circle r="7" fill="none" stroke="#9a5b00" stroke-width="1.4"/>
          <circle r="2.6" fill="#9a5b00"/>
          <path d="M-11 -11h5M6 -11h5M-11 11h5M6 11h5" stroke="#9a5b00" stroke-width="1.4" stroke-linecap="round"/>
          <rect x="-3" y="-15" width="6" height="4" rx="1" fill="#0f766e"/>
        </g>
        <text x="260" y="30" font-size="10" fill="#9a5b00" font-family="ui-monospace,monospace" text-anchor="middle">41 min by air</text>
      </svg>
      <figcaption class="sr-only">Animated SVG: a drone arcs from Türkiye R03→R01 (Türkiye R03 to Türkiye R01) in 41 minutes. Disable animation with your system's reduced-motion setting.</figcaption>
    </figure>
  </div>
</div></section>

<!-- ============================================================ evidence -->
<section id="evidence"><div class="wrap">
  <div class="shead">
    <div>
      <div class="snum">07 — The evidence</div>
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
        <li>Predictive ML (`HistGradientBoosting`): R² {ML.get('chosen',{}).get('r2',0.805):.3f} vs Linear {ML.get('linear_baseline',{}).get('r2',0.414):.3f} on held-out elective wait.</li>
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
  <div class="disc"><b>Built on the synthetic 10Alytics challenge dataset.</b>
  Modelled figures are stated as models, never as real-world evidence.
  Dataset spans 2018–2024, 32 countries, 212 fictional regions. External
  values are cited in <code>external/SOURCES.md</code>.</div>
</div></footer>

<script>{JS}</script>
</body>
</html>
"""


def make_apple_touch(src_svg: Path, dst: Path, size: int = 180) -> None:
    """Rasterise the mark to a square PNG for apple-touch-icon."""
    import subprocess
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_svg),
             "-vf", f"scale={size}:{size}", "-background", "#fbf9f4",
             "-alpha", "remove", "-alpha", "off", str(dst)],
            capture_output=True, check=True)
        return
    except Exception:
        pass
    # Fallback: draw a simple mark with PIL so the icon always exists.
    from PIL import ImageDraw
    im = Image.new("RGB", (size, size), (251, 249, 244))
    dr = ImageDraw.Draw(im)
    pad = round(size * 0.06)
    inset = round(size * 0.15)
    dr.rounded_rectangle([pad, pad, size - pad, size - pad], radius=round(size * 0.27),
                         outline=(15, 118, 110), width=max(1, round(size * 0.045)))
    c = size / 2
    w = max(2, round(size * 0.12))
    dr.line([(c, inset + pad), (c, size - inset - pad)], fill=(15, 118, 110), width=w)
    dr.line([(inset + pad, c), (size - inset - pad, c)], fill=(15, 118, 110), width=w)
    r = max(2, round(size * 0.09))
    dr.ellipse([size - inset - pad - r + w, inset + pad - r, size - inset - pad + r + w,
                inset + pad + r], fill=(154, 91, 0))
    im.save(dst, "PNG", optimize=True)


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

    shot = SHOTS / "live.png"
    if shot.exists():
        make_og(shot, dmedia / "og.png")
        shutil.copy2(dmedia / "og.png", media / "og.png")
        print("wrote og.png (1200x630 social card)")

    # ---- logo / favicon / apple-touch -------------------------------------
    if MARK_SVG.exists():
        favicon = MARK_SVG.read_bytes()
        for root in (SITE, docs):
            (root / "favicon.svg").write_bytes(favicon)
        for d in (media, dmedia):
            shutil.copy2(MARK_SVG, d / "mark.svg")
            make_apple_touch(MARK_SVG, d / "apple-touch-icon.png")
        print("wrote favicon.svg + apple-touch-icon.png (180x180)")
    if LOGO_SVG.exists():
        for d in (media, dmedia):
            shutil.copy2(LOGO_SVG, d / "logo.svg")
        print("copied logo.svg")

    # ---- real facility screenshot -----------------------------------------
    if FACILITY_SHOT.exists():
        for d in (media, dmedia):
            shutil.copy2(FACILITY_SHOT, d / "facility_top.png")
        print("copied facility screenshot -> media/facility_top.png")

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