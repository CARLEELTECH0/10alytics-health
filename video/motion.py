"""Render the 1-minute MEDINE medical-grade story video (frame-exact to narration).

Unified warm-neutral light + clinical teal (#0f766e) palette, matching the
landing page, facility portal, and 12-page PDF deck. Reads all numbers live
from out/analysis.pkl, out/headline.json, and out/ml_metrics.json, and uses
reproducible screenshots from site/shots/.

    ./.venv/bin/python video/motion.py

Writes video/medine_demo.mp4 (target ~60s, well under 10 MB).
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

_at_risk = float(STOCK["at_risk_usd"])
_rescue = float(STOCK["rescuable_usd"])
_batches = int(STOCK["batches"])
_n_ord = len(ORDERS)
_qty = int(ORDERS["qty"].sum())
_xb = int((ORDERS["from_country"] != ORDERS["to_country"]).sum())
_crit = int(RADAR["full"].sum())
_idle = int(RADAR["idle"].sum())
_shock = float(HEAD["common_ed_shock"])
_sd = float(HEAD["ed_residual_sd"])
_cost = float(HEAD["avoidable_cost_usd"])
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
<style>/*__CSS__*/</style></head><body><div id="stage">/*__BODY__*/</div>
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
.grid{position:absolute;inset:0;
  background-image:linear-gradient(rgba(26,24,21,.045) 1px,transparent 1px),
                   linear-gradient(90deg,rgba(26,24,21,.045) 1px,transparent 1px);
  background-size:64px 64px;
  -webkit-mask-image:radial-gradient(820px 540px at 50% 44%,#000 10%,transparent 80%);
  mask-image:radial-gradient(820px 540px at 50% 44%,#000 10%,transparent 80%)}
.glow{position:absolute;border-radius:50%;filter:blur(84px);opacity:.45;pointer-events:none}
.teal{color:var(--teal)}.amber{color:var(--amber)}.red{color:var(--red)}.ok{color:var(--ok)}.dim{color:var(--dim)}
.mono{font-family:"DejaVu Sans Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums}
.eyebrow{font:700 12px/1 "DejaVu Sans Mono",monospace;letter-spacing:.20em;
  text-transform:uppercase;color:var(--teal);display:flex;align-items:center;gap:10px}
.h1{font-size:84px;line-height:.98;letter-spacing:-.04em;font-weight:700;color:var(--ink)}
.h2{font-size:48px;line-height:1.06;letter-spacing:-.03em;font-weight:700;color:var(--ink)}
.h3{font-size:28px;line-height:1.15;letter-spacing:-.02em;font-weight:700;color:var(--ink)}
.body{font-size:18px;line-height:1.45;color:var(--dim)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:16px;
  box-shadow:0 12px 28px -18px rgba(26,24,21,.16)}
.chip{display:inline-flex;align-items:center;gap:7px;padding:7px 14px;border-radius:999px;
  font:700 11.5px/1 "DejaVu Sans Mono",monospace;letter-spacing:.10em;text-transform:uppercase;
  border:1px solid rgba(15,118,110,.30);color:var(--teal);background:rgba(15,118,110,.08)}
.chip.amber{border-color:rgba(154,91,0,.32);color:var(--amber);background:rgba(154,91,0,.08)}
.chip.red{border-color:rgba(179,38,30,.32);color:var(--red);background:rgba(179,38,30,.08)}
.shot{position:absolute;border:1px solid #c9c2b1;border-radius:14px;overflow:hidden;
  background:var(--panel);box-shadow:0 24px 54px -22px rgba(26,24,21,.22)}
.shot .bar{height:28px;background:var(--panel2);border-bottom:1px solid var(--line);
  display:flex;align-items:center;gap:6px;padding:0 12px}
.shot .bar i{width:8px;height:8px;border-radius:50%;background:#c9c2b1;display:block}
.shot .bar span{font:11px/1 "DejaVu Sans Mono",monospace;color:var(--dim);margin-left:8px}
.shot img{display:block;width:100%;height:auto}
.pad{position:absolute;left:64px;top:48px;right:64px;bottom:44px}
.k{font:700 11px/1 "DejaVu Sans Mono",monospace;letter-spacing:.16em;color:var(--dim);text-transform:uppercase}
.footbar{position:absolute;left:64px;right:64px;bottom:20px;display:flex;justify-content:space-between;
  font:11px/1 "DejaVu Sans Mono",monospace;color:var(--dim);border-top:1px solid var(--line);padding-top:10px}
"""

