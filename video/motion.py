"""Render the MEDINE pitch video as motion graphics, frame-exact to narration.

The previous cut was a screen recording: accurate, but static. This rebuilds the
picture as authored motion — kinetic type, counters, drawn charts, route arcs,
a real order card filling in — while keeping the real app screenshots as proof
segments, so the video is *designed* without becoming a fiction.

Every scene is a self-contained HTML file that exposes ``window.pynkSeek(t)``:
a pure function of time that writes styles directly. No animation library, no
randomness, no timers — so frame N is identical on every run and the picture can
be cut to the narration's measured durations exactly.

    ./.venv/bin/python video/motion.py

Writes video/medine_demo.mp4 (target well under the 10 MB submission cap).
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
OUT = VID / "medine_demo.mp4"

W, H, FPS = 1280, 720, 25
SIZE_TARGET_B = 9_400_000
AUDIO_KBPS = 72

sys.path.insert(0, str(ROOT / "src"))
BUNDLE = pickle.loads((ROOT / "out" / "analysis.pkl").read_bytes())
HEAD = json.loads((ROOT / "out" / "headline.json").read_text())
MANIFEST = json.loads((VID / "narration_manifest.json").read_text())
BY_ID = {s["id"]: s for s in MANIFEST["scenes"]}

STOCK = BUNDLE["stock"]["totals"]
DOCT = BUNDLE["doctors"]["totals"]
ORDERS = BUNDLE["orders"]
RADAR = BUNDLE["radar"]

_at_risk = STOCK["at_risk_usd"]
_rescue = STOCK["rescuable_usd"]
_n_ord = len(ORDERS)
_qty = int(ORDERS["qty"].sum())
_xb = int((ORDERS["from_country"] != ORDERS["to_country"]).sum())
_crit = int(RADAR["full"].sum())
_idle = int(RADAR["idle"].sum())
_shock = float(HEAD["common_ed_shock"])
_sd = float(HEAD["ed_residual_sd"])
_lo, _hi = HEAD["ed_decline_range"]
_spread = abs(_hi - _lo)
_co2lo, _co2hi = HEAD["co2e_tonnes_low"], HEAD["co2e_tonnes_high"]
_cost = HEAD["avoidable_cost_usd"]
_bed = HEAD["avoidable_bed_days"]
_proc = HEAD["procurement_to_close_usd"]
_behind_ed = HEAD["behind_ed"]
_behind_wait = HEAD["behind_wait"]

_ed = BUNDLE["decomposition"]
_ed = _ed[_ed["metric"].astype(str).str.startswith("ED")].sort_values("delta")
DELTAS = [{"c": r.country, "d": round(float(r.delta), 2), "r": round(float(r.residual), 2)}
          for r in _ed.itertuples()]
_ge = BUNDLE["gap_ed"].set_index("country")["verdict"]
_gw = BUNDLE["gap_wait"].set_index("country")["verdict"]
PEERS = [{"c": c, "ed": _ge.get(c), "wait": _gw.get(c),
          "split": _ge.get(c) != _gw.get(c)} for c in _ge.index]
DISAGREE = sum(1 for p in PEERS if p["split"])

TEMPLATE = """<!doctype html><html><head><meta charset="utf-8">
<style>/*__CSS__*/</style></head><body><div id="stage">/*__BODY__*/</div>
<script>/*__JS__*/
window.pynkSeek = render;
render(0);
document.fonts.ready.then(() => { render(0); });
</script></body></html>"""

CSS = r"""
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1280px;height:720px;overflow:hidden;background:#06080c;color:#f2f5f8;
  font-family:"Liberation Sans",Arial,Helvetica,sans-serif;-webkit-font-smoothing:antialiased;
  text-rendering:optimizeLegibility}
