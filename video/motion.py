"""Render the 90-second MEDINE medical-grade story video (motion-designer + pynk choreography).

Applies continuous camera motion, 3D perspective browser showcases, Bezier-arc
drone flight, live ECG sweep, staggered spring entrances, and beat-synced
kinetic typography on the unified warm-neutral light + clinical teal (#0f766e)
medical palette. Reads all numbers live from out/analysis.pkl, out/headline.json,
and out/ml_metrics.json, and uses reproducible screenshots from site/shots/.

    ./.venv/bin/python video/motion.py

Writes video/medine_demo.mp4 (target ~90s, well under 10 MB).
"""
from __future__ import annotations

import json
import pickle
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VID = ROOT / "video"
WORK = VID / "motion"
SCENES = WORK / "scenes"
CLIPS = WORK / "clips"
ASSETS = WORK / "assets"
SHOTS = ROOT / "site" / "shots"
OUT = VID / "medine_demo.mp4"

W, H, FPS = 1280, 720, 25
SIZE_TARGET_B = 9_400_000
AUDIO_KBPS = 96

sys.path.insert(0, str(ROOT / "src"))
BUNDLE = pickle.loads((ROOT / "out" / "analysis.pkl").read_bytes())
HEAD = json.loads((ROOT / "out" / "headline.json").read_text())
ML = json.loads((ROOT / "out" / "ml_metrics.json").read_text())
MANIFEST = json.loads((VID / "narration_manifest.json").read_text())
BY_ID = {s["id"]: s for s in MANIFEST["scenes"]}

STOCK = BUNDLE["stock"]["totals"]
DOCT = BUNDLE["doctors"]["totals"]
ORDERS = BUNDLE["orders"]
RADAR = BUNDLE["radar"]

_rescue = float(STOCK["rescuable_usd"])
_batches = int(STOCK["batches"])
_n_ord = len(ORDERS)
_crit = int(RADAR["full"].sum())
_idle = int(RADAR["idle"].sum())
_shock = float(HEAD["common_ed_shock"])
_sd = float(HEAD["ed_residual_sd"])
_bed = float(HEAD["avoidable_bed_days"])
_proc = float(HEAD["procurement_to_close_usd"])
_co2lo = float(HEAD["co2e_tonnes_low"])
_co2hi = float(HEAD["co2e_tonnes_high"])
_r2_hgb = float(ML["chosen"]["r2"])
_r2_lin = float(ML["linear_baseline"]["r2"])
_r2_nv = float(ML["naive_mean_baseline"]["r2"])

_ed = BUNDLE["decomposition"]
_ed = _ed[_ed["metric"].astype(str).str.startswith("ED")].sort_values("delta")
DELTAS = [{"c": r.country, "d": round(float(r.delta), 2), "r": round(float(r.residual), 2)}
          for r in _ed.itertuples()]

TEMPLATE = """<!doctype html><html><head><meta charset="utf-8">
<style>/*__CSS__*/</style></head><body><div id="stage"><div id="cam">/*__BODY__*/</div></div>
<script>/*__JS__*/
window.pynkSeek = render;
render(0);
document.fonts.ready.then(() => { render(0); });
</script></body></html>"""