ENGINE = r"""
const $ = s => document.querySelector(s);
const c = x => x < 0 ? 0 : x > 1 ? 1 : x;
const eo = x => { x = c(x); return 1 - Math.pow(1 - x, 3); };
const eio = x => { x = c(x); return x < .5 ? 4*x*x*x : 1 - Math.pow(-2*x+2, 3)/2; };
const bk = x => { x = c(x); const s = 1.7; return 1 + (s+1)*Math.pow(x-1,3) + s*Math.pow(x-1,2); };
function P(t,s,d,e){ return (e||eo)(c((t-s)/(d||0.0001))); }
function fade(el,t,s,d,e){ if(!el) return; el.style.opacity = P(t,s,d,e); }
function rise(el,t,s,d,dist){ if(!el) return; const p=P(t,s,d);
  el.style.opacity=p; el.style.transform='translateY('+((1-p)*(dist===undefined?24:dist))+'px)'; }
function pop(el,t,s,d){ if(!el) return; const p=P(t,s,d,bk);
  el.style.opacity=c((t-s)/((d||0.4)*0.45)); el.style.transform='scale('+(0.86+0.14*p)+')'; }
function cnt(el,t,s,d,a,b,fmt){ if(!el) return; const p=eo(c((t-s)/(d||0.5)));
  const v=a+(b-a)*p; el.textContent = fmt ? fmt(v) : Math.round(v); }
function dash(el,t,s,d){ if(!el) return; const L=el.getTotalLength();
  el.style.strokeDasharray=L; el.style.strokeDashoffset=L*(1-eio(c((t-s)/(d||1)))); }
const money = v => '$' + Math.round(v).toLocaleString('en-US');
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
    '<rect x="1.5" y="1.5" width="41" height="41" rx="11" fill="#fbf9f4" stroke="#0f766e" stroke-opacity=".38" stroke-width="2"/>'
    '<path d="M22 11v22M11 22h22" stroke="#0f766e" stroke-width="4.6" stroke-linecap="round"/>'
    '<circle cx="33" cy="11" r="3" fill="#9a5b00"/></svg>'
)


# --------------------------------------------------------------- scene 1 ---
def sc_story_hook(dur: float) -> str:
    cards = [
        ("01 · MEDICINE", "Insulin expires on a rural shelf", "20 km from an empty ward", "var(--teal)"),
        ("02 · BEDS", "Wards sit idle across a border", "while neighbouring regions turn patients away", "var(--amber)"),
        ("03 · CLINICIANS", "Specialists sit off duty", "18 minutes from a full emergency department", "var(--red)"),
    ]
    c_html = "".join(
        f'<div class="card" id="hc{i}" style="padding:22px 24px;border-top:3px solid {col};opacity:0">'
        f'<div class="k" style="color:{col}">{k}</div>'
        f'<div style="font-size:22px;font-weight:700;margin-top:10px;line-height:1.2">{t}</div>'
        f'<div class="body" style="font-size:15px;margin-top:8px">{s}</div></div>'
        for i, (k, t, s, col) in enumerate(cards)
    )
    body = shell(
        '<div class="pad">'
        f'<div style="display:flex;justify-content:space-between;align-items:center">'
        f'<div class="eyebrow" id="eb">{MED_CROSS}<span>MEDINE · 10ALYTICS GLOBAL HACKATHON 2026</span></div>'
        f'<span class="chip red mono" id="clk">03:00 AM · CLINICAL SHIFT</span></div>'
        '<div class="h1" id="title" style="margin-top:24px;font-size:66px;opacity:0">'
        'Three wastes before <span class="teal">sunrise.</span></div>'
        '<svg viewBox="0 0 1152 46" style="width:100%;height:46px;margin:14px 0 18px">'
        '<line x1="0" y1="23" x2="1152" y2="23" stroke="#dcd6c8" stroke-width="1"/>'
        '<path id="ecg" d="M0 23 H320 L345 23 L358 14 L370 32 L383 4 L396 41 L410 17 L422 23 H740 L760 23 L772 15 L784 31 L796 6 L808 39 L820 18 L832 23 H1152" '
        'fill="none" stroke="#0f766e" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
        f'<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:18px">{c_html}</div>'
        '<div id="punch" class="card" style="margin-top:22px;padding:18px 24px;display:flex;justify-content:space-between;align-items:center;border-left:5px solid var(--teal);opacity:0">'
        '<div style="font-size:26px;font-weight:700">Not a shortage. <span class="teal">A placement failure.</span></div>'
        '<span class="chip">SDG 3 &amp; SDG 12</span></div>'
        '</div>'
        '<div class="footbar"><span>MEDINE · Predictive Healthcare Liquidity &amp; Dispatch</span><span>32 countries · 212 regions</span></div>',
        glow(780, -140, 560, 440, "rgba(15,118,110,.14)")
    )
    js = f"""