#stage{position:relative;width:1280px;height:720px;overflow:hidden}
.grid{position:absolute;inset:0;
  background-image:linear-gradient(rgba(255,255,255,.055) 1px,transparent 1px),
                   linear-gradient(90deg,rgba(255,255,255,.055) 1px,transparent 1px);
  background-size:80px 80px;
  -webkit-mask-image:radial-gradient(780px 520px at 50% 44%,#000 6%,transparent 78%);
  mask-image:radial-gradient(780px 520px at 50% 44%,#000 6%,transparent 78%)}
.glow{position:absolute;border-radius:50%;filter:blur(84px);opacity:.5;pointer-events:none}
.teal{color:#3ee0c4}.amber{color:#f5b754}.red{color:#ff6b6b}.dim{color:#8b97a8}.ink{color:#f2f5f8}
.mono{font-family:"DejaVu Sans Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums}
.eyebrow{font:700 12px/1 "DejaVu Sans Mono",monospace;letter-spacing:.24em;
  text-transform:uppercase;color:#3ee0c4}
.h1{font-size:88px;line-height:.97;letter-spacing:-.042em;font-weight:700}
.h2{font-size:52px;line-height:1.05;letter-spacing:-.036em;font-weight:700}
.h3{font-size:32px;line-height:1.12;letter-spacing:-.022em;font-weight:700}
.body{font-size:19px;line-height:1.45;color:#a8b3c2}
.card{background:linear-gradient(180deg,rgba(255,255,255,.052),rgba(255,255,255,.014));
  border:1px solid rgba(255,255,255,.10);border-radius:16px}
.chip{display:inline-block;padding:8px 14px;border-radius:999px;font:700 12px/1 "DejaVu Sans Mono",monospace;
  letter-spacing:.14em;text-transform:uppercase;border:1px solid rgba(62,224,196,.34);
  color:#3ee0c4;background:rgba(62,224,196,.10)}
.shot{position:absolute;border:1px solid rgba(255,255,255,.16);border-radius:12px;overflow:hidden;
  background:#0b1018;box-shadow:0 42px 84px -30px rgba(0,0,0,.92)}
.shot .bar{height:30px;background:rgba(255,255,255,.05);border-bottom:1px solid rgba(255,255,255,.10);
  display:flex;align-items:center;gap:6px;padding:0 12px}
.shot .bar i{width:7px;height:7px;border-radius:50%;background:#39414f;display:block}
.shot .bar span{font:11px/1 "DejaVu Sans Mono",monospace;color:#7e8a9a;margin-left:8px}
.shot img{display:block;width:100%;transform-origin:50% 45%}
.dot{position:absolute;width:9px;height:9px;border-radius:50%;background:#3a4453}
.bar-v{position:absolute;bottom:0;width:22px;border-radius:4px 4px 0 0}
.tick{font:11px/1 "DejaVu Sans Mono",monospace;color:#6f7b8c}
.pad{position:absolute;left:72px;top:64px;right:72px}
.rule{height:1px;background:linear-gradient(90deg,rgba(255,255,255,.22),rgba(255,255,255,0))}
.k{font:700 11px/1 "DejaVu Sans Mono",monospace;letter-spacing:.2em;color:#8b97a8;text-transform:uppercase}
.tag{display:inline-block;padding:3px 9px;border-radius:6px;font:700 10px/1.4 "DejaVu Sans Mono",monospace;
  letter-spacing:.12em;text-transform:uppercase}
.row{border:1px solid rgba(255,255,255,.09);border-radius:11px;background:rgba(255,255,255,.026)}
.vig{position:absolute;inset:0;pointer-events:none;
  background:radial-gradient(120% 90% at 50% 45%,transparent 55%,rgba(0,0,0,.55) 100%)}
"""

ENGINE = r"""
const $ = s => document.querySelector(s);
const c = x => x < 0 ? 0 : x > 1 ? 1 : x;
const eo = x => { x = c(x); return 1 - Math.pow(1 - x, 3); };
const eio = x => { x = c(x); return x < .5 ? 4*x*x*x : 1 - Math.pow(-2*x+2, 3)/2; };
const bk = x => { x = c(x); const s = 1.9; return 1 + (s+1)*Math.pow(x-1,3) + s*Math.pow(x-1,2); };
function P(t,s,d,e){ return (e||eo)(c((t-s)/(d||0.0001))); }
function fade(el,t,s,d,e){ if(!el) return; el.style.opacity = P(t,s,d,e); }
function rise(el,t,s,d,dist,e){ if(!el) return; const p=P(t,s,d,e);
  el.style.opacity=p; el.style.transform='translateY('+((1-p)*(dist===undefined?26:dist))+'px)'; }
function slide(el,t,s,d,dist,e){ if(!el) return; const p=P(t,s,d,e);
  el.style.opacity=p; el.style.transform='translateX('+((1-p)*(dist===undefined?-46:dist))+'px)'; }
function pop(el,t,s,d){ if(!el) return; const p=P(t,s,d,bk);
  el.style.opacity=c((t-s)/(d*0.45)); el.style.transform='scale('+(0.84+0.16*p)+')'; }
function cnt(el,t,s,d,a,b,fmt){ if(!el) return; const p=eo(c((t-s)/d));
  const v=a+(b-a)*p; el.textContent = fmt ? fmt(v) : Math.round(v); }
function typ(el,t,s,d,txt){ if(!el) return; const p=c((t-s)/d);
  const n=Math.round(txt.length*p); if(el.textContent!==txt.slice(0,n)) el.textContent=txt.slice(0,n); }
function dash(el,t,s,d){ if(!el) return; const L=el.getTotalLength();
  el.style.strokeDasharray=L; el.style.strokeDashoffset=L*(1-eio(c((t-s)/d))); }
function beats(el,t,arr){ if(!el) return; let x='';
  for(const it of arr){ if(t>=it[0]) x=it[1]; } if(el.textContent!==x) el.textContent=x; }
const money = v => '$' + Math.round(v).toLocaleString('en-US');
const moneyM = v => '$' + (v/1e6).toFixed(1) + 'M';
"""


def page(body: str, js: str, css: str = "") -> str:
    return (TEMPLATE.replace("/*__CSS__*/", CSS + css)
                    .replace("/*__BODY__*/", body)
                    .replace("/*__JS__*/", ENGINE + "\n" + js))


def glow(x, y, w, h, colour, op=.5):
    return (f'<div class="glow" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;'
            f'background:{colour};opacity:{op}"></div>')


def shell(inner: str, extra_glow: str = "") -> str:
    return ('<div class="grid"></div>' + extra_glow + inner + '<div class="vig"></div>')


# --------------------------------------------------------------- scene 1 ---
def sc_title(dur: float) -> str:
    body = shell(
        f'<div class="pad"><div class="eyebrow" id="eb">10Alytics Global Hackathon 2026 · Track 1 Health</div>'
        f'<div class="h1" id="word" style="margin-top:34px;font-size:132px;letter-spacing:-.05em"></div>'
        f'<div class="h3 dim" id="sub" style="margin-top:26px;font-weight:400;max-width:24ch"></div>'
        f'<div style="margin-top:46px;display:flex;gap:12px" id="chips"></div>'
        f'</div>'
        f'<svg id="ring" width="420" height="420" style="position:absolute;right:60px;top:150px;opacity:.9">'
        f'<circle cx="210" cy="210" r="168" fill="none" stroke="rgba(62,224,196,.18)" stroke-width="1"/>'
        f'<circle cx="210" cy="210" r="118" fill="none" stroke="rgba(62,224,196,.12)" stroke-width="1"/>'
        f'<circle cx="210" cy="210" r="70" fill="none" stroke="rgba(62,224,196,.10)" stroke-width="1"/>'
        f'<path id="arc1" d="M210 42 A168 168 0 0 1 378 210" fill="none" stroke="#3ee0c4" stroke-width="2"/>'
        f'<path id="arc2" d="M210 92 A118 118 0 0 0 92 210" fill="none" stroke="#f5b754" stroke-width="2"/>'
        f'<circle cx="210" cy="210" r="4" fill="#3ee0c4"/></svg>',
        glow(720, -180, 700, 520, "rgba(62,224,196,.16)") +
        glow(-120, 420, 620, 420, "rgba(245,183,84,.09)"))

    js = f"""
const DUR={dur};
const W='MEDINE';
function render(t){{
  const el=$('#word');
  const p=c(t/1.15);
  let html='';
  for(let i=0;i<W.length;i++){{
    const q=c((t-0.10*i)/0.55);
    const e=eo(q);
    html+='<span style="display:inline-block;transform:translateY('+((1-e)*70)+'px);opacity:'+e+'">'+W[i]+'</span>';
  }}
  el.innerHTML=html;
  fade($('#eb'),t,0.15,0.7);
  rise($('#sub'),t,0.75,0.9,18);
  beats($('#sub'),t,[[0.75,'Predictive Healthcare Liquidity & Dispatch Network']]);
  const chips=[['MEDICINE','5.4s'],['BEDS','6.6s'],['CLINICIANS','7.8s']];
  const box=$('#chips');
  if(!box.dataset.built){{
    box.innerHTML=chips.map((x,i)=>'<span class="chip" id="ch'+i+'">'+x[0]+'</span>').join('');
    box.dataset.built='1';
  }}
  chips.forEach((x,i)=>{{ pop($('#ch'+i),t,5.4+i*1.1,0.6); }});
  fade($('#ring'),t,1.2,1.4);
  dash($('#arc1'),t,1.6,2.4);
  dash($('#arc2'),t,2.6,2.4);
  const z=1+0.03*c((t-7)/4);
  $('#stage').style.transform='scale('+z.toFixed(4)+')';
  $('#stage').style.transformOrigin='50% 46%';
}}
"""
    return page(body, js, "#stage{transition:none}")


# --------------------------------------------------------------- scene 2 ---
def sc_problem(dur: float) -> str:
    cards = [
        ("MEDICINE", "expires on a shelf,<br>20 km from the ward", "#3ee0c4"),
        ("BEDS", "sit empty while the<br>next region turns us away", "#f5b754"),
        ("CLINICIANS", "are off duty, 18 minutes<br>from a full department", "#ff6b6b"),
    ]
    card_html = "".join(
        f'<div class="card" id="c{i}" style="position:absolute;left:{72+i*384}px;top:300px;'
        f'width:348px;height:210px;padding:26px 24px;opacity:0">'
        f'<div class="mono" style="font-size:11px;letter-spacing:.2em;color:{col}">{name}</div>'
        f'<div class="h3" style="margin-top:14px;font-size:25px;line-height:1.22">{txt}</div>'
        f'<div style="position:absolute;left:24px;bottom:20px;width:44px;height:3px;'
        f'background:{col};border-radius:2px" id="u{i}"></div></div>'
        for i, (name, txt, col) in enumerate(cards))

    body = shell(
        f'<div class="pad">'
        f'<div class="eyebrow" id="eb">The waste</div>'
        f'<div class="h2" id="h" style="margin-top:22px;max-width:22ch">Three things are wasted tonight.</div>'
        f'<div class="h3 dim" id="h2b" style="margin-top:10px;font-weight:400;opacity:0">'
        f'None of them is a <span id="shr" style="color:#f2f5f8">shortage</span>.</div>'
        f'</div>{card_html}'
        f'<div style="position:absolute;left:72px;bottom:86px;font-size:26px;letter-spacing:-.02em;'
        f'font-weight:700;opacity:0" id="fin">Every one is a <span class="teal">visibility</span> failure.</div>',
        glow(160, -160, 640, 460, "rgba(62,224,196,.13)") +
        glow(760, 460, 560, 380, "rgba(255,107,107,.08)"))

    js = f"""
const DUR={dur};
function render(t){{
  fade($('#eb'),t,0.1,0.6);
  rise($('#h'),t,0.2,0.9,22);
  fade($('#h2b'),t,1.2,0.7);
  for(let i=0;i<3;i++){{
    pop($('#c'+i),t,2.4+i*1.5,0.75);
    const u=$('#u'+i); if(u) u.style.width=(44*eo(c((t-(2.9+i*1.5))/0.5)))+'px';
  }}
  if(t>9.4){{
    $('#shr').style.textDecoration='line-through';
    $('#shr').style.color='#ff6b6b';
  }}
  const p=eo(c((t-10.2)/0.8));
  $('#fin').style.opacity=p;
  $('#fin').style.transform='translateY('+((1-p)*18)+'px)';
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 3 ---
def sc_app_live(dur: float) -> str:
    stats = [
        ("$456,691", "expiring in 45 days", 3.0),
        ("$378,688", "rescuable tonight", 7.6),
        ("57", "beds idle", 13.2),
        ("31", "shifts matched", 18.0),
    ]
    stat_html = "".join(
        f'<div style="flex:1;opacity:0" id="s{i}">'
        f'<div class="mono" style="font-size:38px;letter-spacing:-.03em;color:{c}">{v}</div>'
        f'<div class="body" style="font-size:14px;margin-top:6px">{lbl}</div></div>'
        for i, (v, lbl, _) in enumerate(stats)
        for c in ["#f2f5f8"])

    body = shell(
        f'<div style="position:absolute;left:72px;top:44px"><div class="eyebrow" id="eb">'
        f'Product · page one</div></div>'
        f'<div class="shot" id="sh" style="left:72px;top:92px;width:1136px;height:442px">'
        f'<div class="bar"><i></i><i></i><i></i><span>MEDINE · Live board · Rescue board</span></div>'
        f'<img id="im" src="file://{ASSETS}/1_rescue.png">'
        f'</div>'
        f'<div class="rule" id="ru" style="position:absolute;left:72px;top:566px;width:1136px;opacity:0"></div>'
        f'<div style="position:absolute;left:72px;top:596px;width:1136px;display:flex;gap:26px">'
        f'{stat_html}</div>'
        f'<div class="body" id="cap" style="position:absolute;left:72px;top:678px;font-size:15px;'
        f'color:#6f7b8c;opacity:0">Nothing here is bought. Nothing is built.</div>',
        glow(900, -120, 620, 420, "rgba(62,224,196,.10)"))

    js = f"""
const DUR={dur};
function render(t){{
  fade($('#eb'),t,0.1,0.6);
  const e=eo(c((t-0.2)/1.0));
  $('#sh').style.opacity=e;
  $('#sh').style.transform='translateY('+((1-e)*26)+'px)';
  const z=1+0.055*c((t-1.5)/(DUR-1.5));
  $('#im').style.transform='scale('+z.toFixed(4)+') translateY('+(-8*c(t/DUR)).toFixed(2)+'%)';
  for(let i=0;i<4;i++){{
    rise($('#s'+i),t,2.6+i*2.4,0.7,16);
  }}
  fade($('#ru'),t,2.3,0.8);
  fade($('#cap'),t,24.0,0.9);
}}
"""
    return page(body, js)


ORDER_COLS = list(ORDERS.columns)


def _order(row) -> dict:
    g = lambda k: row[k]
    return {
        "batch": str(g("batch_id")),
        "item": str(g("item")),
        "qty": int(g("qty")),
        "unit": str(g("unit")),
        "from_region": str(g("from_region")),
        "from_country": str(g("from_country")),
        "to_region": str(g("to_region")),
        "to_country": str(g("to_country")),
        "days": int(g("days_to_expiry")),
        "by": str(g("must_move_by")),
        "value": float(g("value_usd")),
        "route": str(g("route")),
    }


_xb = ORDERS[ORDERS["from_country"] != ORDERS["to_country"]].sort_values(
    "value_usd", ascending=False)
DEMO_ORDER = _order((_xb.iloc[0] if len(_xb) else ORDERS.iloc[0]))

_ins = ORDERS[ORDERS["item"].str.contains("Insulin", case=False, na=False)] \
    .sort_values(["days_to_expiry", "qty"])
if len(_ins) < 3:
    _ins = ORDERS.sort_values(["days_to_expiry", "qty"])
DRUG_ROWS = [{"item": str(r["item"]), "country": str(r["from_country"]),
              "region": str(r["from_region"]).replace(" Region ", " R"),
              "qty": int(r["qty"]), "unit": str(r["unit"]),
              "days": int(r["days_to_expiry"])}
             for _, r in _ins.head(3).iterrows()]

_ISO = dict(zip(BUNDLE["card"]["country_name"], BUNDLE["card"]["iso3"]))
PEER_ROWS = [{"iso": _ISO.get(p["c"], p["c"][:3].upper()), "c": p["c"],
              "ed": p["ed"], "wait": p["wait"]} for p in PEERS]

_sup = BUNDLE["supply"]
_BAND = {"Balanced": 0, "Idle": 1, "Critical": 2}
SUPPLY_PTS = [[round(float(r.capacity_index), 1), round(float(r.demand_index), 1),
               _BAND.get(str(r.stress_band), 0)] for r in _sup.itertuples()]

_PRO = BUNDLE["procurement"].sort_values("cost_per_patient_usd").head(5)
BUDGET_ROWS = [{"region": str(r.system_name), "country": str(r.country_name),
                "band": str(r.stress_band), "cost": float(r.est_cost_usd),
                "patients": int(r.patients_reachable),
                "cpp": float(r.cost_per_patient_usd)} for r in _PRO.itertuples()]


# --------------------------------------------------------------- scene 4 ---
def sc_app_drug(dur: float) -> str:
    colours = ["#3ee0c4", "#f5b754", "#8b97a8"]
    rows = "".join(
        f'<div class="row" id="r{i}" style="position:absolute;left:0;top:{i*78}px;'
        f'width:600px;height:68px;padding:0 20px;display:flex;align-items:center;'
        f'gap:16px;opacity:0">'
        f'<div class="mono" style="font-size:13px;color:#6f7b8c;width:20px">{i + 1}</div>'
        f'<div style="flex:1;min-width:0">'
        f'<div style="font-size:16.5px;font-weight:700;letter-spacing:-.01em">{r["item"]}</div>'
        f'<div class="body" style="font-size:12.5px;margin-top:3px">'
        f'{r["region"]} · {r["country"]}</div></div>'
        f'<div style="text-align:right;white-space:nowrap">'
        f'<div class="mono" style="font-size:21px;color:{colours[i]}">{r["days"]}</div>'
        f'<div class="tick">days left</div></div>'
        f'<div class="mono" style="font-size:12px;color:#8b97a8;width:78px;text-align:right">'
        f'{r["qty"]:,}<br><span class="tick">{r["unit"]}</span></div></div>'
        for i, r in enumerate(DRUG_ROWS))

    body = shell(
        f'<div class="pad"><div class="eyebrow" id="eb">Product · find a medicine</div>'
        f'<div class="h2" id="q" style="margin-top:20px">Who has insulin near me?</div></div>'
        f'<div id="sf" style="position:absolute;left:72px;top:196px;width:600px;height:52px;'
        f'border-radius:999px;border:1px solid rgba(62,224,196,.34);background:rgba(62,224,196,.06);'
        f'display:flex;align-items:center;padding:0 22px;gap:12px;opacity:0">'
        f'<span style="font-size:17px;color:#3ee0c4">⌕</span>'
        f'<span class="mono" id="qt" style="font-size:16px;letter-spacing:.02em"></span>'
        f'<span id="cur" style="width:9px;height:19px;background:#3ee0c4;display:inline-block"></span></div>'
        f'<div id="rl" style="position:absolute;left:72px;top:278px;width:600px">{rows}</div>'
        f'<div class="tick" id="ord" style="position:absolute;left:72px;top:534px;opacity:0">'
        f'ORDERED BY WHICH BATCH DIES FIRST — NOT BY WHICH PILE IS BIGGEST</div>'
        f'<div class="shot" id="sh" style="left:742px;top:150px;width:466px;height:430px">'
        f'<div class="bar"><i></i><i></i><i></i><span>MEDINE · live board · search</span></div>'
        f'<img id="im" src="file://{ASSETS}/4_search.png"></div>'
        f'<div class="h3" id="fin" style="position:absolute;left:72px;bottom:96px;opacity:0">'
        f'The stock is fine. <span class="amber">The placement is not.</span></div>',
        glow(880, -140, 640, 460, "rgba(62,224,196,.10)"))

    js = f"""
const DUR={dur};
let built=false;
function render(t){{
  fade($('#eb'),t,0.1,0.55);
  slide($('#q'),t,0.2,0.8,-40);
  pop($('#sf'),t,0.7,0.6);
  const Q='insulin glargine';
  typ($('#qt'),t,1.3,1.15,Q+' — nearest first');
  $('#cur').style.opacity = (Math.floor(t*1.6)%2)?1:0.12;
  fade($('#rl'),t,2.5,0.4);
  for(let i=0;i<{len(DRUG_ROWS)};i++) slide($('#r'+i),t,2.6+i*1.15,0.7,-34);
  fade($('#ord'),t,6.6,0.7);
  const e=eo(c((t-0.6)/1.0));
  $('#sh').style.opacity=e;
  $('#sh').style.transform='translateY('+((1-e)*30)+'px) rotate(-.6deg)';
  $('#im').style.transform='scale('+(1+0.06*c((t-1.5)/(DUR-1.5)))+')';
  rise($('#fin'),t,16.4,0.8,18);
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 5 ---
def sc_app_int(dur: float) -> str:
    o = DEMO_ORDER
    fields = [("BATCH", o["batch"]), ("ITEM", o["item"]),
              ("FROM", f'{o["from_region"]} · {o["from_country"]}'),
              ("TO", f'{o["to_region"]} · {o["to_country"]}'),
              ("MUST MOVE BY", o["by"]), ("WORTH", "$" + f'{o["value"]:,.0f}')]
    fh = "".join(
        f'<div style="display:flex;justify-content:space-between;gap:18px;padding:9px 0;'
        f'border-bottom:1px solid rgba(255,255,255,.07);opacity:0" id="f{i}">'
        f'<span class="k">{k}</span>'
        f'<span class="mono" style="font-size:14px;text-align:right;color:#eef2f6">{v}</span></div>'
        for i, (k, v) in enumerate(fields))
    stats = [("148", "orders emitted"), ("125,100", "units moved"),
             ("$378,688", "rescued, not written off")]
    sh = "".join(
        f'<div style="flex:1;opacity:0" id="s{i}"><div class="mono" '
        f'style="font-size:32px;letter-spacing:-.02em;color:#3ee0c4">{v}</div>'
        f'<div class="body" style="font-size:12.5px;margin-top:5px">{lbl}</div></div>'
        for i, (v, lbl) in enumerate(stats))

    body = shell(
        f'<div class="pad"><div class="eyebrow" id="eb">Product · the engine leaves the app</div>'
        f'<div class="h2" id="h" style="margin-top:18px;max-width:26ch">'
        f'An order a stores team can load today.</div></div>'
        f'<div class="card" id="oc" style="position:absolute;left:72px;top:214px;width:600px;'
        f'padding:20px 24px;opacity:0">{fh}</div>'
        f'<div id="js" style="position:absolute;left:734px;top:214px;width:474px;'
        f'border-radius:14px;border:1px solid rgba(255,255,255,.10);background:#0a0e14;'
        f'padding:18px 20px;opacity:0">'
        f'<div class="k" style="color:#3ee0c4">JSON API · GET /orders</div>'
        f'<div class="mono" id="jt" style="margin-top:12px;font-size:13px;line-height:1.75;'
        f'color:#a8b3c2;white-space:pre-wrap"></div></div>'
        f'<div style="position:absolute;left:72px;top:566px;width:1136px;display:flex;gap:30px;'
        f'border-top:1px solid rgba(255,255,255,.10);padding-top:22px">{sh}</div>'
        f'<div class="body" id="cap" style="position:absolute;left:72px;bottom:34px;opacity:0">'
        f'Point one environment variable at a real pharmacy export — the demo becomes a '
        f'<span class="teal">deployment</span>, with no code changes.</div>',
        glow(90, 380, 640, 460, "rgba(62,224,196,.12)") +
        glow(880, -140, 600, 420, "rgba(245,183,84,.08)"))

    snippet = ('{\n'
               '  "orders": 148,\n'
               '  "units": 125100,\n'
               '  "value_usd": 378688.10,\n'
               '  "cross_border": 11,\n'
               '  "as_of": "2026-11-28"\n'
               '}')

    js = f"""
const DUR={dur};
const SNIP={json.dumps(snippet)};
function render(t){{
  fade($('#eb'),t,0.1,0.55); rise($('#h'),t,0.2,0.85,20);
  pop($('#oc'),t,1.1,0.7);
  for(let i=0;i<{len(fields)};i++) slide($('#f'+i),t,1.5+i*0.85,0.55,-24);
  pop($('#js'),t,6.2,0.7);
  typ($('#jt'),t,6.9,3.4,SNIP);
  $('#jt').style.color = (t>18 && t<24) ? '#3ee0c4' : '#a8b3c2';
  for(let i=0;i<3;i++) rise($('#s'+i),t,22.5+i*2.0,0.7,16);
  rise($('#cap'),t,29.4,0.9,16);
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 6 ---
def sc_insight(dur: float) -> str:
    pts = [{"c": d["c"], "d": d["d"], "r": d["r"]} for d in DELTAS]
    lo = min(p["d"] for p in pts)
    hi = max(p["d"] for p in pts)

    body = shell(
        f'<div class="pad"><div class="eyebrow" id="eb">Evidence · the decomposition</div>'
        f'<div class="h2" id="h" style="margin-top:18px">It was one shock, not thirty-two.</div>'
        f'<div class="body" id="hb" style="margin-top:10px;max-width:62ch;opacity:0">'
        f'Emergency 4-hour compliance, every country, pre-pandemic to post. '
        f'No country escaped it.</div></div>'
        f'<div id="ax" style="position:absolute;left:150px;top:250px;width:1000px;height:220px;'
        f'border-bottom:1px solid rgba(255,255,255,.16);opacity:0">'
        f'<div id="shl" style="position:absolute;top:-8px;bottom:0;'
        f'border-left:1px dashed rgba(245,183,84,.55)">'
        f'<div class="mono" style="position:absolute;top:-30px;left:8px;font-size:12px;'
        f'color:#f5b754">common shock −10.72</div></div></div>'
        f'<div id="dots" style="position:absolute;left:0;top:0;width:1280px;height:720px"></div>'
        f'<div class="card" style="position:absolute;left:150px;top:520px;width:1000px;'
        f'padding:20px 26px;display:flex;gap:44px;opacity:0" id="cards">'
        f'<div><div class="mono teal" style="font-size:30px">−10.72</div>'
        f'<div class="tick" style="margin-top:5px">THE PANDEMIC · UNCONTROLLABLE</div></div>'
        f'<div><div class="mono amber" style="font-size:30px">'
        f'{abs(hi - lo):.2f} pts</div>'
        f'<div class="tick" style="margin-top:5px">SPREAD ACROSS COUNTRIES</div></div>'
        f'<div><div class="mono" style="font-size:30px">2.68</div>'
        f'<div class="tick" style="margin-top:5px">RESIDUAL SD · THE MANAGED PART</div></div></div>'
        f'<div class="h3" id="fin" style="position:absolute;left:150px;bottom:64px;opacity:0">'
        f'Only the <span class="teal">residual</span> is a management number.</div>',
        glow(300, 120, 720, 420, "rgba(62,224,196,.10)"))

    js = f"""
const DUR={dur};
const PTS={json.dumps(pts)};
const LO={lo}, HI={hi}, SHOCK={_shock:.2f};
const X0=150, X1=1150, MID=360;
const px = v => X0 + (v-LO)/(HI-LO)*(X1-X0);
const JIT=[0,-30,30,-60,60,-16,16,-44,44,-8,8,-52,52,-22,22,-34,34];
function render(t){{
  fade($('#eb'),t,0.1,0.55); rise($('#h'),t,0.2,0.8,20); fade($('#hb'),t,0.9,0.7);
  fade($('#ax'),t,1.4,0.7);
  $('#shl').style.left = (px(SHOCK)-150)+'px';
  const box=$('#dots');
  if(!box.dataset.b){{
    box.innerHTML = PTS.map((p,i)=>{{
      const j=JIT[i%JIT.length];
      const dip = Math.max(0, SHOCK - p.d);
      const col = p.d < SHOCK ? '#ff7b6b' : '#3ee0c4';
      return '<div class="dot" id="d'+i+'" style="left:'+(px(p.d)-4-150)+'px;top:'+
        (MID+ (Math.abs(j))*0.55)+'px;position:absolute;width:9px;height:9px;'+
        'border-radius:50%;background:'+col+';opacity:0;box-shadow:0 0 0 1px rgba(0,0,0,.4)"></div>';
    }}).join('');
    box.dataset.b='1';
  }}
  for(let i=0;i<PTS.length;i++){{
    const p=PTS[i]; const j=JIT[i%JIT.length];
    const s=1.8 + (i%32)*0.085;
    const e=eo(c((t-s)/0.6));
    const el=$('#d'+i);
    el.style.opacity=e*0.95;
    el.style.left=(px(p.d)-4.5)+'px';
    el.style.top=(MID + (p.d<SHOCK? -Math.abs(j): Math.abs(j))*0.6)+'px';
  }}
  fade($('#cards'),t,20.0,0.9);
  rise($('#fin'),t,26.6,0.85,16);
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 7 ---
def sc_method(dur: float) -> str:
    steps = [
        ("01", "The common shock", "shock = median(Δ) across all 32 countries",
         "−10.72 pts, every country, no exceptions."),
        ("02", "The residual", "residual = own Δ − the shock",
         "A raw −13.0 fall is not actionable. A +7.0 residual is."),
        ("03", "The destination score", "score = need + Δneed, per clinical family",
         "Scored in the medicine's own family, never across it."),
    ]
    cards = "".join(
        f'<div class="card" id="c{i}" style="position:absolute;left:{72 + i * 388}px;top:296px;'
        f'width:352px;height:250px;padding:26px 24px;opacity:0">'
        f'<div class="mono" style="font-size:34px;color:rgba(62,224,196,.32)">{n}</div>'
        f'<div class="h3" style="margin-top:8px;font-size:23px">{title}</div>'
        f'<div class="mono" style="margin-top:18px;font-size:12.5px;line-height:1.6;'
        f'color:#3ee0c4;border-left:2px solid rgba(62,224,196,.4);padding-left:12px">{formula}</div>'
        f'<div class="body" style="margin-top:16px;font-size:13.5px">{note}</div></div>'
        for i, (n, title, formula, note) in enumerate(steps))

    body = shell(
        f'<div class="pad"><div class="eyebrow" id="eb">Method · three steps</div>'
        f'<div class="h2" id="h" style="margin-top:18px;max-width:24ch">Separate the shock '
        f'from the residual, then score the destination.</div></div>'
        f'<div id="line" style="position:absolute;left:72px;top:272px;width:1136px;height:1px;'
        f'background:linear-gradient(90deg,rgba(62,224,196,.6),rgba(255,255,255,.05));'
        f'transform-origin:left;transform:scaleX(0)"></div>'
        f'{cards}'
        f'<div class="body" id="fin" style="position:absolute;left:72px;bottom:70px;opacity:0">'
        f'Almost every team averages the two together and builds a league table. '
        f'We <span class="teal">separate</span> them first.</div>',
        glow(140, -120, 660, 440, "rgba(62,224,196,.11)"))

    js = f"""
const DUR={dur};
function render(t){{
  fade($('#eb'),t,0.1,0.55); rise($('#h'),t,0.25,0.85,20);
  const p=eo(c((t-0.9)/1.1)); $('#line').style.transform='scaleX('+p+')';
  for(let i=0;i<3;i++) pop($('#c'+i),t,1.1+i*3.2,0.8);
  rise($('#fin'),t,11.4,0.9,16);
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 8 ---
def sc_peers(dur: float) -> str:
    tone = {"Behind peers": ("#ff7b6b", "rgba(255,123,107,.10)", "rgba(255,123,107,.4)"),
            "Ahead of peers": ("#3ee0c4", "rgba(62,224,196,.10)", "rgba(62,224,196,.4)"),
            "In line with peers": ("#8b97a8", "rgba(255,255,255,.04)", "rgba(255,255,255,.16)")}
    chips = ""
    wl = {"Behind peers": ("WAIT ✗", "#ff9c8f"), "Ahead of peers": ("WAIT ✓", "#6ff0d9"),
          "In line with peers": ("WAIT —", "#7e8a9a")}
    for i, p in enumerate(PEER_ROWS):
        col, bg, bd = tone.get(p["ed"], tone["In line with peers"])
        wtxt, wcol = wl.get(p["wait"], ("WAIT —", "#7e8a9a"))
        chips += (f'<div class="mono" id="p{i}" style="position:absolute;'
                  f'left:{(i % 8) * 143}px;top:{(i // 8) * 62}px;width:130px;height:50px;'
                  f'border-radius:10px;background:{bg};border:1px solid {bd};color:{col};'
                  f'display:flex;flex-direction:column;align-items:center;justify-content:center;'
                  f'font-size:15px;letter-spacing:.06em;opacity:0">{p["iso"]}'
                  f'<span style="font:10px/1 \'DejaVu Sans Mono\',monospace;margin-top:4px;'
                  f'color:{wcol};letter-spacing:.06em">{wtxt}</span></div>')

    body = shell(
        f'<div class="pad"><div class="eyebrow" id="eb">Evidence · is it behind, or just different?</div>'
        f'<div class="h2" id="h" style="margin-top:16px;max-width:30ch">Ranking Norway against Malawi '
        f'is meaningless.</div>'
        f'<div class="body" id="hb" style="margin-top:10px;opacity:0">Matched to six nearest '
        f'structural peers on <span class="teal">World Bank</span> and '
        f'<span class="teal">WHO</span> indicators.</div></div>'
        f'<div id="grid" style="position:absolute;left:72px;top:252px;width:1136px">{chips}</div>'
        f'<div id="c3" style="position:absolute;left:72px;top:530px;display:flex;gap:20px;opacity:0">'
        f'<div class="card" style="padding:14px 20px"><span class="mono red" '
        f'style="font-size:26px">11</span><span class="k" style="margin-left:12px">behind on ED</span></div>'
        f'<div class="card" style="padding:14px 20px"><span class="mono amber" '
        f'style="font-size:26px">13</span><span class="k" style="margin-left:12px">behind on waits</span></div>'
        f'<div class="card" style="padding:14px 20px;border-color:rgba(62,224,196,.4)">'
        f'<span class="mono teal" style="font-size:26px">{DISAGREE}</span>'
        f'<span class="k" style="margin-left:12px">the two verdicts disagree</span></div></div>',
        glow(880, 300, 620, 460, "rgba(62,224,196,.09)"))

    js = f"""
const DUR={dur};
function render(t){{
  fade($('#eb'),t,0.1,0.55); rise($('#h'),t,0.2,0.85,20); fade($('#hb'),t,1.0,0.7);
  for(let i=0;i<{len(PEER_ROWS)};i++){{
    pop($('#p'+i),t,1.6+i*0.16,0.55);
  }}
  fade($('#c3'),t,8.4,0.9);
  for(let i=0;i<{len(PEER_ROWS)};i++){{
    if(t>14 + (i%6)*0.9){{
      const el=$('#p'+i);
      el.style.transform='scale('+(1+0.05*Math.sin((t-14)*1.4)).toFixed(4)+')';
    }}
  }}
}}
"""
    return page(body, js)


# --------------------------------------------------------------- scene 9 ---
def sc_app_capacity(dur: float) -> str:
    body = shell(
        f'<div class="pad"><div class="eyebrow" id="eb">App · the decomposition, interactively</div>'
        f'<div class="h3" id="h" style="margin-top:16px">Every country against the shared shock.</div></div>'
        f'<div id="plot" style="position:absolute;left:170px;top:196px;width:940px;height:400px"></div>'
        f'<div id="zl" style="position:absolute;left:170px;top:0;width:940px;'
        f'border-top:1px dashed rgba(245,183,84,.5)"><span class="mono" '
        f'style="position:absolute;left:0;top:-22px;font-size:11px;color:#f5b754">'
        f'common shock −10.72</span></div>'
        f'<div class="body" id="cap" style="position:absolute;left:170px;bottom:92px;opacity:0">'
        f'Above the line: <span class="red">fell further than the pack.</span></div>'
        f'<div class="h3" id="fin" style="position:absolute;left:170px;bottom:38px;opacity:0">'
        f'Those are the countries a board should actually ask about.</div>',
        glow(760, 60, 620, 500, "rgba(255,123,107,.09)"))

    js = f"""
const DUR={dur};
const DELTAS={json.dumps([d["d"] for d in DELTAS])};
const lo=-18, hi=-6, SHOCK={_shock:.2f};
const X0=170, X1=1110, Y0=196, Y1=596;
const px = i => X0 + (i+0.5)/DELTAS.length*(X1-X0);
const py = d => Y1 - (d-lo)/(hi-lo)*(Y1-Y0);
function render(t){{
  fade($('#eb'),t,0.1,0.55); slide($('#h'),t,0.25,0.7,-30);
  $('#zl').style.top = py(SHOCK)+'px';
  const box=$('#plot');
  if(!box.dataset.b){{
    box.innerHTML = DELTAS.map((d,i)=>'<div id="q'+i+'" style="position:absolute;'+
      'width:9px;height:9px;border-radius:50%;opacity:0"></div>').join('');
    box.dataset.b='1';
  }}
  for(let i=0;i<DELTAS.length;i++){{
    const d=DELTAS[i], e=eo(c((t-(0.9+i*0.12))/0.5));
    const el=$('#q'+i);
    el.style.left=(px(i)-170-4)+'px';
    el.style.top=(py(d)-196-4)+'px';
    el.style.background = d<SHOCK ? '#ff7b6b' : '#3ee0c4';
    el.style.boxShadow = d<SHOCK ? '0 0 10px rgba(255,123,107,.7)' : 'none';
    el.style.opacity=e;
  }}
  fade($('#cap'),t,7.4,0.8);
  rise($('#fin'),t,10.0,0.8,14);
}}
"""
    return page(body, js)


# -------------------------------------------------------------- scene 10 ---
def sc_app_supply(dur: float) -> str:
    body = shell(
        f'<div class="pad"><div class="eyebrow" id="eb">Supply · 212 regions, demand vs capacity</div>'
        f'<div class="h2" id="h" style="margin-top:16px;max-width:30ch">'
        f'Nothing needs to be built.</div></div>'
        f'<div id="pt" style="position:absolute;left:110px;top:196px;width:660px;height:400px;'
        f'border-left:1px solid rgba(255,255,255,.12);border-bottom:1px solid rgba(255,255,255,.12)"></div>'
        f'<div id="diag" style="position:absolute;left:110px;top:196px;width:660px;height:400px;'
        f'overflow:hidden"><div style="position:absolute;left:0;bottom:0;width:772px;height:1px;'
        f'background:rgba(255,255,255,.18);transform:rotate(-31.2deg);'
        f'transform-origin:left center"></div></div>'
        f'<div id="lg" style="position:absolute;left:110px;top:614px;display:flex;gap:26px;opacity:0">'
        f'<span class="tick"><span style="color:#ff7b6b">●</span> Critical 52</span>'
        f'<span class="tick"><span style="color:#3ee0c4">●</span> Idle 57</span>'
        f'<span class="tick"><span style="color:#5b6472">●</span> Balanced 103</span></div>'
        f'<div class="card" id="kc" style="position:absolute;left:812px;top:196px;width:396px;'
        f'padding:24px;opacity:0">'
        f'<div class="h3" style="font-size:26px"><span class="teal">0</span> countries hold both a '
        f'critical and an idle region.</div>'
        f'<div class="body" style="margin-top:14px;font-size:14px">So the fix is a movement plan, '
        f'not a building programme.</div>'
        f'<div class="rule" style="margin:20px 0;opacity:.5"></div>'
        f'<div style="display:flex;justify-content:space-between"><span class="k">pairings</span>'
        f'<span class="mono teal" style="font-size:22px">24</span></div>'
        f'<div style="display:flex;justify-content:space-between;margin-top:10px">'
        f'<span class="k">domestic · cross-border</span>'
        f'<span class="mono" style="font-size:16px">5 · 19</span></div>'
        f'<div style="display:flex;justify-content:space-between;margin-top:10px">'
        f'<span class="k">patients reached</span><span class="mono" style="font-size:16px">10.6M</span></div>'
        f'</div>'
        f'<div class="body" id="cap" style="position:absolute;left:110px;bottom:30px;opacity:0">'
        f'No stock or inventory columns exist in the dataset — this is a stated '
        f'<span class="teal">demand-against-capacity model</span>.</div>',
        glow(120, -120, 620, 420, "rgba(62,224,196,.10)") +
        glow(760, 420, 620, 420, "rgba(255,123,107,.07)"))

    js = f"""
const DUR={dur};
const PTS={json.dumps(SUPPLY_PTS)};
const X0=110, Y0=196, W=660, H=400;
const px = v => X0 + (v/100)*W;
const py = v => Y0 + H - (v/100)*H;
const COLS=['#5b6472','#3ee0c4','#ff7b6b'];
function render(t){{
  fade($('#eb'),t,0.1,0.55); rise($('#h'),t,0.2,0.85,20);
  fade($('#pt'),t,0.6,0.6); fade($('#diag'),t,1.0,0.7);
  const box=$('#pt');
  if(!box.dataset.b){{
    box.dataset.b='1';
    PTS.forEach((p,i)=>{{
      const el=document.createElement('div');
      el.id='sp'+i;
      el.style.cssText='position:absolute;width:7px;height:7px;border-radius:50%;opacity:0';
      box.appendChild(el);
    }});
  }}
  for(let i=0;i<PTS.length;i++){{
    const p=PTS[i], e=eo(c((t-(1.4+(i%40)*0.03))/0.5));
    const el=$('#sp'+i);
    el.style.left=(p[0]/100*W-3.5)+'px';
    el.style.top=(H-p[1]/100*H-3.5)+'px';
    el.style.background=COLS[p[2]];
    el.style.opacity=(p[2]===0?0.5:0.95)*e;
    if(p[2]===2) el.style.boxShadow='0 0 8px rgba(255,123,107,.6)';
  }}
  fade($('#lg'),t,3.0,0.7);
  pop($('#kc'),t,8.2,0.8);
  fade($('#cap'),t,20.0,0.9);
}}
"""
    return page(body, js)


# -------------------------------------------------------------- scene 11 ---
def sc_app_waste(dur: float) -> str:
    f = BUNDLE["factors"]
    lo = float(f["bed_day_kgco2e_low_intensity"]["value"])
    hi = float(f["bed_day_kgco2e_high_intensity"]["value"])
    body = shell(
        f'<div class="pad"><div class="eyebrow" id="eb">Environment · a model on two cited factors</div>'
        f'<div class="h2" id="h" style="margin-top:16px;max-width:28ch">A bed-day is not '
        f'priced like an I.C.U. bed-day.</div></div>'
        f'<div id="bars" style="position:absolute;left:110px;top:250px;width:560px;height:300px;'
        f'border-bottom:1px solid rgba(255,255,255,.16)">'
        f'<div id="b1" style="position:absolute;left:64px;bottom:0;width:96px;height:0;'
        f'border-radius:8px 8px 0 0;background:linear-gradient(180deg,#3ee0c4,rgba(62,224,196,.35))">'
        f'<div class="mono" id="v1" style="position:absolute;top:-32px;left:0;width:96px;'
        f'text-align:center;font-size:22px;color:#3ee0c4">0</div></div>'
        f'<div id="b2" style="position:absolute;left:288px;bottom:0;width:96px;height:0;'
        f'border-radius:8px 8px 0 0;background:linear-gradient(180deg,#f5b754,rgba(245,183,84,.3))">'
        f'<div class="mono" id="v2" style="position:absolute;top:-32px;left:0;width:96px;'
        f'text-align:center;font-size:22px;color:#f5b754">0</div></div>'
        f'<div class="tick" style="position:absolute;left:64px;bottom:-30px;width:96px;'
        f'text-align:center">WARD BED-DAY</div>'
        f'<div class="tick" style="position:absolute;left:288px;bottom:-30px;width:96px;'
        f'text-align:center">ICU BED-DAY</div>'
        f'<div class="tick" style="position:absolute;left:0;bottom:-52px;width:520px;'
        f'text-align:left">kgCO₂e · NHS SDU / ERM-CSPM, Inpatient Bed Day Module, 2015</div></div>'
        f'<div class="card" id="kc" style="position:absolute;left:734px;top:250px;width:474px;'
        f'padding:26px;opacity:0">'
        f'<div class="mono teal" style="font-size:40px;letter-spacing:-.03em">'
        f'{_co2lo / 1e6:.1f}–{_co2hi / 1e6:.1f} Mt</div>'
        f'<div class="body" style="font-size:14px;margin-top:4px">CO₂e avoided each year</div>'
        f'<div class="rule" style="margin:20px 0;opacity:.5"></div>'
        f'<div style="display:flex;justify-content:space-between"><span class="k">avoidable '
        f'bed-days</span><span class="mono" style="font-size:16px">791M</span></div>'
        f'<div style="display:flex;justify-content:space-between;margin-top:10px">'
        f'<span class="k">avoidable cost</span><span class="mono" style="font-size:16px">$632bn</span></div>'
        f'<div style="display:flex;justify-content:space-between;margin-top:10px">'
        f'<span class="k">the cited factors</span>'
        f'<span class="mono" style="font-size:13px">2 of them</span></div></div>'
        f'<div class="body" id="cap" style="position:absolute;left:110px;bottom:36px;opacity:0">'
        f'No environmental columns exist in the dataset — every figure here is a '
        f'<span class="teal">stated model</span>, not a measurement.</div>',
        glow(140, -120, 620, 420, "rgba(245,183,84,.10)"))

    js = f"""
const DUR={dur};
const LO={lo}, HI={hi}, MAXV={max(lo, hi) * 1.28:.1f};
function render(t){{
  fade($('#eb'),t,0.1,0.55); rise($('#h'),t,0.2,0.85,20);
  const h1=eo(c((t-1.0)/1.2))*LO/MAXV*300;
  const h2=eo(c((t-2.1)/1.4))*HI/MAXV*300;
  $('#b1').style.height=h1+'px';
  $('#b2').style.height=h2+'px';
  const p1=eo(c((t-1.0)/1.2)), p2=eo(c((t-2.1)/1.4));
  $('#v1').textContent=p1>0.02? (LO*p1).toFixed(1):'';
  $('#v2').textContent=p2>0.02? (HI*p2).toFixed(1):'';
  pop($('#kc'),t,6.4,0.8);
  fade($('#cap'),t,12.0,0.8);
}}
"""
    return page(body, js)


# -------------------------------------------------------------- scene 12 ---
def sc_app_budget(dur: float) -> str:
    rows = "".join(
        f'<div class="row" id="b{i}" style="position:absolute;left:0;top:{i*66}px;width:660px;'
        f'height:56px;padding:0 18px;display:flex;align-items:center;gap:16px;opacity:0">'
        f'<div class="mono" style="font-size:13px;color:#6f7b8c;width:22px">{i + 1}</div>'
        f'<div style="flex:1;min-width:0"><div style="font-size:15px;font-weight:700">'
        f'{r["region"]}</div><div class="body" style="font-size:12px;margin-top:2px">'
        f'{r["country"]} · <span class="teal">{r["band"]}</span></div></div>'
        f'<div style="text-align:right"><div class="mono" style="font-size:15px">'
        f'${r["cost"] / 1e3:,.0f}k</div><div class="tick">to reach '
        f'{r["patients"] / 1e3:,.0f}k</div></div></div>'
        for i, r in enumerate(BUDGET_ROWS))

    lanes = [("Nurses", 0.42, "#3ee0c4"), ("Beds", 0.34, "#f5b754"),
             ("Discharge pathways", 0.24, "#8b97a8")]
    lane_html = "".join(
        f'<div style="margin-bottom:16px;opacity:0" id="l{i}">'
        f'<div style="display:flex;justify-content:space-between"><span class="k">{n}</span>'
        f'<span class="mono tick" id="lp{i}">0%</span></div>'
        f'<div style="height:12px;border-radius:6px;background:rgba(255,255,255,.07);'
        f'margin-top:7px;overflow:hidden"><div id="lb{i}" style="height:100%;width:0;'
        f'background:{c};border-radius:6px"></div></div></div>'
        for i, (n, w, c) in enumerate(lanes))

    body = shell(
        f'<div class="pad"><div class="eyebrow" id="eb">Budget · the prescription</div>'
        f'<div class="h2" id="h" style="margin-top:16px;max-width:26ch">'
        f'A descriptive dashboard stops at the chart.</div></div>'
        f'<div id="rr" style="position:absolute;left:72px;top:238px;width:660px">{rows}</div>'
        f'<div class="card" id="mix" style="position:absolute;left:796px;top:238px;width:412px;'
        f'padding:26px;opacity:0">'
        f'<div class="k" style="color:#3ee0c4">Re-optimised allocation</div>'
        f'<div style="margin-top:22px">{lane_html}</div>'
        f'<div class="rule" style="margin:6px 0 18px;opacity:.5"></div>'
        f'<div class="body" style="font-size:13px">Ranked by marginal return, so the cheapest '
        f'capacity is bought first.</div></div>'
        f'<div class="h3" id="fin" style="position:absolute;left:72px;bottom:34px;opacity:0">'
        f'This gives the board a <span class="teal">costed, line-by-line plan.</span></div>',
        glow(820, 120, 560, 520, "rgba(62,224,196,.10)"))

    js = f"""
const DUR={dur};
const LANES={json.dumps([[n, w] for n, w, _ in lanes])};
function render(t){{
  fade($('#eb'),t,0.1,0.55); rise($('#h'),t,0.2,0.85,20);
  for(let i=0;i<{len(BUDGET_ROWS)};i++) slide($('#b'+i),t,0.9+i*0.55,0.6,-26);
  pop($('#mix'),t,4.2,0.8);
  for(let i=0;i<LANES.length;i++){{
    fade($('#l'+i),t,4.8+i*0.5,0.5);
    const p=eo(c((t-(5.0+i*0.5))/1.2));
    $('#lb'+i).style.width=(LANES[i][1]*p*100)+'%';
    $('#lp'+i).textContent=Math.round(LANES[i][1]*p*100)+'%';
  }}
  rise($('#fin'),t,12.2,0.9,16);
}}
"""
    return page(body, js)



# -------------------------------------------------------------- scene 13b ---
def sc_app_pharmacy(dur: float) -> str:
    """Pharmacy channel + drone last mile.

    Two shelves the national board never separates, then one real order from the
    engine routed over the last mile by air.
    """
    rows = [
        ("Hospital pharmacy", "486 batches", "105,831 sites", "84 expiring ≤ 45 d",
         "$344,563 exposed", "#3ee0c4", "metropolitan + urban"),
        ("Community pharmacy", "481 batches", "45,357 sites", "93 expiring ≤ 45 d",
         "$234,468 exposed", "#f5b754", "rural + mixed"),
    ]
    cards = "".join(
        f'<div class="card" id="p{i}" style="position:absolute;left:72px;top:{300 + i * 104}px;'
        f'width:512px;padding:17px 21px;opacity:0">'
        f'<div style="display:flex;align-items:baseline;justify-content:space-between;gap:14px">'
        f'<div style="font-size:16px;font-weight:700;color:{c}">{n}</div>'
        f'<div class="mono tick">{ch}</div></div>'
        f'<div style="display:flex;gap:30px;margin-top:11px">'
        f'<div><div class="mono" style="font-size:18px">{b}</div>'
        f'<div class="tick">{s}</div></div>'
        f'<div><div class="mono" style="font-size:18px;color:{c}">{e}</div>'
        f'<div class="tick">{v}</div></div></div></div>'
        for i, (n, b, s, e, v, c, ch) in enumerate(rows))

    body = shell(
        f'<div class="pad"><div class="eyebrow" id="eb">Pharmacy channel · 967 batches, one network</div>'
        f'<div class="h2" id="h" style="margin-top:15px;font-size:44px;max-width:23ch">'
        f'Half the medicine never appears on a hospital dashboard.</div>'
        f'<div class="body" id="lede" style="margin-top:13px;max-width:46ch;font-size:16px;opacity:0">'
        f'A community shelf in a rural region is still a node — so MEDINE counts it, '
        f'prices it, and routes out of it.</div></div>'
        f'{cards}'
        f'<div class="mono" id="tot" style="position:absolute;left:72px;top:524px;'
        f'font-size:13px;color:#8b97a8;opacity:0">967 batches · 16 medicines · '
        f'<span class="teal">$5.35m on the shelf</span></div>'
        f'<div class="h3" id="kick" style="position:absolute;left:72px;top:566px;'
        f'font-size:23px;opacity:0">Same engine. Same routing rules.</div>'
        f'<div class="tick" id="ft" style="position:absolute;left:72px;bottom:44px;'
        f'opacity:0">Modelled from the synthetic 10Alytics challenge dataset · '
        f'not real-world evidence</div>'

        f'<div class="card" id="last" style="position:absolute;left:640px;top:138px;'
        f'width:568px;padding:24px 26px;opacity:0">'
        f'<div style="display:flex;justify-content:space-between;align-items:center">'
        f'<div class="k" style="color:#f5b754">Drone · last mile</div>'
        f'<div class="mono tick">B171-FIL-11</div></div>'

        f'<svg id="map" width="516" height="150" style="margin-top:6px;overflow:visible">'
        f'<path id="route" d="M26 112 Q258 -18 490 112" fill="none" stroke="rgba(62,224,196,.55)" '
        f'stroke-width="1.6" stroke-dasharray="5 6"/>'
        f'<circle cx="26" cy="112" r="5" fill="#3ee0c4"/>'
        f'<circle cx="490" cy="112" r="5" fill="#f5b754"/>'
        f'<g id="drone"><circle r="7" fill="none" stroke="#f5b754" stroke-width="1.4"/>'
        f'<circle r="2.6" fill="#f5b754"/>'
        f'<path d="M-11 -11h5M6 -11h5M-11 11h5M6 11h5" stroke="#f5b754" stroke-width="1.4"/></g>'
        f'<text x="26" y="134" font-size="9" fill="#8b97a8" font-family="DejaVu Sans Mono">Türkiye R03</text>'
        f'<text x="490" y="134" font-size="9" fill="#8b97a8" text-anchor="end" '
        f'font-family="DejaVu Sans Mono">Türkiye R01</text>'
        f'<text id="eta" x="258" y="52" font-size="10" fill="#f5b754" text-anchor="middle" '
        f'font-family="DejaVu Sans Mono" opacity="0">41 min by air</text></svg>'

        f'<div style="margin-top:2px;display:flex;justify-content:space-between;align-items:flex-end">'
        f'<div><div style="font-size:17px;font-weight:700">Filgrastim 300mcg</div>'
        f'<div class="tick" style="margin-top:4px">2,346 vials · 9 days of shelf life left</div></div>'
        f'<div class="mono" style="font-size:19px;color:#3ee0c4">$75,072</div></div>'

        f'<div class="rule" style="margin:17px 0 13px;opacity:.55"></div>'
        f'<div id="cmp" style="display:flex;flex-direction:column;gap:9px;opacity:0">'
        f'<div style="display:flex;justify-content:space-between;align-items:center">'
        f'<span class="body" style="font-size:14px">Write it off</span>'
        f'<span class="mono" style="font-size:13.5px;color:#ff6b6b">$75,072 destroyed · 0.9 tCO₂e</span></div>'
        f'<div style="display:flex;justify-content:space-between;align-items:center">'
        f'<span class="body" style="font-size:14px">Fly it, 41 minutes</span>'
        f'<span class="mono" style="font-size:13.5px;color:#3ee0c4">lands with 9 days still on it</span></div>'
        f'</div>'
        f'<div class="h3" id="rule2" style="margin-top:16px;font-size:17px;opacity:0">'
        f'It only flies when flying beats the write-off.</div></div>',

        glow(680, 100, 560, 540, "rgba(245,183,84,.10)") +
        glow(-140, 300, 620, 460, "rgba(62,224,196,.10)"))

    js = f"""
const DUR={dur};
function render(t){{
  fade($('#eb'),t,0.1,0.55); rise($('#h'),t,0.25,0.85,20);
  rise($('#lede'),t,1.5,0.8,14);
  pop($('#p0'),t,2.8,0.7); pop($('#p1'),t,4.2,0.7);
  fade($('#tot'),t,5.6,0.6);
  rise($('#kick'),t,6.4,0.7,14);
  pop($('#last'),t,7.2,0.85);

  const path=$('#route'), L=path.getTotalLength();
  const p=eio(c((t-8.2)/2.4));
  path.style.strokeDashoffset = L*(1-p);
  const pt=path.getPointAtLength(L*p);
  $('#drone').setAttribute('transform','translate('+pt.x+','+pt.y+')');
  fade($('#eta'),t,9.6,0.6);
  fade($('#cmp'),t,10.8,0.7);
  rise($('#rule2'),t,15.6,0.8,14);
  fade($('#ft'),t,17.0,0.9);
}}
"""
    return page(body, js)


# -------------------------------------------------------------- scene 14 ---
def sc_close(dur: float) -> str:
    chips = [("The code", "github.com/CARLEELTECH0"), ("The report", "docs/REPORT.md"),
             ("The orders", "transfer_orders.csv"), ("The demo", "8.7 MB · 4:34")]
    ch = "".join(
        f'<span class="chip" id="k{i}" style="opacity:0">{a}</span>'
        for i, (a, b) in enumerate(chips))

    body = shell(
        f'<div style="position:absolute;left:0;right:0;top:214px;text-align:center">'
        f'<div class="eyebrow" id="eb">MEDINE · Predictive Healthcare Liquidity &amp; Dispatch</div>'
        f'<div class="h1" id="w" style="margin-top:22px;font-size:104px;letter-spacing:-.05em"></div>'
        f'<div class="h3" id="s" style="margin-top:24px;font-weight:400;color:#c9d2dd;'
        f'max-width:30ch;margin-left:auto;margin-right:auto;opacity:0">'
        f'Catches the waste before it happens, then moves it to where it is needed.</div>'
        f'</div>'
        f'<div style="position:absolute;left:0;right:0;bottom:150px;text-align:center" id="ck">{ch}</div>'
        f'<div class="tick" id="f" style="position:absolute;left:0;right:0;bottom:88px;'
        f'text-align:center;opacity:0;line-height:1.7">'
        f'Modelled from the synthetic challenge dataset · not real-world evidence · '
        f'every external value cited</div>',
        glow(340, 120, 620, 420, "rgba(62,224,196,.14)"))

    js = f"""
const DUR={dur};
const W='MEDINE';
function render(t){{
  fade($('#eb'),t,0.1,0.6);
  const el=$('#w'); let html='';
  for(let i=0;i<W.length;i++){{
    const e=eo(c((t-(0.3+0.09*i))/0.6));
    html+='<span style="display:inline-block;transform:translateY('+((1-e)*52)+'px);opacity:'+e+'">'+W[i]+'</span>';
  }}
  el.innerHTML=html;
  rise($('#s'),t,2.4,1.0,20);
  for(let i=0;i<4;i++) pop($('#k'+i),t,7.0+i*0.85,0.6);
  fade($('#f'),t,12.4,0.9);
}}
"""
    return page(body, js)


SCENE_FNS = {
    "title": sc_title,
    "problem": sc_problem,
    "app_live": sc_app_live,
    "app_drug": sc_app_drug,
    "app_int": sc_app_int,
    "insight": sc_insight,
    "method": sc_method,
    "peers": sc_peers,
    "app_capacity": sc_app_capacity,
    "app_supply": sc_app_supply,
    "app_waste": sc_app_waste,
    "app_budget": sc_app_budget,
    "app_pharmacy": sc_app_pharmacy,
    "close": sc_close,
}


# ------------------------------------------------------------------ build ---
def write_scenes() -> list[str]:
    SCENES.mkdir(parents=True, exist_ok=True)
    order = [s["id"] for s in MANIFEST["scenes"]]
    for sid in order:
        dur = BY_ID[sid]["duration_ms"] / 1000.0
        html = SCENE_FNS[sid](dur)
        (SCENES / f"{sid}.html").write_text(html, encoding="utf-8")
        print(f"  scene {sid:14s} {dur:6.2f}s")
    return order


def prep_assets() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    for src in sorted(Path("/tmp/opencode/review").glob("*.png")):
        shutil.copy2(src, ASSETS / src.name)


def render_clips(order: list[str]) -> list[Path]:
    from playwright.sync_api import sync_playwright

    CLIPS.mkdir(parents=True, exist_ok=True)
    clips: list[Path] = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", args=["--force-color-profile=srgb"])
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        for sid in order:
            dur = BY_ID[sid]["duration_ms"] / 1000.0
            n = max(1, round(dur * FPS))
            page.goto((SCENES / f"{sid}.html").as_uri())
            page.wait_for_function("document.fonts.status === 'loaded'")
            page.evaluate("window.pynkSeek(0)")
            clip = CLIPS / f"{order.index(sid):02d}_{sid}.mp4"
            proc = subprocess.Popen(
                ["ffmpeg", "-y", "-v", "error", "-f", "image2pipe",
                 "-framerate", str(FPS), "-i", "-",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "15",
                 "-pix_fmt", "yuv420p", "-r", str(FPS), str(clip)],
                stdin=subprocess.PIPE)
            for k in range(n):
                t = k / FPS
                page.evaluate(f"window.pynkSeek({t:.4f})")
                proc.stdin.write(page.screenshot(type="jpeg", quality=96))
            proc.stdin.close()
            proc.wait()
            if proc.returncode != 0:
                sys.exit(f"ffmpeg failed on {sid}")
            clips.append(clip)
            print(f"  rendered {sid:14s} {n:4d} frames")
        browser.close()
    return clips


def build_audio(total_s: float) -> Path:
    order = [s["id"] for s in MANIFEST["scenes"]]
    files = [ROOT / BY_ID[sid]["audio"] for sid in order]
    inputs: list[str] = []
    for a in files:
        inputs += ["-i", str(a)]
    n = len(files)
    chain = "".join(f"[{k}:a]" for k in range(n))
    fc = (f"{chain}concat=n={n}:v=0:a=1[narr];"
          f"[narr]adelay=0:all=1,apad,atrim=duration={total_s:.3f},"
          f"asetpts=PTS-STARTPTS,loudnorm=I=-16:TP=-1.5:LRA=11,"
          f"afade=t=out:st={max(total_s - 1.2, 0):.3f}:d=1.2[out]")
    out = WORK / "voice.m4a"
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs,
                        "-filter_complex", fc, "-map", "[out]",
                        "-ar", "48000", "-ac", "1", "-c:a", "aac", "-b:a", "96k", str(out)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(r.stderr[-1500:])
    return out


def main() -> None:
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True, exist_ok=True)
    prep_assets()
    print("scenes:")
    order = write_scenes()

    clips = render_clips(order)
    total_s = sum(BY_ID[s]["duration_ms"] for s in order) / 1000.0
    voice = build_audio(total_s)

    listfile = WORK / "video_list.txt"
    listfile.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    silent = WORK / "silent.mp4"
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                        "-i", str(listfile), "-c", "copy", str(silent)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(r.stderr[-1500:])

    raw = WORK / "muxed_raw.mp4"
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(silent), "-i", str(voice),
                        "-c:v", "copy", "-c:a", "copy", "-shortest", str(raw)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(r.stderr[-1500:])

    kbps = SIZE_TARGET_B * 8 / total_s / 1000.0
    video_kbps = max(110, int(kbps - AUDIO_KBPS - 6))
    log = WORK / "ffpass"
    enc = ["-c:v", "libx264", "-preset", "slow", "-profile:v", "high",
           "-b:v", f"{video_kbps}k",
           "-maxrate", f"{int(video_kbps * 1.7)}k",
           "-bufsize", f"{int(video_kbps * 3)}k",
           "-pix_fmt", "yuv420p", "-g", str(FPS * 5),
           "-passlogfile", str(log)]
    for p in ("1", "2"):
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(raw), *enc, "-pass", p]
        if p == "1":
            cmd += ["-an", "-f", "null", "/dev/null"]
        else:
            cmd += ["-c:a", "aac", "-b:a", f"{AUDIO_KBPS}k", "-ac", "1",
                    "-movflags", "+faststart", str(OUT)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(r.stderr[-1500:])

    mb = OUT.stat().st_size / 1e6
    print(f"\nnarration {total_s:.1f}s across {len(order)} scenes")
    print(f"video {video_kbps} kbps + audio {AUDIO_KBPS} kbps  ->  {mb:.2f} MB  ({OUT.name})")
    if OUT.stat().st_size > 10_000_000:
        print("!! OVER THE 10 MB RULE — lower SIZE_TARGET_B", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()