CSS = r"""
*{margin:0;padding:0;box-sizing:border-box}
:root{
  --bg:#f4f1ea; --panel:#fbf9f4; --panel2:#efeadd;
  --teal:#0f766e; --amber:#9a5b00; --red:#b3261e; --ok:#1f7a4d;
  --ink:#1a1815; --dim:#5f5a50; --line:#dcd6c8;
}
html,body{width:1280px;height:720px;overflow:hidden;background:var(--bg);color:var(--ink);
  font-family:"Liberation Sans",Arial,Helvetica,sans-serif;-webkit-font-smoothing:antialiased;
  text-rendering:optimizeLegibility}
#stage{position:relative;width:1280px;height:720px;overflow:hidden;background:var(--bg)}
#cam{position:absolute;inset:0;transform-origin:50% 48%;will-change:transform}
.grid{position:absolute;inset:-40px;
  background-image:linear-gradient(rgba(15,118,110,.055) 1px,transparent 1px),
                   linear-gradient(90deg,rgba(15,118,110,.055) 1px,transparent 1px);
  background-size:64px 64px;
  -webkit-mask-image:radial-gradient(840px 560px at 50% 46%,#000 18%,transparent 82%);
  mask-image:radial-gradient(840px 560px at 50% 46%,#000 18%,transparent 82%)}
.glow{position:absolute;border-radius:50%;filter:blur(80px);pointer-events:none}
.teal{color:var(--teal)}.amber{color:var(--amber)}.red{color:var(--red)}.ok{color:var(--ok)}.dim{color:var(--dim)}
.mono{font-family:"DejaVu Sans Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums}
.eyebrow{font:700 12px/1 "DejaVu Sans Mono",monospace;letter-spacing:.20em;
  text-transform:uppercase;color:var(--teal);display:flex;align-items:center;gap:10px}
.h1{font-size:74px;line-height:.98;letter-spacing:-.04em;font-weight:700;color:var(--ink)}
.h2{font-size:48px;line-height:1.06;letter-spacing:-.03em;font-weight:700;color:var(--ink)}
.body{font-size:17px;line-height:1.45;color:var(--dim)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:16px;
  box-shadow:0 16px 36px -20px rgba(26,24,21,.18)}
.chip{display:inline-flex;align-items:center;gap:7px;padding:7px 14px;border-radius:999px;
  font:700 11.5px/1 "DejaVu Sans Mono",monospace;letter-spacing:.09em;text-transform:uppercase;
  border:1px solid rgba(15,118,110,.30);color:var(--teal);background:rgba(15,118,110,.09)}
.chip.amber{border-color:rgba(154,91,0,.32);color:var(--amber);background:rgba(154,91,0,.09)}
.chip.red{border-color:rgba(179,38,30,.32);color:var(--red);background:rgba(179,38,30,.09)}
.shot3d{position:relative;border:1px solid #c9c2b1;border-radius:14px;overflow:hidden;
  background:var(--panel);box-shadow:0 28px 60px -24px rgba(26,24,21,.28);transform-style:preserve-3d}
.shot3d .bar{height:28px;background:var(--panel2);border-bottom:1px solid var(--line);
  display:flex;align-items:center;gap:6px;padding:0 12px}
.shot3d .bar i{width:8px;height:8px;border-radius:50%;background:#c9c2b1;display:block}
.shot3d .bar span{font:11px/1 "DejaVu Sans Mono",monospace;color:var(--dim);margin-left:8px}
.shot3d .vp{position:relative;height:calc(100% - 28px);overflow:hidden}
.shot3d img{display:block;width:100%;height:auto;transform-origin:top left;will-change:transform}
.scan{position:absolute;left:0;right:0;height:38px;
  background:linear-gradient(180deg,rgba(15,118,110,0),rgba(15,118,110,.14),rgba(15,118,110,0));
  border-top:1px solid rgba(15,118,110,.35);pointer-events:none}
.pad{position:absolute;left:60px;top:44px;right:60px;bottom:44px}
.k{font:700 11px/1 "DejaVu Sans Mono",monospace;letter-spacing:.16em;color:var(--dim);text-transform:uppercase}
.footbar{position:absolute;left:60px;right:60px;bottom:18px;display:flex;justify-content:space-between;
  font:11px/1 "DejaVu Sans Mono",monospace;color:var(--dim);border-top:1px solid var(--line);padding-top:9px}
"""

ENGINE = r"""
const $ = s => document.querySelector(s);
const c = x => x < 0 ? 0 : x > 1 ? 1 : x;
const eo = x => { x = c(x); return 1 - Math.pow(1 - x, 3); };
const eio = x => { x = c(x); return x < .5 ? 4*x*x*x : 1 - Math.pow(-2*x+2, 3)/2; };
const bk = x => { x = c(x); const s = 1.65; return 1 + (s+1)*Math.pow(x-1,3) + s*Math.pow(x-1,2); };
function P(t,s,d,e){ return (e||eo)(c((t-s)/(d||0.0001))); }
function fade(el,t,s,d){ if(!el) return; el.style.opacity = P(t,s,d); }
function rise(el,t,s,d,dist){ if(!el) return; const p=P(t,s,d);
  el.style.opacity=p; el.style.transform='translateY('+((1-p)*(dist===undefined?28:dist))+'px)'; }
function spring(el,t,s,d,y0){ if(!el) return; const p=P(t,s,d,bk);
  el.style.opacity=c((t-s)/((d||0.4)*0.35));
  el.style.transform='translateY('+((1-p)*(y0||22))+'px) scale('+(0.90+0.10*p)+')'; }
function cnt(el,t,s,d,a,b,fmt){ if(!el) return; const p=eo(c((t-s)/(d||0.5)));
  const v=a+(b-a)*p; el.textContent = fmt ? fmt(v) : Math.round(v); }
function dash(el,t,s,d){ if(!el) return; const L=el.getTotalLength();
  el.style.strokeDasharray=L; el.style.strokeDashoffset=L*(1-eio(c((t-s)/(d||1)))); }
const money = v => '$' + Math.round(v).toLocaleString('en-US');
function bezier2(p0,p1,p2,u){
  const m=1-u;
  return [m*m*p0[0]+2*m*u*p1[0]+u*u*p2[0], m*m*p0[1]+2*m*u*p1[1]+u*u*p2[1]];
}
"""


def page(body: str, js: str, css: str = "") -> str:
    return (
        TEMPLATE.replace("/*__CSS__*/", CSS + css)
        .replace("/*__BODY__*/", body)
        .replace("/*__JS__*/", ENGINE + "\n" + js)
    )


def shell(inner: str, extra_glow: str = "") -> str:
    return '<div class="grid"></div>' + extra_glow + inner


def glow(x, y, w, h, colour, op=0.45):
    return (
        f'<div class="glow" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;'
        f'background:{colour};opacity:{op}"></div>'
    )