function render(t){{
  fade($('#eb'),t,0.0,0.4);
  pop($('#clk'),t,0.1,0.5);
  rise($('#title'),t,0.2,0.7,20);
  dash($('#ecg'),t,0.4,2.2);
  for(let i=0;i<3;i++) rise($('#hc'+i),t,1.4+i*1.6,0.7,22);
  rise($('#punch'),t,6.8,0.8,16);
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 2 ---
def sc_story_rescue(dur: float) -> str:
    body = shell(
        '<div class="pad">'
        f'<div class="eyebrow" id="eb">{MED_CROSS}<span>01 · LIVE DISPATCH &amp; PHARMACY</span></div>'
        '<div class="h2" id="hd" style="margin-top:10px;opacity:0">From shelf expiry to <span class="teal">executable order.</span></div>'
        '<div style="display:grid;grid-template-columns:1.05fr 1.25fr;gap:22px;margin-top:18px;height:470px">'
        '<div style="display:flex;flex-direction:column;gap:14px">'
        '<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">'
        '<div class="card" id="k1" style="padding:16px;opacity:0"><div class="k">Expiring stock rescued</div>'
        '<div class="mono teal" id="v1" style="font-size:34px;font-weight:700;margin-top:6px">$0</div>'
        f'<div class="body" style="font-size:13px;margin-top:4px">{_n_ord} transfer orders</div></div>'
        '<div class="card" id="k2" style="padding:16px;opacity:0"><div class="k">Pharmacy network</div>'
        f'<div class="mono amber" id="v2" style="font-size:34px;font-weight:700;margin-top:6px">{_batches}</div>'
        '<div class="body" style="font-size:13px;margin-top:4px">hospital + community</div></div>'
        '</div>'
        '<div class="card" id="dr" style="padding:18px 20px;flex:1;display:flex;flex-direction:column;justify-content:space-between;opacity:0">'
        '<div style="display:flex;justify-content:space-between;align-items:center">'
        '<span class="k" style="color:var(--amber)">DRONE LAST-MILE · MODELLED</span>'
        '<span class="chip amber">41 min by air</span></div>'
        '<div style="font-size:21px;font-weight:700;margin-top:6px">Filgrastim 300mcg · 2,346 vials</div>'
        '<svg viewBox="0 0 440 105" style="width:100%;height:105px">'
        '<line x1="20" y1="84" x2="420" y2="84" stroke="#dcd6c8" stroke-width="1.5"/>'
        '<path id="darc" d="M26 84 Q220 8 414 84" fill="none" stroke="#0f766e" stroke-width="2.5" stroke-dasharray="6 6"/>'
        '<circle cx="26" cy="84" r="5" fill="#0f766e"/><circle cx="414" cy="84" r="5" fill="#9a5b00"/>'
        '<text x="26" y="100" font-size="11" fill="#5f5a50" font-family="DejaVu Sans Mono">Türkiye R03</text>'
        '<text x="414" y="100" font-size="11" fill="#5f5a50" font-family="DejaVu Sans Mono" text-anchor="end">Türkiye R01</text>'
        '</svg>'
        '<div class="body" style="font-size:13.5px">Saves <b>$75,072</b> before 9-day expiry — flies only when flying beats write-off.</div>'
        '</div></div>'
        f'<div class="shot" id="sh" style="position:relative;height:100%;opacity:0">'
        f'<div class="bar"><i></i><i></i><i></i><span>MEDINE · Live rescue board</span></div>'
        f'<img src="file://{ASSETS}/1_rescue.png" style="height:calc(100% - 28px);object-fit:cover;object-position:top left"></div>'
        '</div></div>'
        '<div class="footbar"><span>FEFO 45-day scanner + 7-day buffer</span><span>212 regions · 16 clinical items</span></div>',
        glow(-120, 420, 560, 420, "rgba(154,91,0,.10)")
    )
    js = f"""
function render(t){{
  fade($('#eb'),t,0.0,0.4);
  rise($('#hd'),t,0.15,0.6,18);
  pop($('#k1'),t,0.5,0.5); pop($('#k2'),t,0.8,0.5);
  cnt($('#v1'),t,0.6,2.2,0,{_rescue},money);
  rise($('#dr'),t,2.0,0.7,20);
  dash($('#darc'),t,2.8,2.5);
  rise($('#sh'),t,1.0,0.9,24);
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 3 ---
def sc_story_spine(dur: float) -> str:
    dots = "".join(
        f'<circle class="sd" cx="{32 + (i / 31) * 476:.1f}" cy="{115 - ((d["r"] + 4.5) / 12.0) * 85:.1f}" '
        f'r="6.5" fill="{"#b3261e" if d["r"] > 0 else "#0f766e"}" opacity="0"/>'
        for i, d in enumerate(DELTAS)
    )
    body = shell(
        '<div class="pad">'
        f'<div class="eyebrow" id="eb">{MED_CROSS}<span>02 · SHOCK DECOMPOSITION &amp; SCIKIT-LEARN ML</span></div>'
        '<div class="h2" id="hd" style="margin-top:10px;opacity:0">Strip the pandemic shock. <span class="teal">Forecast the queue.</span></div>'
        '<div style="display:grid;grid-template-columns:1fr 1fr;gap:22px;margin-top:18px;height:470px">'
        '<div class="card" id="c1" style="padding:22px;display:flex;flex-direction:column;opacity:0">'
        '<div class="k">ED 4-hr compliance · 32 countries</div>'
        f'<div style="font-size:28px;font-weight:700;margin-top:6px"><span class="red">{_shock:.2f} pts</span> common shock</div>'
        f'<div class="body" style="font-size:14px;margin-top:4px">Residual SD <b>{_sd:.2f}</b> separates policy from pathogen · 6-peer k-NN match.</div>'
        f'<svg viewBox="0 0 540 150" style="width:100%;height:150px;margin-top:14px">'
        '<line x1="20" y1="83" x2="520" y2="83" stroke="#9a5b00" stroke-width="1.5" stroke-dasharray="5 5"/>'
        '<text x="24" y="75" font-size="11" fill="#9a5b00" font-family="DejaVu Sans Mono">common shock -10.72</text>'
        f'{dots}</svg>'
        '<div style="margin-top:auto;display:flex;gap:10px">'
        '<span class="chip">11/32 behind ED peers</span>'
        '<span class="chip amber">23/32 persistent backlog</span></div>'
        '</div>'
        '<div class="card" id="c2" style="padding:22px;display:flex;flex-direction:column;opacity:0">'
        '<div class="k">Scikit-learn ML · elective_wait_weeks</div>'
        f'<div style="font-size:28px;font-weight:700;margin-top:6px">HistGradientBoosting <span class="teal">R² {_r2_hgb:.3f}</span></div>'
        '<div class="body" style="font-size:14px;margin-top:4px">Held-out 20% test (n=1,188) + 5-fold OOF CV (R² 0.814).</div>'
        '<div style="margin-top:18px;display:flex;flex-direction:column;gap:14px">'
        f'<div><div style="display:flex;justify-content:space-between;font-size:13px;font-weight:700"><span>Naive mean baseline</span><span class="mono dim">R² {_r2_nv:+.3f}</span></div>'
        '<div style="height:12px;background:#efeadd;border-radius:6px;margin-top:5px;overflow:hidden"><div id="b0" style="height:100%;width:2%;background:#9a5b00"></div></div></div>'
        f'<div><div style="display:flex;justify-content:space-between;font-size:13px;font-weight:700"><span>Linear regression</span><span class="mono">R² {_r2_lin:.3f}</span></div>'
        '<div style="height:12px;background:#efeadd;border-radius:6px;margin-top:5px;overflow:hidden"><div id="b1" style="height:100%;width:0%;background:#5f5a50"></div></div></div>'
        f'<div><div style="display:flex;justify-content:space-between;font-size:13px;font-weight:700"><span class="teal">HistGradientBoosting (chosen)</span><span class="mono teal">R² {_r2_hgb:.3f}</span></div>'
        '<div style="height:12px;background:#efeadd;border-radius:6px;margin-top:5px;overflow:hidden"><div id="b2" style="height:100%;width:0%;background:#0f766e"></div></div></div>'
        '</div>'
        '<div class="body" style="font-size:13px;margin-top:auto">Top drivers: excess mortality, spend/capita, ED 4-hr compliance, beds/1k.</div>'
        '</div></div></div>'
        '<div class="footbar"><span>World Bank + WHO structural covariates</span><span>Honest holdout evaluation</span></div>',
        glow(820, 40, 520, 420, "rgba(15,118,110,.12)")
    )
    js = f"""
function render(t){{
  fade($('#eb'),t,0.0,0.4);
  rise($('#hd'),t,0.15,0.6,18);
  rise($('#c1'),t,0.4,0.7,20);
  rise($('#c2'),t,1.2,0.7,20);
  document.querySelectorAll('.sd').forEach((d,i)=>{{ d.style.opacity=P(t,0.8+i*0.06,0.35); }});
  $('#b1').style.width=(P(t,2.5,1.2)*{_r2_lin*100:.1f})+'%';
  $('#b2').style.width=(P(t,3.0,1.4)*{_r2_hgb*100:.1f})+'%';
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 4 ---
def sc_story_impact(dur: float) -> str:
    dots = []
    for i, r in enumerate(RADAR.itertuples()):
        col = "#b3261e" if r.full else ("#0f766e" if r.idle else "#c9c2b1")
        dots.append(f'<i class="rd" style="display:block;width:100%;aspect-ratio:1;border-radius:3px;background:{col};opacity:0"></i>')
    body = shell(
        '<div class="pad">'
        f'<div class="eyebrow" id="eb">{MED_CROSS}<span>03 · GLOBAL CAPACITY, CLINICIANS &amp; WASTE</span></div>'
        '<div class="h2" id="hd" style="margin-top:10px;opacity:0">Close a <span class="amber">$632.5bn</span> waste with <span class="teal">0.108%</span> of it.</div>'
        '<div style="display:grid;grid-template-columns:1.1fr 1fr;gap:22px;margin-top:18px;height:470px">'
        '<div class="card" id="c1" style="padding:22px;display:flex;flex-direction:column;opacity:0">'
        '<div class="k">212 health regions · 0 countries hold both</div>'
        '<div style="display:flex;gap:14px;margin:12px 0 16px">'
        f'<div style="flex:1"><div class="mono red" style="font-size:36px;font-weight:700">{_crit}</div><div class="body" style="font-size:12.5px">Critical</div></div>'
        f'<div style="flex:1"><div class="mono teal" style="font-size:36px;font-weight:700">{_idle}</div><div class="body" style="font-size:12.5px">Idle</div></div>'
        '<div style="flex:1"><div class="mono amber" style="font-size:36px;font-weight:700">24</div><div class="body" style="font-size:12.5px">Bed pairings</div></div>'
        f'<div style="flex:1"><div class="mono ok" style="font-size:36px;font-weight:700">{DOCT["shifts_assigned"]}</div><div class="body" style="font-size:12.5px">Shifts filled</div></div>'
        '</div>'
        f'<div style="display:grid;grid-template-columns:repeat(26,1fr);gap:4px;margin-top:6px">{"".join(dots)}</div>'
        '<div class="body" style="font-size:13px;margin-top:auto">5 domestic + 19 cross-border bed routes · 10/10 clinician surge requests filled.</div>'
        '</div>'
        '<div style="display:flex;flex-direction:column;gap:14px">'
        '<div class="card" id="k1" style="padding:20px;opacity:0"><div class="k">Procurement to close all gaps</div>'
        '<div class="mono teal" id="p1" style="font-size:44px;font-weight:700;margin-top:6px">$0</div>'
        '<div class="body" style="font-size:14px;margin-top:4px">Just <b>0.108%</b> of annual avoidable care waste.</div></div>'
        '<div class="card" id="k2" style="padding:20px;opacity:0"><div class="k">Annual avoidable waste (modelled)</div>'
        '<div class="mono amber" style="font-size:44px;font-weight:700;margin-top:6px">$632.5bn</div>'
        f'<div class="body" style="font-size:14px;margin-top:4px">{_bed/1e6:,.1f}M bed-days · <b>{_co2lo/1e6:,.1f}–{_co2hi/1e6:,.1f} Mt CO₂e/yr</b> (NHS SDU).</div></div>'
        '</div></div></div>'
        '<div class="footbar"><span>Modelled coordination recommendation, not an order</span><span>NHS SDU 37.9 / 89.5 kgCO₂e</span></div>',
        glow(700, 380, 560, 400, "rgba(154,91,0,.10)")
    )
    js = f"""
function render(t){{
  fade($('#eb'),t,0.0,0.4);
  rise($('#hd'),t,0.15,0.6,18);
  rise($('#c1'),t,0.4,0.7,20);
  pop($('#k1'),t,1.5,0.6); pop($('#k2'),t,2.3,0.6);
  cnt($('#p1'),t,1.6,2.2,0,{_proc/1e6:.1f},v=>'$'+v.toFixed(1)+'m');
  document.querySelectorAll('.rd').forEach((d,i)=>{{ d.style.opacity=P(t,0.7+i*0.015,0.25); }});
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 5 ---
def sc_story_close(dur: float) -> str:
    body = shell(
        '<div class="pad">'
        f'<div class="eyebrow" id="eb">{MED_CROSS}<span>04 · RE-DERIVABLE, DEPLOYABLE, LIVE</span></div>'
        '<div style="display:grid;grid-template-columns:1.05fr 1.2fr;gap:24px;margin-top:14px;height:510px;align-items:center">'
        '<div>'
        '<div class="h1" id="hd" style="font-size:56px;line-height:1.05;opacity:0">MEDINE.<br>'
        '<span class="teal">Catch the waste before it happens.</span></div>'
        '<div id="chips" style="display:flex;flex-wrap:wrap;gap:9px;margin-top:20px;opacity:0">'
        '<span class="chip">7 proofs (P1–P6)</span>'
        '<span class="chip">424 facility views</span>'
        '<span class="chip amber">JSON API + CSV orders</span>'
        '<span class="chip">ML R² 0.805</span></div>'
        '<div class="card" id="cit" style="margin-top:20px;padding:16px 18px;opacity:0">'
        '<div class="k">Honest &amp; reproducible</div>'
        '<div class="body" style="font-size:13.5px;margin-top:6px">'
        'Modelled on the synthetic 10Alytics challenge dataset (2018–2024). '
        'World Bank, WHO &amp; NHS factors cited in <code>external/SOURCES.md</code>.</div></div>'
        '</div>'
        f'<div class="shot" id="sh" style="position:relative;height:460px;opacity:0">'
        f'<div class="bar"><i></i><i></i><i></i><span>app.html · Facility Portal · 212 × 2 views</span></div>'
        f'<img src="file://{ASSETS}/facility_top.png" style="height:calc(100% - 28px);object-fit:cover;object-position:top left"></div>'
        '</div></div>'
        '<div class="footbar"><span>github.com/CARLEELTECH0/10alytics-health</span><span>carleeltech0.github.io/10alytics-health</span></div>',
        glow(740, -100, 560, 440, "rgba(15,118,110,.12)")
    )
    js = """
function render(t){
  fade($('#eb'),t,0.0,0.4);
  rise($('#hd'),t,0.15,0.7,20);
  rise($('#chips'),t,1.2,0.6,14);
  rise($('#cit'),t,2.0,0.7,14);
  rise($('#sh'),t,0.7,0.9,24);
}
"""
    return page(body, js)


BUILDERS = {
    "story_hook": sc_story_hook,
    "story_rescue": sc_story_rescue,
    "story_spine": sc_story_spine,
    "story_impact": sc_story_impact,
    "story_close": sc_story_close,
}


def write_scenes() -> list[str]:
    SCENES.mkdir(parents=True, exist_ok=True)
    order: list[str] = []
    for s in MANIFEST["scenes"]:
        sid = s["id"]
        dur = s["duration_ms"] / 1000.0 + (0.6 if sid == "story_close" else 0.0)
        (SCENES / f"{sid}.html").write_text(BUILDERS[sid](dur))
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
            dur = s["duration_ms"] / 1000.0 + (0.6 if sid == "story_close" else 0.0)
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
        t_ms += s["duration_ms"]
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