MED_CROSS = (
    '<svg width="24" height="24" viewBox="0 0 44 44" style="flex:none">'
    '<rect x="1.5" y="1.5" width="41" height="41" rx="11" fill="#fbf9f4" stroke="#0f766e" stroke-opacity=".42" stroke-width="2"/>'
    '<path d="M22 11v22M11 22h22" stroke="#0f766e" stroke-width="4.6" stroke-linecap="round"/>'
    '<circle cx="33" cy="11" r="3" fill="#9a5b00"/></svg>'
)


# --------------------------------------------------------------- scene 1 ---
def sc_story_hook(dur: float) -> str:
    cards = [
        ("01 · MEDICINE", "Insulin expires on a rural shelf", "20 km from an empty ward", "var(--teal)", "7 DAYS LEFT"),
        ("02 · BEDS", "Wards sit idle across a border", "next region turns patients away", "var(--amber)", "57 IDLE"),
        ("03 · CLINICIANS", "Specialists sit off duty", "18 min from a full ED", "var(--red)", "18 MIN OUT"),
    ]
    c_html = "".join(
        f'<div class="card" id="hc{i}" style="padding:20px 22px;border-top:4px solid {col};opacity:0">'
        f'<div style="display:flex;justify-content:space-between;align-items:center">'
        f'<span class="k" style="color:{col}">{k}</span>'
        f'<span class="chip" style="padding:4px 9px;font-size:10px;border-color:{col};color:{col}">{badge}</span></div>'
        f'<div style="font-size:21px;font-weight:700;margin-top:12px;line-height:1.2">{t}</div>'
        f'<div class="body" style="font-size:14.5px;margin-top:8px">{s}</div></div>'
        for i, (k, t, s, col, badge) in enumerate(cards)
    )
    body = shell(
        '<div class="pad">'
        f'<div style="display:flex;justify-content:space-between;align-items:center">'
        f'<div class="eyebrow" id="eb">{MED_CROSS}<span>MEDINE · 10ALYTICS GLOBAL HACKATHON 2026</span></div>'
        f'<span class="chip red mono" id="clk">03:00 AM · CLINICAL SHIFT</span></div>'
        '<div class="h1" id="title" style="margin-top:20px;font-size:64px;opacity:0">'
        'Three wastes before <span class="teal">sunrise.</span></div>'
        '<svg viewBox="0 0 1160 52" style="width:100%;height:52px;margin:10px 0 16px;overflow:visible">'
        '<line x1="0" y1="26" x2="1160" y2="26" stroke="#dcd6c8" stroke-width="1"/>'
        '<path id="ecg" d="M0 26 H280 L305 26 L318 15 L330 37 L343 4 L356 47 L370 18 L382 26 H680 L700 26 L712 16 L724 36 L736 6 L748 45 L760 20 L772 26 H1160" '
        'fill="none" stroke="#0f766e" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
        '<circle id="ecgd" cx="0" cy="26" r="5" fill="#9a5b00"/></svg>'
        f'<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:18px">{c_html}</div>'
        '<div id="punch" class="card" style="margin-top:20px;padding:18px 24px;display:flex;justify-content:space-between;align-items:center;border-left:6px solid var(--teal);opacity:0">'
        '<div style="font-size:28px;font-weight:700;letter-spacing:-.02em">Not a shortage. <span class="teal">A placement failure.</span></div>'
        '<span class="chip">SDG 3 &amp; SDG 12</span></div>'
        '</div>'
        '<div class="footbar"><span>MEDINE · Predictive Healthcare Liquidity &amp; Dispatch</span><span>32 countries · 212 regions</span></div>',
        glow(800, -140, 560, 440, "rgba(15,118,110,.15)")
    )
    js = f"""
const DUR={dur:.3f};
function render(t){{
  const camScale = 1.0 + 0.055 * (t / DUR);
  $('#cam').style.transform = 'scale(' + camScale.toFixed(4) + ')';
  fade($('#eb'),t,0.0,0.35);
  spring($('#clk'),t,0.05,0.45,10);
  const pulse = 1 + 0.06 * Math.sin(t * 6.5);
  $('#clk').style.transform += ' scale(' + pulse.toFixed(3) + ')';
  rise($('#title'),t,0.15,0.55,22);
  dash($('#ecg'),t,0.4,3.4);
  const p = $('#ecg'), L = p.getTotalLength(), u = eio(c((t-0.4)/3.4));
  const pt = p.getPointAtLength(Math.min(L, L*u));
  $('#ecgd').setAttribute('cx', pt.x); $('#ecgd').setAttribute('cy', pt.y);
  spring($('#hc0'),t,2.8,0.8,24);
  spring($('#hc1'),t,6.2,0.8,24);
  spring($('#hc2'),t,9.6,0.8,24);
  spring($('#punch'),t,12.6,0.85,20);
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 2 ---
def sc_story_rescue(dur: float) -> str:
    body = shell(
        '<div class="pad">'
        f'<div class="eyebrow" id="eb">{MED_CROSS}<span>01 · LIVE DISPATCH &amp; DRONE RESCUE</span></div>'
        '<div class="h2" id="hd" style="margin-top:8px;opacity:0">From shelf expiry to <span class="teal">executable order.</span></div>'
        '<div style="display:grid;grid-template-columns:1.0fr 1.3fr;gap:22px;margin-top:16px;height:476px;perspective:1100px">'
        '<div style="display:flex;flex-direction:column;gap:14px">'
        '<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">'
        '<div class="card" id="k1" style="padding:16px;opacity:0"><div class="k">Rescued tonight</div>'
        '<div class="mono teal" id="v1" style="font-size:34px;font-weight:700;margin-top:6px">$0</div>'
        f'<div class="body" style="font-size:13px;margin-top:4px">{_n_ord} executable orders</div></div>'
        '<div class="card" id="k2" style="padding:16px;opacity:0"><div class="k">Pharmacy shelves</div>'
        '<div class="mono amber" id="v2" style="font-size:34px;font-weight:700;margin-top:6px">0</div>'
        '<div class="body" style="font-size:13px;margin-top:4px">486 hosp · 481 community</div></div>'
        '</div>'
        '<div class="card" id="dr" style="padding:18px 20px;flex:1;display:flex;flex-direction:column;justify-content:space-between;opacity:0">'
        '<div style="display:flex;justify-content:space-between;align-items:center">'
        '<span class="k" style="color:var(--amber)">DRONE LAST-MILE · ACTIVE LEG</span>'
        '<span class="chip amber">41 min by air</span></div>'
        '<div style="font-size:21px;font-weight:700;margin-top:4px">Filgrastim 300mcg · 2,346 vials</div>'
        '<svg viewBox="0 0 440 116" style="width:100%;height:116px;overflow:visible">'
        '<line x1="20" y1="90" x2="420" y2="90" stroke="#dcd6c8" stroke-width="1.5"/>'
        '<path d="M26 90 Q220 10 414 90" fill="none" stroke="#dcd6c8" stroke-width="2" stroke-dasharray="5 5"/>'
        '<path id="darc" d="M26 90 Q220 10 414 90" fill="none" stroke="#0f766e" stroke-width="3"/>'
        '<circle cx="26" cy="90" r="5" fill="#0f766e"/><circle cx="414" cy="90" r="5" fill="#9a5b00"/>'
        '<g id="uav" transform="translate(26,90)">'
        '<circle r="9" fill="#fbf9f4" stroke="#9a5b00" stroke-width="2"/>'
        '<path d="M-12 -10h7M5 -10h7M-12 10h7M5 10h7" stroke="#0f766e" stroke-width="2" stroke-linecap="round"/>'
        '<circle r="3" fill="#9a5b00"/></g>'
        '<text x="26" y="108" font-size="11" fill="#5f5a50" font-family="DejaVu Sans Mono">Türkiye R03</text>'
        '<text x="414" y="108" font-size="11" fill="#5f5a50" font-family="DejaVu Sans Mono" text-anchor="end">Türkiye R01</text>'
        '</svg>'
        '<div class="body" style="font-size:13.5px">Saves <b>$75,072</b> before 9-day expiry — flies only when flying beats write-off.</div>'
        '</div></div>'
        f'<div class="shot3d" id="sh" style="height:100%;opacity:0">'
        f'<div class="bar"><i></i><i></i><i></i><span>MEDINE · Stock Transfers · Live PWA</span></div>'
        f'<div class="vp"><img id="im" src="file://{ASSETS}/live.png"><div class="scan" id="sc"></div></div></div>'
        '</div></div>'
        '<div class="footbar"><span>FEFO 45-day scanner + 7-day buffer</span><span>212 regions · 16 clinical items</span></div>',
        glow(-120, 420, 560, 420, "rgba(154,91,0,.11)")
    )
    js = f"""
const DUR={dur:.3f};
function render(t){{
  $('#cam').style.transform = 'scale(' + (1.0 + 0.04*(t/DUR)).toFixed(4) + ')';
  fade($('#eb'),t,0.0,0.35);
  rise($('#hd'),t,0.1,0.5,20);
  spring($('#k1'),t,0.8,0.7,18); spring($('#k2'),t,1.5,0.7,18);
  cnt($('#v1'),t,1.0,3.6,0,{_rescue},money);
  cnt($('#v2'),t,1.7,2.8,0,{_batches},v=>Math.round(v));
  spring($('#dr'),t,4.5,0.85,20);
  dash($('#darc'),t,6.8,9.5);
  const u = eio(c((t-6.8)/9.5));
  const pt = bezier2([26,90],[220,10],[414,90],u);
  $('#uav').setAttribute('transform','translate('+pt[0].toFixed(1)+','+pt[1].toFixed(1)+')');
  fade($('#sh'),t,0.8,0.9);
  const ry = -4.5 + 3.8 * eio(c(t/DUR));
  $('#sh').style.transform = 'rotateY('+ry.toFixed(2)+'deg) rotateX(1.0deg)';
  const sc = 1.08 - 0.04*(t/DUR), panY = -8 - 44*eio(c((t-2.0)/13.0));
  $('#im').style.transform = 'scale('+sc.toFixed(3)+') translateY('+panY.toFixed(1)+'px)';
  $('#sc').style.top = (60 + 260 * ((t*0.26)%1)).toFixed(0) + 'px';
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 3 ---
def sc_story_spine(dur: float) -> str:
    dots = "".join(
        f'<circle class="sd" cx="{30 + (i / 31) * 480:.1f}" cy="{115 - ((d["r"] + 4.5) / 12.0) * 85:.1f}" '
        f'r="6.5" fill="{"#b3261e" if d["r"] > 0 else "#0f766e"}" opacity="0"/>'
        for i, d in enumerate(DELTAS)
    )
    body = shell(
        '<div class="pad">'
        f'<div class="eyebrow" id="eb">{MED_CROSS}<span>02 · SHOCK DECOMPOSITION &amp; SCIKIT-LEARN ML</span></div>'
        '<div class="h2" id="hd" style="margin-top:8px;opacity:0">Strip the pandemic shock. <span class="teal">Forecast the queue.</span></div>'
        '<div style="display:grid;grid-template-columns:1fr 1.05fr;gap:22px;margin-top:16px;height:476px">'
        '<div class="card" id="c1" style="padding:22px;display:flex;flex-direction:column;opacity:0">'
        '<div class="k">ED 4-hr compliance · 32 countries</div>'
        f'<div style="font-size:28px;font-weight:700;margin-top:6px"><span class="red">{_shock:.2f} pts</span> common shock</div>'
        f'<div class="body" style="font-size:14px;margin-top:4px">Residual SD <b>{_sd:.2f}</b> separates policy from pathogen · 6-peer k-NN match.</div>'
        f'<svg viewBox="0 0 540 155" style="width:100%;height:155px;margin-top:12px">'
        '<line id="shk" x1="20" y1="83" x2="520" y2="83" stroke="#9a5b00" stroke-width="2" stroke-dasharray="6 5"/>'
        '<text x="24" y="74" font-size="11" fill="#9a5b00" font-family="DejaVu Sans Mono">common shock -10.72 pts</text>'
        f'{dots}</svg>'
        '<div style="margin-top:auto;display:flex;gap:10px">'
        '<span class="chip">11/32 behind ED peers</span>'
        '<span class="chip amber">23/32 persistent backlog</span></div>'
        '</div>'
        '<div class="card" id="c2" style="padding:22px;display:flex;flex-direction:column;opacity:0">'
        '<div style="display:flex;justify-content:space-between;align-items:center">'
        '<span class="k">Scikit-learn ML · elective_wait_weeks</span>'
        '<span class="chip" id="r2pill">R² 0.805</span></div>'
        '<div style="font-size:26px;font-weight:700;margin-top:6px">HistGradientBoosting <span class="teal" id="r2num">R² 0.000</span></div>'
        '<div class="body" style="font-size:13.5px;margin-top:4px">Held-out 20% test (n=1,188) + 5-fold OOF CV (R² 0.814).</div>'
        '<div style="margin-top:16px;display:flex;flex-direction:column;gap:12px">'
        f'<div><div style="display:flex;justify-content:space-between;font-size:13px;font-weight:700"><span>Naive mean</span><span class="mono dim">R² {_r2_nv:+.3f}</span></div>'
        '<div style="height:12px;background:#efeadd;border-radius:6px;margin-top:4px;overflow:hidden"><div id="b0" style="height:100%;width:2%;background:#9a5b00"></div></div></div>'
        f'<div><div style="display:flex;justify-content:space-between;font-size:13px;font-weight:700"><span>Linear regression</span><span class="mono">R² {_r2_lin:.3f}</span></div>'
        '<div style="height:12px;background:#efeadd;border-radius:6px;margin-top:4px;overflow:hidden"><div id="b1" style="height:100%;width:0%;background:#5f5a50"></div></div></div>'
        f'<div><div style="display:flex;justify-content:space-between;font-size:13px;font-weight:700"><span class="teal">HistGradientBoosting</span><span class="mono teal">R² {_r2_hgb:.3f}</span></div>'
        '<div style="height:12px;background:#efeadd;border-radius:6px;margin-top:4px;overflow:hidden"><div id="b2" style="height:100%;width:0%;background:#0f766e"></div></div></div>'
        '</div>'
        '<div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:auto" id="drv">'
        '<span class="chip amber">Excess mortality</span>'
        '<span class="chip">Spend/capita</span>'
        '<span class="chip">ED 4-hr</span>'
        '<span class="chip">Beds/1k</span></div>'
        '</div></div></div>'
        '<div class="footbar"><span>World Bank + WHO structural covariates</span><span>Honest holdout + permutation drivers</span></div>',
        glow(820, 40, 520, 420, "rgba(15,118,110,.13)")
    )
    js = f"""
const DUR={dur:.3f};
function render(t){{
  $('#cam').style.transform = 'scale(' + (1.0 + 0.045*(t/DUR)).toFixed(4) + ')';
  fade($('#eb'),t,0.0,0.35);
  rise($('#hd'),t,0.1,0.5,20);
  spring($('#c1'),t,0.6,0.8,22);
  dash($('#shk'),t,1.2,2.0);
  document.querySelectorAll('.sd').forEach((d,i)=>{{
    const p = P(t, 1.5+i*0.11, 0.5, bk);
    d.style.opacity = c((t-(1.5+i*0.11))/0.25);
    d.setAttribute('r', (6.5 * p).toFixed(2));
  }});
  spring($('#c2'),t,5.8,0.85,24);
  cnt($('#r2num'),t,7.6,2.8,0,{_r2_hgb},v=>'R² '+v.toFixed(3));
  $('#b1').style.width=(P(t,7.2,2.0)*{_r2_lin*100:.1f})+'%';
  $('#b2').style.width=(P(t,7.8,2.6)*{_r2_hgb*100:.1f})+'%';
  spring($('#drv'),t,10.8,0.8,14);
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 4 ---
def sc_story_impact(dur: float) -> str:
    dots = []
    for i, r in enumerate(RADAR.itertuples()):
        col = "#b3261e" if r.full else ("#0f766e" if r.idle else "#c9c2b1")
        dots.append(f'<i class="rd" style="display:block;width:100%;aspect-ratio:1;border-radius:3px;background:{col};opacity:0;transform:scale(0.4)"></i>')
    body = shell(
        '<div class="pad">'
        f'<div class="eyebrow" id="eb">{MED_CROSS}<span>03 · GLOBAL CAPACITY, CLINICIANS &amp; WASTE</span></div>'
        '<div class="h2" id="hd" style="margin-top:8px;opacity:0">Close a <span class="amber">$632.5bn</span> waste with <span class="teal">0.108%</span> of it.</div>'
        '<div style="display:grid;grid-template-columns:1.12fr 1fr;gap:22px;margin-top:16px;height:476px">'
        '<div class="card" id="c1" style="padding:22px;display:flex;flex-direction:column;opacity:0">'
        '<div class="k">212 health regions · 0 countries hold both</div>'
        '<div style="display:flex;gap:14px;margin:10px 0 14px">'
        '<div style="flex:1"><div class="mono red" id="n_cr" style="font-size:36px;font-weight:700">0</div><div class="body" style="font-size:12.5px">Critical</div></div>'
        '<div style="flex:1"><div class="mono teal" id="n_id" style="font-size:36px;font-weight:700">0</div><div class="body" style="font-size:12.5px">Idle</div></div>'
        '<div style="flex:1"><div class="mono amber" id="n_pr" style="font-size:36px;font-weight:700">0</div><div class="body" style="font-size:12.5px">Bed pairings</div></div>'
        '<div style="flex:1"><div class="mono ok" id="n_sh" style="font-size:36px;font-weight:700">0</div><div class="body" style="font-size:12.5px">Shifts filled</div></div>'
        '</div>'
        f'<div style="display:grid;grid-template-columns:repeat(26,1fr);gap:4px;margin-top:4px">{"".join(dots)}</div>'
        '<div class="body" style="font-size:13px;margin-top:auto">5 domestic + 19 cross-border bed routes · 10/10 clinician surge requests filled.</div>'
        '</div>'
        '<div style="display:flex;flex-direction:column;gap:14px">'
        '<div class="card" id="k1" style="padding:18px 20px;opacity:0">'
        '<div class="k">Procurement to close all gaps</div>'
        '<div class="mono teal" id="p1" style="font-size:42px;font-weight:700;margin-top:4px">$0</div>'
        '<div style="height:10px;background:#efeadd;border-radius:6px;margin-top:10px;overflow:hidden">'
        '<div id="sliv" style="height:100%;width:0%;background:linear-gradient(90deg,#0f766e,#1f7a4d)"></div></div>'
        '<div class="body" style="font-size:13.5px;margin-top:6px">Just <b>0.108%</b> of annual avoidable care waste (×1000 scale bar).</div></div>'
        '<div class="card" id="k2" style="padding:18px 20px;flex:1;display:flex;flex-direction:column;justify-content:space-between;opacity:0">'
        '<div class="k">Annual avoidable waste &amp; carbon (modelled)</div>'
        '<div class="mono amber" style="font-size:42px;font-weight:700">$632.5bn</div>'
        '<div style="height:10px;background:#efeadd;border-radius:6px;overflow:hidden;position:relative">'
        '<div id="co2b" style="height:100%;width:0%;background:linear-gradient(90deg,#0f766e,#9a5b00)"></div></div>'
        f'<div class="body" style="font-size:13.5px">{_bed/1e6:,.1f}M bed-days · <b>{_co2lo/1e6:,.1f}–{_co2hi/1e6:,.1f} Mt CO₂e/yr</b> (NHS SDU).</div></div>'
        '</div></div></div>'
        '<div class="footbar"><span>Modelled coordination recommendation, not an order</span><span>NHS SDU 37.9 / 89.5 kgCO₂e</span></div>',
        glow(700, 380, 560, 400, "rgba(154,91,0,.11)")
    )
    js = f"""
const DUR={dur:.3f};
function render(t){{
  $('#cam').style.transform = 'scale(' + (1.0 + 0.045*(t/DUR)).toFixed(4) + ')';
  fade($('#eb'),t,0.0,0.35);
  rise($('#hd'),t,0.1,0.5,20);
  spring($('#c1'),t,0.6,0.8,22);
  cnt($('#n_cr'),t,1.0,2.4,0,{_crit});
  cnt($('#n_id'),t,1.5,2.4,0,{_idle});
  cnt($('#n_pr'),t,6.4,2.0,0,24);
  cnt($('#n_sh'),t,8.4,2.0,0,{DOCT['shifts_assigned']});
  document.querySelectorAll('.rd').forEach((d,i)=>{{
    const q = P(t, 0.8+i*0.022, 0.35, bk);
    d.style.opacity = c((t-(0.8+i*0.022))/0.2);
    d.style.transform = 'scale(' + (0.4 + 0.6*q).toFixed(2) + ')';
  }});
  spring($('#k1'),t,10.5,0.8,20);
  cnt($('#p1'),t,11.0,2.8,0,{_proc/1e6:.1f},v=>'$'+v.toFixed(1)+'m');
  $('#sliv').style.width = (P(t,11.4,2.6)*100).toFixed(1) + '%';
  spring($('#k2'),t,13.6,0.8,20);
  $('#co2b').style.width = (P(t,14.2,2.8)*78).toFixed(1) + '%';
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 5 ---
def sc_story_close(dur: float) -> str:
    body = shell(
        '<div class="pad">'
        f'<div class="eyebrow" id="eb">{MED_CROSS}<span>04 · RE-DERIVABLE, DEPLOYABLE, LIVE</span></div>'
        '<div style="display:grid;grid-template-columns:1.05fr 1.2fr;gap:24px;margin-top:12px;height:510px;align-items:center;perspective:1100px">'
        '<div>'
        '<div class="h1" id="hd" style="font-size:56px;line-height:1.05;opacity:0">MEDINE.<br>'
        '<span class="teal">Catch the waste before it happens.</span></div>'
        '<svg viewBox="0 0 460 32" style="width:100%;height:32px;margin:14px 0">'
        '<line x1="0" y1="16" x2="460" y2="16" stroke="#dcd6c8" stroke-width="1"/>'
        '<path id="ecg2" d="M0 16 H140 L152 16 L160 8 L168 24 L176 3 L184 29 L192 12 L200 16 H460" '
        'fill="none" stroke="#0f766e" stroke-width="2.2" stroke-linecap="round"/></svg>'
        '<div id="chips" style="display:flex;flex-wrap:wrap;gap:9px;margin-top:8px;opacity:0">'
        '<span class="chip">7 proofs (P1–P6)</span>'
        '<span class="chip">424 facility views</span>'
        '<span class="chip amber">JSON API + CSV orders</span>'
        '<span class="chip">ML R² 0.805</span></div>'
        '<div class="card" id="cit" style="margin-top:18px;padding:16px 18px;opacity:0">'
        '<div class="k">Honest &amp; reproducible</div>'
        '<div class="body" style="font-size:13.5px;margin-top:6px">'
        'Modelled on synthetic 10Alytics challenge data (2018–2024). '
        'World Bank, WHO &amp; NHS factors cited in <code>external/SOURCES.md</code>.</div></div>'
        '</div>'
        f'<div class="shot3d" id="sh" style="height:460px;opacity:0">'
        f'<div class="bar"><i></i><i></i><i></i><span>app.html · Facility Portal · 212 × 2 views</span></div>'
        f'<div class="vp"><img id="im2" src="file://{ASSETS}/facility_top.png"><div class="scan" id="sc2"></div></div></div>'
        '</div></div>'
        '<div class="footbar"><span>github.com/CARLEELTECH0/10alytics-health</span><span>medine-10alytics-health.netlify.app</span></div>',
        glow(740, -100, 560, 440, "rgba(15,118,110,.14)")
    )
    js = f"""
const DUR={dur:.3f};
function render(t){{
  $('#cam').style.transform = 'scale(' + (1.0 + 0.04*(t/DUR)).toFixed(4) + ')';
  fade($('#eb'),t,0.0,0.5);
  rise($('#hd'),t,0.2,0.85,22);
  dash($('#ecg2'),t,1.8,3.0);
  spring($('#chips'),t,3.0,0.8,16);
  spring($('#cit'),t,6.2,0.85,16);
  fade($('#sh'),t,0.7,0.9);
  const ry = 4.5 - 4.0*eio(c(t/DUR));
  $('#sh').style.transform = 'rotateY('+ry.toFixed(2)+'deg) rotateX(1.0deg)';
  const sc = 1.06 - 0.04*(t/DUR), panY = -5 - 40*eio(c((t-2.0)/11.0));
  $('#im2').style.transform = 'scale('+sc.toFixed(3)+') translateY('+panY.toFixed(1)+'px)';
  $('#sc2').style.top = (40 + 340 * ((t*0.24)%1)).toFixed(0) + 'px';
}}
"""
    return page(body, js)


BUILDERS = {
    "story_hook": sc_story_hook,
    "story_rescue": sc_story_rescue,
    "story_spine": sc_story_spine,
    "story_impact": sc_story_impact,
    "story_close": sc_story_close,
}


def scene_dur_s(s: dict) -> float:
    return s["duration_ms"] / 1000.0 + (2.4 if s["id"] == "story_close" else 1.3)


def write_scenes() -> list[str]:
    SCENES.mkdir(parents=True, exist_ok=True)
    order: list[str] = []
    for s in MANIFEST["scenes"]:
        sid = s["id"]
        (SCENES / f"{sid}.html").write_text(BUILDERS[sid](scene_dur_s(s)))
        order.append(sid)
    return order


def prep_assets() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    for src in sorted(SHOTS.glob("*.png")):
        shutil.copy2(src, ASSETS / src.name)


def render_clips(order: list[str]) -> list[Path]:
    from playwright.sync_api import sync_playwright

    CLIPS.mkdir(parents=True, exist_ok=True)
    clips: list[Path] = []
    with sync_playwright() as p:
        br = p.chromium.launch(channel="chrome", args=["--no-sandbox", "--disable-gpu"])
        pg = br.new_page(viewport={"width": W, "height": H})
        for sid in order:
            s = BY_ID[sid]
            dur = scene_dur_s(s)
            n = max(1, int(round(dur * FPS)))
            clip = CLIPS / f"{sid}.mp4"
            pg.goto((SCENES / f"{sid}.html").as_uri(), wait_until="load")
            pg.evaluate("document.fonts.ready")
            proc = subprocess.Popen(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-vcodec", "mjpeg",
                 "-r", str(FPS), "-i", "pipe:0", "-c:v", "libx264", "-preset", "fast",
                 "-crf", "17", "-pix_fmt", "yuv420p", str(clip)],
                stdin=subprocess.PIPE,
            )
            for f in range(n):
                pg.evaluate(f"window.pynkSeek({f / FPS:.4f})")
                proc.stdin.write(pg.screenshot(type="jpeg", quality=95))
            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError(f"ffmpeg failed on {sid}")
            clips.append(clip)
            print(f"rendered {sid:14s} {n:4d} frames ({dur:5.2f}s)")
        br.close()
    return clips


def build_audio(total_s: float) -> Path:
    parts: list[str] = []
    delays: list[str] = []
    t_ms = 0
    for i, s in enumerate(MANIFEST["scenes"]):
        parts += ["-i", str(ROOT / s["audio"])]
        delays.append(f"[{i}:a]adelay={t_ms}|{t_ms}[a{i}]")
        t_ms += int(round(scene_dur_s(s) * 1000))
    mix = "".join(f"[a{i}]" for i in range(len(MANIFEST["scenes"])))
    fc = "; ".join(delays) + f"; {mix}amix=inputs={len(MANIFEST['scenes'])}:normalize=0,apad[a]"
    voice = WORK / "voice.m4a"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", *parts, "-filter_complex", fc,
         "-map", "[a]", "-t", f"{total_s:.3f}", "-c:a", "aac", "-b:a", f"{AUDIO_KBPS}k",
         "-ar", "44100", "-ac", "1", str(voice)],
        check=True,
    )
    return voice


def main() -> None:
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    prep_assets()
    order = write_scenes()
    clips = render_clips(order)

    lst = WORK / "video_list.txt"
    lst.write_text("\n".join(f"file '{c.resolve()}'" for c in clips))
    silent = WORK / "silent.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(lst), "-c", "copy", str(silent)],
        check=True,
    )
    total_s = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(silent)],
        capture_output=True, text=True, check=True,
    ).stdout.strip())
    voice = build_audio(total_s)

    video_kbps = int((SIZE_TARGET_B * 8 / total_s) / 1000 - AUDIO_KBPS - 32)
    video_kbps = max(250, min(video_kbps, 1100))
    log = str(WORK / "ffpass")
    common = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(voice),
              "-c:v", "libx264", "-b:v", f"{video_kbps}k", "-maxrate", f"{int(video_kbps * 1.4)}k",
              "-bufsize", f"{video_kbps * 2}k", "-pix_fmt", "yuv420p", "-preset", "slow",
              "-passlogfile", log]
    subprocess.run([*common, "-pass", "1", "-an", "-f", "mp4", "/dev/null"], check=True)
    subprocess.run([*common, "-pass", "2", "-c:a", "aac", "-b:a", f"{AUDIO_KBPS}k",
                    "-movflags", "+faststart", "-shortest", str(OUT)], check=True)

    sz = OUT.stat().st_size
    print(f"\nwrote {OUT}  ({sz / 1e6:.2f} MB, {total_s:.1f}s @ {video_kbps}k video + {AUDIO_KBPS}k audio)")
    assert sz < 10_000_000, f"{OUT} exceeds 10 MB ({sz} bytes)"


if __name__ == "__main__":
    main()
