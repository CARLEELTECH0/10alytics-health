"""MEDINE 12-page pitch deck builder.

Reads verified numbers from ``out/analysis.pkl`` (falling back to the verified
values quoted in the brief), emits a *self-contained* ``slides/deck.html``
(inline CSS, base64-embedded images, no external assets) and renders
``slides/MEDINE_deck.pdf`` with Playwright **system Chrome**:

    p.chromium.launch(channel="chrome", args=["--no-sandbox", "--disable-gpu"])

One 1280x720 slide per PDF page, 12 pages, ``@page{size:1280px 720px;margin:0}``,
``print_background=True``, zero margins, ``media="print"``, and ``.slide`` /
``.deck`` forced visible for printing. Fixed px (never vw/vh) inside slides.

Run:  ./.venv/bin/python slides/build_deck.py
"""
from __future__ import annotations

import base64
import pickle
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLIDES_DIR = ROOT / "slides"
ART_DIR = ROOT / "site" / "art"
SHOTS_DIR = ROOT / "site" / "shots"

DECK_HTML = SLIDES_DIR / "deck.html"
DECK_PDF = SLIDES_DIR / "MEDINE_deck.pdf"
SRC_DECK = SLIDES_DIR / "deck.html"  # title slide read before overwriting

sys.path.insert(0, str(ROOT / "src"))  # analysis.pkl references src.algorithms

# --------------------------------------------------------------------------- #
# Verified constants (safe to hardcode; live values read from analysis.pkl
# override where sensible). Nothing invented.
# --------------------------------------------------------------------------- #
TEAM_NAME = "Team Hackermon"
MEMBERS_HTML_FALLBACK = (
    "Famakinwa Adedeji &nbsp;·&nbsp; Jimoh Khalilulah Olamilekan &nbsp;·&nbsp; Oniyide Jesutofunmi Emmanuel"
)
COUNTRIES = 32
REGIONS = 212
ANNUAL_COST_USD = 632_467_309_600.0          # $632.5bn / yr
POPULATION = 4_929_500_000.0                 # 4.93bn
BED_DAYS = 790_584_137.0                     # 790.6M avoidable bed-days / yr
CO2E_LOW_MT = 30.0                           # 29.96M -> 30.0 Mt
CO2E_HIGH_MT = 70.8                          # 70.76M -> 70.8 Mt
EMISSION_FACTORS = (37.9, 89.5)              # kg CO2e per bed-day, NHS SDU
PROCUREMENT_TO_CLOSE_USD = 681_297_509.59    # USD 681.3m
PCT_OF_ANNUAL_SPEND = PROCUREMENT_TO_CLOSE_USD / ANNUAL_COST_USD * 100.0  # 0.108%

# stock totals (verified; re-read live from analysis.pkl when present)
STOCK = {
    "batches": 967, "at_risk": 174, "at_risk_usd": 456_690.63,
    "expired": 69, "expired_usd": 889_563.66,
    "critical": 63, "rescuable": 148, "rescuable_usd": 378_688.10,
    "items": 16, "regions_with_stock": 212,
}
HOSPITAL_SHELF = {"batches": 486, "units": 105_831, "at_risk": 84, "value": 344_563.0}
COMMUNITY_SHELF = {"batches": 481, "units": 45_357, "at_risk": 93, "value": 234_468.0}
SHELF_TOTAL_USD = 5_350_000.0                # $5.35m

DRONE = {
    "batch": "B171-FIL-11", "item": "Filgrastim 300mcg", "qty": 2346, "unit": "vials",
    "days": 9, "value_usd": 75_072.0, "co2e_t": 0.9,
    "from": "Türkiye Region 03", "to": "Türkiye Region 01",
    "country": "Türkiye", "minutes_air": 41,
}

ROUTES = [  # (from region, from gap, to region, to gap) — cross_country_dispatch.csv
    ("Spain Region 05", 100.0, "Switzerland Region 06", 2.8),
    ("Spain Region 08", 94.2, "Switzerland Region 01", 4.5),
    ("Spain Region 03", 92.3, "Switzerland Region 05", 5.7),
]
PAIRINGS_TOTAL = 24
PAIRINGS_DOMESTIC = 5
PAIRINGS_CROSS_BORDER = 19

FACILITY_VIEWS = 424  # 212 regions x 2 (hospital + community pharmacy)

FOOTER_LEFT = "MEDINE · 10Alytics Global Hackathon 2026 · SDG 3 &amp; 12"
FOOTER_DISCLAIMER = "synthetic dataset · modelled figures stated as models"
HASHTAGS = "#10AlyticsGlobalHackaton #SDG12 #10AlyticsHackathon2026"
REPO_URL = "github.com/CARLEELTECH0/10alytics-health"
SITE_URL = "https://medine-10alytics-health.vercel.app"
VIDEO_URL = "medine-10alytics-health.vercel.app/media/medine_demo.mp4"

# --------------------------------------------------------------------------- #
# Asset helpers
# --------------------------------------------------------------------------- #


def _b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode("ascii")


def data_uri(path: Path, mime: str) -> str:
    return f"data:{mime};base64,{_b64(path)}"


LOGO_SVG = data_uri(ART_DIR / "logo.svg", "image/svg+xml")
MARK_SVG = data_uri(ART_DIR / "mark.svg", "image/svg+xml")


PHOTO_DIR = SLIDES_DIR / "photos"


def shot(name: str) -> str:
    return data_uri(SHOTS_DIR / name, "image/png")


def photo(name: str) -> str:
    return data_uri(PHOTO_DIR / name, "image/jpeg")


def fmt_usd(v: float) -> str:
    return f"${v:,.0f}"


def fmt_int(v: float) -> str:
    return f"{int(round(v)):,}"


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #


def load_analysis() -> dict:
    try:
        with open(ROOT / "out" / "analysis.pkl", "rb") as fh:
            return pickle.load(fh)
    except Exception as exc:  # fall back to verified constants
        print(f"note: analysis.pkl unavailable ({exc}); using verified constants", file=sys.stderr)
        return {}


def stock_totals(bundle: dict) -> dict:
    totals = dict(STOCK)
    live = (bundle.get("stock") or {}).get("totals") or {}
    for key in totals:
        if key in live:
            totals[key] = live[key]
    return totals


def waste_totals(bundle: dict) -> dict:
    wt = dict(bundle.get("waste_totals") or {})
    return {
        "bed_days": float(wt.get("bed_days", BED_DAYS)),
        "cost_usd": float(wt.get("cost_usd", ANNUAL_COST_USD)),
        "population": float(wt.get("population", POPULATION)),
        "co2e_low": float(wt.get("co2e_tonnes_low", CO2E_LOW_MT * 1e6)) / 1e6,
        "co2e_high": float(wt.get("co2e_tonnes_high", CO2E_HIGH_MT * 1e6)) / 1e6,
        "low_factor": float((wt.get("emission_factors") or {}).get("low_kg_per_bed_day", EMISSION_FACTORS[0])),
        "high_factor": float((wt.get("emission_factors") or {}).get("high_kg_per_bed_day", EMISSION_FACTORS[1])),
    }


def radar_dots(bundle: dict) -> tuple[str, dict]:
    """212-dot region grid from analysis.pkl b['radar'].

    red = critical (`full` / stress_band=='Critical'),
    teal = idle/spare (`idle` / stress_band=='Idle'), grey = normal.
    """
    radar = bundle.get("radar")
    rows: list[dict] = []
    if radar is not None and hasattr(radar, "to_dict"):
        rows = radar.to_dict("records")
    dots: list[str] = []
    counts = {"red": 0, "teal": 0, "grey": 0}
    for r in rows:
        band = str(r.get("stress_band", "") or "").strip().lower()
        full = bool(r.get("full", False))
        idle = bool(r.get("idle", False))
        if band == "critical" or (not band and full) or full:
            cls = "red"
        elif band == "idle" or (not band and idle) or idle:
            cls = "teal"
        else:
            cls = "grey"
        counts[cls] += 1
        dots.append(f'<i class="{cls}"></i>')
    if len(dots) != REGIONS:  # safety: never render a broken grid
        raise RuntimeError(f"radar grid: expected {REGIONS} regions, got {len(dots)}")
    return "".join(dots), counts


# --------------------------------------------------------------------------- #
# Title-slide member list — read verbatim from the existing deck before rewrite
# --------------------------------------------------------------------------- #


def read_member_list() -> tuple[str, str]:
    """Return (team_name, members_inner_html) exactly as in current deck.html."""
    team, members = TEAM_NAME, MEMBERS_HTML_FALLBACK
    if SRC_DECK.exists():
        html = SRC_DECK.read_text(encoding="utf-8")
        m_team = re.search(r"Team</div>\s*<div[^>]*>(.*?)</div>", html, re.S)
        m_members = re.search(r"Members</div>\s*<div[^>]*>(.*?)</div>", html, re.S)
        if m_team and m_team.group(1).strip():
            team = m_team.group(1).strip()
        if m_members and m_members.group(1).strip():
            members = re.sub(r"\s+", " ", m_members.group(1)).strip()
    return team, members


# --------------------------------------------------------------------------- #
# Reusable HTML fragments
# --------------------------------------------------------------------------- #


def frame(src: str, url: str, alt: str, cls: str = "") -> str:
    """Rounded browser-frame card around a screenshot."""
    return (
        f'<div class="frame {cls}"><div class="bar">'
        '<i></i><i></i><i></i><span class="u">{url}</span></div>'
        f'<div class="shot"><img src="{src}" alt="{alt}"></div></div>'
    ).format(url=url)


def footer(n: int) -> str:
    return (
        '<footer class="foot">'
        f'<span class="fl">{FOOTER_LEFT}</span>'
        f'<span class="fd">{FOOTER_DISCLAIMER}</span>'
        f'<span class="fr">{n:02d} / 12</span>'
        "</footer>"
    )


def slide(n: int, kicker: str, inner: str, cls: str = "") -> str:
    return (
        f'<section class="slide {cls}" data-n="{n}">'
        f'<p class="kicker"><img class="mk" src="{MARK_SVG}" alt=""><span class="kn">{n:02d}</span> {kicker}</p>'
        f'<div class="body">{inner}</div>'
        f"{footer(n)}</section>"
    )


# --------------------------------------------------------------------------- #
# CSS
# --------------------------------------------------------------------------- #

CSS = """
:root{
  --bg:#f4f1ea; --panel:#fbf9f4; --panel-2:#efeadd;
  --teal:#0f766e; --amber:#9a5b00; --red:#b3261e; --green:#1f7a4d;
  --ink:#1a1815; --dim:#5f5a50; --line:#dcd6c8;
  --sans:'Liberation Sans',Arial,Helvetica,sans-serif;
  --mono:'DejaVu Sans Mono',monospace;
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--ink);font-family:var(--sans);-webkit-font-smoothing:antialiased}
body{margin:0}
.deck{width:100%;height:auto;overflow:visible;background:var(--bg)}

.slide{
  width:1280px;height:720px;position:relative;overflow:hidden;
  display:flex;flex-direction:column;
  padding:44px 72px 52px;  /* 72px side padding */
  background:var(--bg);
  background-image:
    radial-gradient(ellipse 980px 520px at 92% -14%, rgba(15,118,110,.07), transparent 62%),
    radial-gradient(ellipse 820px 460px at -10% 112%, rgba(154,91,0,.06), transparent 62%),
    linear-gradient(rgba(26,24,21,.035) 1px, transparent 1px),
    linear-gradient(90deg, rgba(26,24,21,.035) 1px, transparent 1px);
  background-size:auto,auto,40px 40px,40px 40px;  /* faint 40px grid */
  background-position:0 0;
  page-break-after:always; break-after:page;
}
.slide:last-child{page-break-after:auto;break-after:auto}

.kicker{font-family:var(--mono);font-size:11px;letter-spacing:.2em;text-transform:uppercase;
  color:var(--teal);margin:0 0 12px;display:flex;align-items:center;gap:10px;flex:none}
.kicker .kn{color:var(--amber);border:1px solid rgba(154,91,0,.35);border-radius:6px;padding:2px 7px;
  background:rgba(154,91,0,.08)}
.kicker .mk{width:15px;height:15px;vertical-align:-3px;margin-right:-4px}
.body{flex:1;display:flex;flex-direction:column;min-height:0;position:relative}

h1{font-size:64px;line-height:1.02;letter-spacing:-.02em;margin:0}
h2{font-size:33px;line-height:1.14;letter-spacing:-.01em;margin:0 0 4px}
h2 .amber{color:var(--amber)} h2 .teal{color:var(--teal)} h2 .red{color:var(--red)}
.lead{color:var(--dim);font-size:14.5px;line-height:1.5;margin:6px 0 14px;max-width:96ch}
b,strong{color:var(--ink)}

.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:15px 17px}
.card.p2{background:var(--panel-2)}
.grid{display:grid;gap:14px}
.g2{grid-template-columns:1fr 1fr}
.g3{grid-template-columns:repeat(3,1fr)}
.g4{grid-template-columns:repeat(4,1fr)}

.num{font-family:var(--mono);font-size:64px;line-height:1.12;letter-spacing:-.02em;color:var(--teal);white-space:nowrap}
.num.amber{color:var(--amber)} .num.red{color:var(--red)} .num.green{color:var(--green)}
.num.sm{font-size:48px} .num.xs{font-size:34px}
.lbl{font-family:var(--mono);font-size:10.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--dim);
  margin-bottom:7px}
.sub{color:var(--dim);font-size:12.5px;line-height:1.45;margin-top:6px}
.mono{font-family:var(--mono)}

.chip{display:inline-flex;align-items:center;gap:7px;font-family:var(--mono);font-size:12px;
  color:var(--ink);background:var(--panel);border:1px solid var(--line);border-radius:999px;padding:6px 14px}
.chip.teal{border-color:rgba(15,118,110,.35);color:var(--teal);background:rgba(15,118,110,.08)}
.chip.amber{border-color:rgba(154,91,0,.35);color:var(--amber);background:rgba(154,91,0,.08)}
.dot{width:8px;height:8px;border-radius:50%;background:var(--teal);display:inline-block}

/* pill (title) */
.pill{align-self:flex-start;font-family:var(--mono);font-size:11px;letter-spacing:.14em;text-transform:uppercase;
  color:var(--teal);border:1px solid rgba(15,118,110,.32);background:rgba(15,118,110,.08);
  border-radius:999px;padding:7px 15px}

/* footer */
.foot{position:absolute;left:72px;right:72px;bottom:16px;display:flex;justify-content:space-between;
  align-items:center;gap:18px;font-family:var(--mono);font-size:10.5px;color:var(--dim);letter-spacing:.05em;
  border-top:1px solid var(--line);padding-top:9px}
.foot .fl{white-space:nowrap} .foot .fr{white-space:nowrap;color:var(--teal)}
.foot .fd{color:var(--dim);font-size:9.5px;letter-spacing:.06em;white-space:nowrap}

/* browser-frame screenshot card */
.frame{border:1px solid var(--line);border-radius:14px;overflow:hidden;background:var(--panel);
  box-shadow:0 16px 36px rgba(26,24,21,.10);
  display:flex;flex-direction:column;min-height:0}
.frame .bar{flex:none;height:28px;display:flex;align-items:center;gap:7px;padding:0 12px;
  background:var(--panel-2);border-bottom:1px solid var(--line)}
.frame .bar i{width:9px;height:9px;border-radius:50%;background:#c9c2b1;display:block}
.frame .bar i:nth-child(1){background:#b0a793}
.frame .bar .u{font-family:var(--mono);font-size:9.5px;color:var(--dim);margin-left:6px;
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.frame .shot{flex:1;min-height:0;overflow:hidden}
.frame img{display:block;width:100%;height:100%;object-fit:cover;object-position:top center}
.photo-card{position:relative;border-radius:14px;overflow:hidden;border:1px solid var(--line);
  background:var(--panel);box-shadow:0 18px 40px -22px rgba(26,24,21,.24);height:100%}
.photo-card img{display:block;width:100%;height:100%;object-fit:cover;object-position:center}
.photo-cap{position:absolute;left:10px;bottom:10px;padding:4px 10px;border-radius:999px;
  font:600 10.5px/1.2 "DejaVu Sans Mono",monospace;letter-spacing:.06em;text-transform:uppercase;
  background:rgba(251,249,244,.92);color:var(--ink);border:1px solid var(--line)}

/* slide 1 title */
.s1 .title-wrap{text-align:left;margin-top:6px}
.s1 .logo{width:430px;height:auto;display:block;margin-bottom:14px}
.s1 h1{font-size:58px;margin-top:2px}
.s1 .subtitle{font-size:22px;color:var(--ink);margin-top:10px}
.s1 .subtitle b{color:var(--teal)}
.s1 .tagline{font-size:26px;font-weight:700;margin-top:12px;letter-spacing:-.01em;color:var(--amber)}
.s1 .teamrow{display:flex;gap:56px;margin-top:24px;text-align:left}
.s1 .teamrow .k{font-family:'DejaVu Sans Mono',ui-monospace,monospace;font-size:.72em;line-height:1;
  letter-spacing:.22em;text-transform:uppercase;color:var(--dim)}
.s1 .teamrow .v{font-size:19px;font-weight:700;margin-top:8px;letter-spacing:-.01em;line-height:1.5}
.s1 .chips{display:flex;gap:12px;margin-top:22px;flex-wrap:wrap}

/* slide 2 evidence */
.ev .evn{font-family:var(--mono);font-size:36px;font-weight:700;color:var(--teal);line-height:1.15;margin:8px 0 6px}

/* slide 3 decision spine */
.spine{display:grid;grid-template-columns:1fr 1.05fr;gap:26px;align-items:center;flex:1;min-height:0}
.callout{font-size:27px;font-weight:700;line-height:1.25;letter-spacing:-.01em}
.callout .amber{color:var(--amber)}
.counts{display:flex;gap:12px;margin:16px 0}
.counts .c{flex:1;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:11px 13px}
.counts .c .n{font-family:var(--mono);font-size:40px;line-height:1}
.counts .c .n.red{color:var(--red)} .counts .c .n.teal{color:var(--teal)} .counts .c .n.grey{color:var(--dim)}
.counts .c .t{font-size:11px;color:var(--dim);margin-top:5px}
.legend{display:flex;gap:16px;font-size:11.5px;color:var(--dim);margin-bottom:12px;flex-wrap:wrap}
.legend span{display:inline-flex;align-items:center;gap:6px}
.legend i{width:9px;height:9px;border-radius:2px;display:inline-block}
.grid212{display:grid;grid-template-columns:repeat(53,1fr);gap:3px;width:100%}
.grid212 i{display:block;width:100%;aspect-ratio:1;border-radius:2px;background:#c9c2b1}
.grid212 i.red{background:var(--red)}
.grid212 i.teal{background:var(--teal)}
.grid212 i.grey{background:#c9c2b1}

/* slide 4 pipeline */
.pipe{display:flex;align-items:stretch;gap:12px;margin:18px 0 16px;flex:none}
.stage{flex:1;background:linear-gradient(180deg,var(--panel),var(--panel-2));border:1px solid var(--line);
  border-radius:14px;padding:16px 15px;position:relative}
.stage .sn{font-family:var(--mono);font-size:10px;letter-spacing:.16em;color:var(--amber);margin-bottom:8px}
.stage .sh{font-size:18px;font-weight:700;letter-spacing:.01em;margin-bottom:7px}
.stage .st{font-size:12.5px;color:var(--dim);line-height:1.45}
.conn{display:flex;align-items:center;color:var(--teal);font-family:var(--mono);font-size:20px}
.pull{font-size:22px;font-weight:700;letter-spacing:-.01em;line-height:1.3;
  border-left:4px solid var(--teal);padding-left:16px;margin-top:auto}
.pull .amber{color:var(--amber)}

/* slide 5 kpis */
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.kpi .num{font-size:56px}
.kpi .sub{margin-top:8px}

/* slide 6 list */
.ticks{list-style:none;display:flex;flex-direction:column;gap:11px;margin-top:4px}
.ticks li{display:flex;gap:11px;font-size:14.5px;line-height:1.45;color:var(--ink)}
.ticks li::before{content:'';width:8px;height:8px;border-radius:2px;background:var(--teal);margin-top:7px;flex:none}

/* slide 7 shelves + drone */
.shelf{width:100%;border-collapse:collapse;font-size:12.5px}
.shelf th{font-family:var(--mono);font-size:10px;letter-spacing:.1em;text-transform:uppercase;color:var(--dim);
  text-align:right;padding:5px 8px;border-bottom:1px solid var(--line);font-weight:600}
.shelf th:first-child{text-align:left}
.shelf td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right;font-family:var(--mono);font-size:12px}
.shelf td:first-child{text-align:left;font-family:var(--sans);font-weight:600}
.shelf tr.total td{border-top:1px solid rgba(15,118,110,.35);border-bottom:none;color:var(--teal);padding-top:8px}
.drone{display:grid;grid-template-columns:auto 1fr;gap:14px;align-items:center;
  background:var(--panel);border:1px solid rgba(15,118,110,.28);
  border-radius:14px;padding:13px 16px}
.drone svg{width:64px;height:44px}
.drone .route{font-family:var(--mono);font-size:13px;color:var(--teal);margin-top:3px}
.badge{display:inline-block;font-family:var(--mono);font-size:11px;border-radius:999px;padding:3px 10px;
  background:rgba(154,91,0,.09);border:1px solid rgba(154,91,0,.35);color:var(--amber);margin-left:8px}

/* slide 8 routing table */
.route-table{width:100%;border-collapse:collapse;font-size:13px}
.route-table th{font-family:var(--mono);font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:var(--dim);
  text-align:left;padding:8px 10px;border-bottom:1px solid var(--line)}
.route-table td{padding:10px;border-bottom:1px solid var(--line)}
.route-table td.gap{font-family:var(--mono);text-align:right;color:var(--dim)}
.route-table .from{color:var(--red)} .route-table .to{color:var(--teal)}
.route-table .arrow{color:var(--teal);text-align:center;padding:0 4px}
.note{font-size:12px;color:var(--dim);margin-top:10px;line-height:1.5}

/* slide 9 budget bar */
.bar-track{height:16px;background:var(--panel-2);border:1px solid var(--line);border-radius:9px;
  overflow:hidden;position:relative}
.bar-fill{height:100%;border-radius:9px 0 0 9px;background:linear-gradient(90deg,var(--teal),var(--green))}
.bar-mark{position:absolute;top:0;bottom:0;width:2px;background:var(--amber);left:0.108%;z-index:2}
.budget-nums{display:flex;align-items:baseline;gap:18px;flex-wrap:wrap;margin:10px 0 18px}
.budget-nums .num{font-size:72px}
.zoom{margin-top:12px;background:var(--panel-2);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.zoom .bar-track{height:12px}

/* slide 10 waste */
.stat .num{font-size:52px}
.range-track{height:12px;background:var(--panel-2);border:1px solid var(--line);border-radius:8px;position:relative;
  overflow:hidden}
.range-fill{position:absolute;top:0;bottom:0;left:0;right:0;
  background:linear-gradient(90deg,transparent 30%,rgba(15,118,110,.45) 30%,rgba(15,118,110,.45) 78%,transparent 78%)}

/* slide 11 method */
.chain{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:14px 0}
.chain .c{font-family:var(--mono);font-size:12px;background:var(--panel);border:1px solid var(--line);
  border-radius:10px;padding:9px 12px;color:var(--ink)}
.chain .a{color:var(--teal)}
.proofs{display:grid;grid-template-columns:1fr 1fr;gap:6px 18px;margin-top:8px}
.proofs li{list-style:none;font-size:12px;color:var(--dim);line-height:1.4;padding-left:14px;position:relative}
.proofs li::before{content:'\\2713';position:absolute;left:0;color:var(--teal)}
.proofs li b{font-family:var(--mono);color:var(--ink);font-size:11px}

/* slide 12 close */
.s12{align-items:center;text-align:center}
.s12 .logo{width:440px;margin:8px auto 18px}
.s12 .ask{font-size:26px;font-weight:700;line-height:1.3;letter-spacing:-.01em;max-width:34ch;margin:4px auto 18px}
.s12 .ask .amber{color:var(--amber)}
.s12 .chips{display:flex;gap:12px;justify-content:center;flex-wrap:wrap;margin-bottom:16px}
.s12 .tags{font-family:var(--mono);font-size:14px;color:var(--amber);letter-spacing:.02em;margin-bottom:14px}
.s12 .disc{font-size:11.5px;color:var(--dim);max-width:80ch;margin:0 auto}

/* drone svg bits */
.drone-body{fill:#efeadd;stroke:#0f766e;stroke-width:1.4}
.drone-rotor{stroke:#0f766e;stroke-width:1.6;stroke-linecap:round}

@page{size:1280px 720px;margin:0}
@media print{
  html,body{height:auto;background:var(--bg);-webkit-print-color-adjust:exact;print-color-adjust:exact}
  .deck{height:auto!important;overflow:visible!important}
  .slide{display:flex!important;position:relative!important;inset:auto!important;width:1280px;height:720px;
    page-break-after:always;break-after:page;overflow:hidden}
  .slide:last-child{page-break-after:auto;break-after:auto}
}
"""

ECG_SVG = (
    '<svg viewBox="0 0 640 44" style="width:100%;max-width:560px;height:32px;display:block;margin:14px 0 6px" aria-hidden="true">'
    '<line x1="0" y1="22" x2="640" y2="22" stroke="#dcd6c8" stroke-width="1"/>'
    '<path d="M0 22 H170 L185 22 L195 14 L204 30 L214 5 L224 38 L234 18 L244 22 H410 L422 22 L430 15 L438 28 L446 7 L454 36 L462 19 L470 22 H640" '
    'fill="none" stroke="#0f766e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
    '<circle cx="214" cy="5" r="3" fill="#9a5b00"/>'
    '<circle cx="446" cy="7" r="3" fill="#0f766e"/>'
    '</svg>'
)

# CSS-only inline SVG drone (no external image)
DRONE_SVG = (
    '<svg viewBox="0 0 64 44" aria-hidden="true">'
    '<g class="drone-rotor"><line x1="10" y1="10" x2="22" y2="18"/><line x1="54" y1="10" x2="42" y2="18"/>'
    '<line x1="10" y1="34" x2="22" y2="26"/><line x1="54" y1="34" x2="42" y2="26"/></g>'
    '<circle cx="10" cy="10" r="5" class="drone-rotor" fill="none"/><circle cx="54" cy="10" r="5" class="drone-rotor" fill="none"/>'
    '<circle cx="10" cy="34" r="5" class="drone-rotor" fill="none"/><circle cx="54" cy="34" r="5" class="drone-rotor" fill="none"/>'
    '<rect x="21" y="18" width="22" height="10" rx="4" class="drone-body"/>'
    '<rect x="28" y="22" width="8" height="5" rx="2" fill="#0f766e"/></svg>'
)

# --------------------------------------------------------------------------- #
# Slides
# --------------------------------------------------------------------------- #


def build_slides(bundle: dict, team: str, members_html: str) -> list[str]:
    slides: list[str] = []
    stock = stock_totals(bundle)
    waste = waste_totals(bundle)
    dots_html, counts = radar_dots(bundle)
    n_critical = counts.get("red", 52)
    n_idle = counts.get("teal", 57)
    n_normal = counts.get("grey", REGIONS - n_critical - n_idle)

    # ---- 1 TITLE --------------------------------------------------------- #
    slides.append(
        '<section class="slide s1" data-n="1">'
        '<p class="pill">10Alytics Global Hackathon 2026 · Track 1: Health · SDG 3 &amp; 12</p>'
        '<div class="body" style="display:grid;grid-template-columns:1.25fr 1fr;gap:30px;align-items:center;flex:1;min-height:0">'
        '<div class="title-wrap" style="padding:0">'
        f'<img class="logo" src="{LOGO_SVG}" alt="MEDINE logo">'
        "<h1>MEDINE</h1>"
        '<p class="subtitle">Predictive Healthcare <b>Liquidity &amp; Dispatch</b> Network</p>'
        f'{ECG_SVG}'
        '<p class="tagline">Catch the waste before it happens.</p>'
        '<div class="teamrow">'
        '<div><div class="k" style="font:.72em/1 \'DejaVu Sans Mono\',ui-monospace,monospace;letter-spacing:.22em;'
        'text-transform:uppercase;color:var(--dim)">Team</div>'
        '<div class="v" style="font-size:19px;font-weight:700;margin-top:8px;letter-spacing:-.01em">'
        + team
        + "</div></div>"
        '<div><div class="k" style="font:.72em/1 \'DejaVu Sans Mono\',ui-monospace,monospace;letter-spacing:.22em;'
        'text-transform:uppercase;color:var(--dim)">Members</div>'
        '<div class="v" style="font-size:19px;margin-top:8px;line-height:1.5">'
        + members_html
        + "</div></div></div>"
        '<div class="chips">'
        f'<span class="chip teal"><span class="dot"></span>{COUNTRIES} countries</span>'
        f'<span class="chip teal"><span class="dot"></span>{REGIONS} regions</span>'
        '<span class="chip amber">$632bn/yr</span>'
        "</div></div>"
        f'<div class="photo-card" style="height:440px"><img src="{photo("hospital_ward.jpg")}" alt="Clinicians coordinating ward capacity"><span class="photo-cap">Frontline bed &amp; clinical coordination</span></div>'
        "</div>"
        + footer(1)
        + "</section>"
    )

    # ---- 2 PROBLEM ------------------------------------------------------- #
    slides.append(
        slide(
            2,
            "PROBLEM",
            "<h2>Placement, <span class='amber'>not shortage.</span></h2>"
            '<p class="lead">The world does not lack healthcare capacity or medicine. It lacks the routing. '
            "The supplied data proves money, capacity and output are being produced — in the wrong place, "
            "and the gap between producing and delivering is where the waste lives. Six re-derivable statistics.</p>"
            '<div class="grid g4 ev">'
            '<div class="card"><div class="lbl">P1 · Procurement</div><b>Money does not buy outcomes</b>'
            '<div class="evn red" style="color:var(--red)">r=-0.049</div>'
            '<div class="sub">n=5936 country-quarters · <b>0.2%</b> of readmission variation explained. '
            "spend ≠ outcomes.</div></div>"
            '<div class="card"><div class="lbl">P2 · Placement</div><b>Capacity is in the wrong place</b>'
            '<div class="evn">52/57/0</div>'
            '<div class="sub"><b>52</b> regions critical · <b>57</b> idle · <b>0</b> countries hold both. '
            "Cannot be fixed inside one country.</div></div>"
            '<div class="card"><div class="lbl">P5 · One shock, 32 failures</div><b>Same shock, different outcomes</b>'
            '<div class="evn red" style="color:var(--red)">-10.72</div>'
            '<div class="sub">common shock, pts · every country lost the same. '
            "<b>residual SD 2.68</b> left over is policy, not pathogen.</div></div>"
            '<div class="card"><div class="lbl">P6 · Waste</div><b>Annual bill for care then wasted</b>'
            '<div class="evn" style="color:var(--amber)">790.6M</div>'
            '<div class="sub"><b>790.6M bed-days/yr</b> · modelled, stated as a model. '
            f"$632.5bn/yr total bill.</div></div>"
            "</div>"
            '<div style="margin-top:14px"><span class="chip teal"><span class="dot"></span>'
            "P1b · money does not buy access either · r=-0.316</span>"
            '<span class="chip" style="margin-left:10px">SDG 3 &amp; 12 · re-derivable from the supplied file</span></div>'
        ),
    )

    # ---- 3 DECISION SPINE ------------------------------------------------ #
    slides.append(
        slide(
            3,
            "DECISION SPINE",
            "<h2><b>{n_critical}</b> of <b>{n_total}</b> regions critically short. "
            "<span class='teal'>{n_idle} idle.</span> <span class='red'>0 countries hold both.</span></h2>".format(
                n_critical=n_critical, n_total=REGIONS, n_idle=n_idle
            )
            + '<p class="lead">Every one of the 212 regions scored on a modelled demand-vs-capacity pull index. '
            "Dots rendered live from <span class='mono'>analysis.pkl · b[&#39;radar&#39;]</span>.</p>"
            '<div class="spine">'
            "<div>"
            '<div class="callout">The constraint is <span class="amber">not capacity.</span> '
            'It is <span class="teal">coordination.</span></div>'
            '<div class="counts">'
            f'<div class="c"><div class="n red">{n_critical}</div><div class="t">critical · full</div></div>'
            f'<div class="c"><div class="n teal">{n_idle}</div><div class="t">idle · spare</div></div>'
            f'<div class="c"><div class="n grey">{n_normal}</div><div class="t">balanced · normal</div></div>'
            f'<div class="c"><div class="n">{REGIONS}</div><div class="t">regions · {COUNTRIES} countries</div></div>'
            "</div>"
            '<span class="chip">87% of coverage-gap variance sits <b>between</b> countries, not within</span>'
            "</div>"
            "<div>"
            '<div class="legend">'
            '<span><i style="background:var(--red)"></i>critical (full)</span>'
            '<span><i style="background:var(--teal)"></i>idle / spare</span>'
            '<span><i style="background:#c9c2b1"></i>normal</span>'
            f"<span style='margin-left:auto'>{REGIONS} dots · one per region</span></div>"
            f'<div class="grid212">{dots_html}</div>'
            "</div></div>",
        ),
    )

    # ---- 4 WHAT MEDINE IS ------------------------------------------------ #
    slides.append(
        slide(
            4,
            "WHAT MEDINE IS",
            "<h2>Detect → Price → Route → Prove</h2>"
            '<p class="lead">A prescriptive analytics system for a regional health authority. Not another screen to watch.</p>'
            '<div class="pipe">'
            '<div class="stage"><div class="sn">01 · DETECT</div><div class="sh" style="color:var(--teal)">DETECT</div>'
            '<div class="st">Find what is about to go to waste: stock at risk, expired batches, capacity slack, '
            "regional coverage gap. FEFO horizon 45 days.</div></div>"
            '<div class="conn">→</div>'
            '<div class="stage"><div class="sn">02 · PRICE</div><div class="sh" style="color:var(--amber)">PRICE</div>'
            '<div class="st">Model the cost to close each gap; rescuable value per batch; procurement ranked '
            "greedy + budget. Stated as a model.</div></div>"
            '<div class="conn">→</div>'
            '<div class="stage"><div class="sn">03 · ROUTE</div><div class="sh" style="color:var(--green)">ROUTE</div>'
            '<div class="st">Matched transfers, 5 domestic + 19 cross-border, hospital + community pharmacy, '
            "drone last mile. FEFO matching.</div></div>"
            '<div class="conn">→</div>'
            '<div class="stage"><div class="sn">04 · PROVE</div><div class="sh" style="color:var(--teal)">PROVE</div>'
            '<div class="st">7 proofs, every figure re-derivable; regenerated by pipeline.py from a public repo. '
            "Modelled coordination recommendation, not an order.</div></div>"
            "</div>"
            '<div class="pull">It does not produce another dashboard. <span class="amber">It produces an order.</span></div>'
            + frame(
                shot("supply.png"), "app /supply · procurement priorities", "MEDINE supply pressure + procurement",
                cls="inline",
            ).replace('class="frame inline"', 'class="frame" style="height:150px;margin-top:12px"'),
        ),
    )

    # ---- 5 THE BOARD ----------------------------------------------------- #
    at_risk = int(stock["at_risk"]); at_risk_usd = float(stock["at_risk_usd"])
    expired = int(stock["expired"]); expired_usd = float(stock["expired_usd"])
    rescuable = int(stock["rescuable"]); rescuable_usd = float(stock["rescuable_usd"])
    slides.append(
        slide(
            5,
            "THE BOARD",
            "<h2>The board — one screen, every batch</h2>"
            f'<p class="lead">Live stock-at-risk board over {int(stock["batches"])} batches · '
            f'{int(stock["items"])} items · {int(stock["regions_with_stock"])} regions · horizon 45 days · as of 2026-11-28.</p>'
            '<div class="split" style="display:grid;grid-template-columns:.92fr 1.15fr;gap:20px;flex:1;min-height:0;align-items:stretch">'
            "<div style='display:flex;flex-direction:column;gap:12px'>"
            f'<div class="kpi"><div class="lbl">At risk</div><div class="num red">{at_risk}</div>'
            f'<div class="sub">batches · <b>{fmt_usd(at_risk_usd)}</b> at risk</div></div>'
            f'<div class="kpi"><div class="lbl">Expired</div><div class="num" style="color:var(--amber)">{expired}</div>'
            f'<div class="sub">batches · <b>{fmt_usd(expired_usd)}</b> already write-off</div></div>'
            f'<div class="kpi"><div class="lbl">Rescuable</div><div class="num green">{rescuable}</div>'
            f'<div class="sub">batches · <b>{fmt_usd(rescuable_usd)}</b> rescuable by matched move</div></div>'
            "</div>"
            + frame(shot("live.png"), "app / · live dispatch board", "MEDINE live dispatch board")
            + "</div>",
        ),
    )

    # ---- 6 EVERY FACILITY ------------------------------------------------ #
    slides.append(
        slide(
            6,
            "FACILITY VIEW",
            "<h2>Every facility, <span class='teal'>its own dashboard.</span></h2>"
            + '<div style="display:grid;grid-template-columns:1.25fr 1fr;gap:22px;flex:1;min-height:0;align-items:stretch">'
            + frame(shot("facility_top.png"), "app /facility · region portal", "Per-facility dashboard")
            + "<div style='display:flex;flex-direction:column;min-height:0'>"
            '<ul class="ticks">'
            "<li><b>Hospitals AND community pharmacies</b> — every region is a node.</li>"
            "<li><b>Own stock by expiry</b> — FEFO, soonest-dying first.</li>"
            "<li><b>Incoming + outgoing transfers</b> — what&#39;s arriving, what&#39;s leaving.</li>"
            "<li><b>Capacity vs need</b> — modelled pull index per region.</li>"
            "<li><b>Accept · Dispatch · Request</b> — one click on a matched order.</li>"
            "</ul>"
            '<div style="margin-top:auto;display:flex;gap:10px;flex-wrap:wrap">'
            f'<span class="chip teal"><span class="dot"></span>{FACILITY_VIEWS} views · 212 × 2</span>'
            '<span class="chip">no passwords</span>'
            '<span class="chip">baked static · works offline</span></div>'
            "</div></div>",
        ),
    )

    # ---- 7 PHARMACY + DRONE ---------------------------------------------- #
    def shelf_row(label: str, s: dict) -> str:
        return (
            f"<tr><td>{label}</td><td>{fmt_int(s['batches'])}</td><td>{fmt_int(s['units'])}</td>"
            f"<td>{fmt_int(s['at_risk'])}</td><td>{fmt_usd(s['value'])}</td></tr>"
        )

    slides.append(
        slide(
            7,
            "PHARMACY + DRONE",
            "<h2>Two shelves. <span class='teal'>One network.</span> Drone last mile.</h2>"
            + '<div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;height:175px;margin-bottom:12px">'
            + f'<div class="photo-card"><img src="{photo("pharmacy_shelf.jpg")}" alt="Pharmacist inspecting cold-chain insulin vials"><span class="photo-cap">Hospital &amp; community cold-chain scan</span></div>'
            + f'<div class="photo-card"><img src="{photo("drone_delivery.jpg")}" alt="Medical drone delivering cold-chain medicine to rural clinic"><span class="photo-cap">Drone last-mile dispatch · 41 min by air</span></div>'
            + "</div>"
            + '<div style="display:grid;grid-template-columns:1.25fr 1fr;gap:16px;flex:1;min-height:0">'
            + '<div class="card p2" style="display:flex;flex-direction:column;justify-content:center">'
            + '<table class="shelf"><thead><tr><th>Shelf</th><th>Batches</th><th>Units</th><th>At risk</th><th>Value</th></tr></thead><tbody>'
            + shelf_row("Hospital", HOSPITAL_SHELF)
            + shelf_row("Community", COMMUNITY_SHELF)
            + "</tbody></table>"
            + f'<div class="note">Total <b>{fmt_int(stock["batches"])} batches</b> · <b>{int(stock["items"])} items</b> · '
            + f"total <b>${SHELF_TOTAL_USD / 1e6:,.2f}m</b> · <b>424 Facility Profiles</b> (32 local currencies, CSV &amp; API).</div>"
            + '<div class="note" style="margin-top:4px;color:var(--teal)"><b>+ Organ Cold-Chain Rescue:</b> Heart (4h), Lungs (6h), Liver (12h), Kidney (24h) · ABO-matched + Air/Drone leg.</div></div>'
            + '<div class="drone"><div>'
            + DRONE_SVG
            + "</div><div>"
            + '<div class="lbl" style="margin-bottom:3px">DRONE · LAST MILE · modelled</div>'
            + f'<div style="font-size:13.5px;font-weight:700">{DRONE["batch"]} · {DRONE["item"]}</div>'
            + f'<div class="sub" style="margin-top:3px">{fmt_int(DRONE["qty"])} {DRONE["unit"]} · {DRONE["days"]}d · '
            + f'<b>{fmt_usd(DRONE["value_usd"])}</b> · {DRONE["country"]}</div>'
            + f'<div class="route">{DRONE["from"]} → {DRONE["to"]}'
            + f'<span class="badge">⏱ {DRONE["minutes_air"]} min by air</span></div>'
            + '<div class="note" style="margin-top:6px">write-off <b>$75,072+0.9tCO2e</b> vs <b>lands with 9 days</b>.</div>'
            + '<div class="note"><b>only flies when flying beats the write-off.</b></div>'
            + "</div></div></div>",
        ),
    )

    # ---- 8 ROUTING ------------------------------------------------------- #
    rows = "".join(
        f'<tr><td class="from">{frm}</td><td class="gap">{fg:.1f}</td><td class="arrow">→</td>'
        f'<td class="to">{to}</td><td class="gap">{tg:.1f}</td></tr>'
        for frm, fg, to, tg in ROUTES
    )
    slides.append(
        slide(
            8,
            "ROUTING",
            "<h2>24 pairings · <span class='teal'>5 domestic</span> + <span class='amber'>19 cross-border</span></h2>"
            '<p class="lead">Highest-pull critical region → lowest-gap spare region in the same income group. '
            "Reduces stranded stock and regional shortage at once. Gap = modelled coverage gap (0–100).</p>"
            '<div style="display:grid;grid-template-columns:1.35fr 1fr;gap:18px;flex:1;min-height:0;align-items:center">'
            "<div>"
            '<table class="route-table"><thead><tr><th>From region</th><th style="text-align:right">Gap</th>'
            '<th style="text-align:center"></th><th>To region</th><th style="text-align:right">Gap</th></tr></thead>'
            f"<tbody>{rows}</tbody></table>"
            '<div class="note"><b>modelled coordination recommendation, not an order.</b> '
            "Patients-redirected figures are modelled; nothing moves without Accept.</div>"
            '<div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap">'
            f'<span class="chip teal">{PAIRINGS_TOTAL} pairings</span>'
            f'<span class="chip">{PAIRINGS_DOMESTIC} domestic</span>'
            f'<span class="chip amber">{PAIRINGS_CROSS_BORDER} cross-border</span></div>'
            "</div>"
            + frame(shot("radar.png"), "app /radar · 212-region map", "212-region radar map")
            + "</div>",
        ),
    )

    # ---- 9 BUDGET -------------------------------------------------------- #
    pct = PCT_OF_ANNUAL_SPEND
    slides.append(
        slide(
            9,
            "BUDGET",
            "<h2>Closing a $632.5bn hole costs <span class='teal'>0.108%</span> of it.</h2>"
            '<div class="budget-nums">'
            f'<span class="num">USD {PROCUREMENT_TO_CLOSE_USD / 1e6:,.1f}m</span>'
            '<span style="font-size:20px;color:var(--dim)">closes the modelled gap =</span>'
            f'<span class="num amber" style="font-size:56px">{pct:.3f}%</span>'
            '<span style="font-size:20px;color:var(--dim)">of</span>'
            f'<span class="num" style="font-size:56px;color:var(--ink)">USD {ANNUAL_COST_USD / 1e9:,.1f}bn</span>'
            '<span style="font-size:15px;color:var(--dim)">annual spend</span></div>'
            '<div style="max-width:100%">'
            '<div class="lbl" style="margin-bottom:6px">gap closed vs total annual spend</div>'
            '<div class="bar-track"><div class="bar-fill" style="width:max(0.108%,3px)"></div>'
            '<div class="bar-mark"></div></div>'
            '<div style="display:flex;justify-content:space-between;font-family:var(--mono);font-size:10.5px;'
            'color:var(--dim);margin-top:6px"><span style="color:var(--amber)">0.108% ◀ this sliver</span><span>100%</span></div>'
            '<div class="zoom"><div class="lbl" style="margin-bottom:6px">zoom ×1000 · the sliver, to scale</div>'
            '<div class="bar-track"><div class="bar-fill" style="width:max(108%,3px)"></div></div></div>'
            "</div>"
            '<div class="pull" style="margin-top:18px;font-size:24px">not a building programme. <span class="amber">a routing layer.</span></div>'
            '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-top:14px">'
            '<div class="card"><div class="lbl">Modelled gap</div><div class="sub">misallocation, not new beds</div></div>'
            '<div class="card"><div class="lbl">Already inside budget</div><div class="sub">re-routing spend already spent</div></div>'
            '<div class="card"><div class="lbl">Stated as a model</div><div class="sub">observational prioritisation, not causal</div></div>'
            "</div>"
        ),
    )

    # ---- 10 WASTE & ENVIRONMENT ------------------------------------------ #
    slides.append(
        slide(
            10,
            "WASTE & ENVIRONMENT",
            "<h2>The annual bill for care that is <span class='amber'>then wasted.</span></h2>"
            '<div style="display:grid;grid-template-columns:1.1fr 1fr;gap:16px;flex:1;min-height:0;align-items:stretch">'
            "<div style='display:flex;flex-direction:column;gap:10px;min-height:0;overflow:hidden'>"
            '<div class="grid g2" style="gap:10px">'
            f'<div class="card stat"><div class="lbl">Avoidable bed-days</div><div class="num red" style="font-size:56px">{waste["bed_days"] / 1e6:,.1f}M</div><div class="sub">per year</div></div>'
            f'<div class="card stat"><div class="lbl">Population</div><div class="num" style="font-size:56px">{waste["population"] / 1e9:,.2f}bn</div><div class="sub">{COUNTRIES} countries</div></div>'
            f'<div class="card stat"><div class="lbl">Annual bill</div><div class="num amber" style="font-size:56px">${waste["cost_usd"] / 1e9:,.1f}bn</div><div class="sub">/ yr · $800 per bed-day</div></div>'
            f'<div class="card stat"><div class="lbl">CO2e</div><div class="num green" style="font-size:44px">{waste["co2e_low"]:,.1f}–{waste["co2e_high"]:,.1f}</div><div class="sub">Mt CO2e / yr</div></div>'
            "</div>"
            '<div class="card p2" style="flex:none">'
            '<div class="lbl" style="margin-bottom:8px">CO2e range · Mt / yr</div>'
            '<div class="range-track"><div class="range-fill"></div></div>'
            f'<div style="display:flex;justify-content:space-between;font-family:var(--mono);font-size:10.5px;color:var(--dim);margin-top:5px">'
            f"<span>0</span><span style='color:var(--teal)'>{waste['co2e_low']:.1f}</span><span style='color:var(--teal)'>{waste['co2e_high']:.1f}</span>"
            f"<span>{waste['co2e_high'] + 10:.0f}</span></div>"
            f'<div class="note">Emission factors <b>{waste["low_factor"]} / {waste["high_factor"]} kgCO2e per bed-day</b> '
            "(NHS Sustainable Development Unit / ERM-CSPM, 2015), applied by ward intensity. "
            "<b>explicitly stated model, not a measurement.</b></div></div>"
            "</div>"
            '<div style="min-height:0;display:flex;flex-direction:column">'
            + frame(shot("waste.png"), "app /waste · environmental impact", "Waste & environment view").replace(
                'class="frame ', 'style="height:100%;min-height:0" class="frame '
            )
            + "</div>"
            "</div>",
        ),
    )

    # ---- 11 METHOD + PROOF ----------------------------------------------- #
    proofs = [
        ("P1", "money does not buy outcomes · r=-0.049, n=5,936, 0.2%"),
        ("P1b", "money does not buy access · r=-0.316"),
        ("P2", "52 critical / 57 idle / 0 hold both"),
        ("P3", "23/32 backlog · +3.23wk median"),
        ("P4", "burnout 58.1→63.7 · r=+0.58"),
        ("P5", "common shock -10.72 · resid SD 2.68"),
        ("P6", "791M bed-days · $632bn · 30–70.8Mt"),
    ]
    slides.append(
        slide(
            11,
            "METHOD + PROOF",
            "<h2>Method. <span class='teal'>7 proofs.</span> Regenerated, not asserted.</h2>"
            '<div style="display:grid;grid-template-columns:1.2fr 1fr;gap:18px;flex:1;min-height:0;align-items:center">'
            "<div>"
            '<div class="chain">'
            '<span class="c">DuckDB star schema</span><span class="a">→</span>'
            '<span class="c">z-scored pull index</span><span class="a">→</span>'
            '<span class="c">greedy + budget allocation</span><span class="a">→</span>'
            '<span class="c">FEFO + Organ Cold-Chain</span><span class="a">→</span>'
            '<span class="c">scikit-learn ML (R² 0.805)</span></div>'
            '<div class="note" style="margin:0 0 8px">Capacity decomposed into <b>common shock + country-specific residual</b>; '
            "HistGradientBoosting forecasts elective wait (R² 0.805 vs Linear 0.414); 30 automated pytest checks.</div>"
            + f'<span class="chip teal"><span class="dot"></span>{len(proofs)} proofs · P1…P6 + P1b</span>'
            + '<span class="chip" style="margin-left:8px">regenerated by <span class="mono">pipeline.py</span> from public repo.</span>'
            + f'<div class="note" style="margin-top:8px"><span class="mono">{REPO_URL}</span> · '
            + "out/proof_claims.csv · DuckDB · pandas · NumPy</div>"
            + '<ul class="proofs">'
            + "".join(f"<li><b>{pid}</b> {txt}</li>" for pid, txt in proofs)
            + "</ul></div>"
            + frame(shot("method.png"), "app /method · pipeline", "Method pipeline view")
            + "</div>",
        ),
    )

    # ---- 12 CLOSE -------------------------------------------------------- #
    slides.append(
        '<section class="slide s12" data-n="12">'
        '<p class="pill" style="align-self:center;margin-bottom:14px">TEAM HACKERMON · MEDINE · 10Alytics Global Hackathon 2026</p>'
        f'<img class="logo" src="{LOGO_SVG}" alt="MEDINE logo">'
        f'{ECG_SVG.replace("margin:14px 0 6px", "margin:0 auto 14px")}'
        '<h2 style="margin-bottom:10px">Capacity, medicines &amp; organs — <span class="amber">turned into a decision.</span></h2>'
        '<p class="ask">Close a <span class="amber">$632.5bn</span> hole with a '
        '<span class="teal">$681.3m routing layer.</span><br>'
        '424 Facility Profiles · 32 Local Currencies · Organ Cold-Chain Rescue.</p>'
        '<div class="chips">'
        f'<span class="chip teal mono">Live: {SITE_URL}</span>'
        f'<span class="chip mono">Repo: {REPO_URL}</span>'
        '<span class="chip amber mono">PWA: /app.html</span>'
        "</div>"
        f'<div class="tags">{HASHTAGS}</div>'
        '<p class="disc">Synthetic dataset · modelled figures stated as models · not real evidence · '
        "modelled coordination recommendation, not an order.</p>"
        + footer(12)
        + "</section>"
    )

    return slides


# --------------------------------------------------------------------------- #
# HTML document
# --------------------------------------------------------------------------- #

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=1280, initial-scale=1">
<title>MEDINE — Predictive Healthcare Liquidity &amp; Dispatch Network</title>
<link rel="icon" href="{mark}">
<style>{css}</style>
</head>
<body>
<div class="deck" id="deck">
{slides}
</div>
</body>
</html>
"""


def render_pdf(html_path: Path, pdf_path: Path) -> None:
    from playwright.sync_api import sync_playwright

    force_css = (
        ".slide{display:flex!important;position:relative!important;inset:auto!important}"
        ".deck{height:auto!important;overflow:visible!important}"
    )
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", args=["--no-sandbox", "--disable-gpu"])
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.goto(html_path.as_uri(), wait_until="load", timeout=90_000)
        # wait for any images/fonts, then force every slide visible for print
        page.evaluate(
            """async () => {
                if (document.fonts && document.fonts.ready) { await document.fonts.ready; }
                const imgs = Array.from(document.images);
                await Promise.all(imgs.map(i => i.complete ? null : new Promise(r => {
                    i.addEventListener('load', r); i.addEventListener('error', r);
                })));
            }"""
        )
        page.add_style_tag(content=force_css)
        page.evaluate(
            """() => {
                document.querySelectorAll('.slide').forEach(s => {
                    s.classList.add('active');
                    s.style.display = 'flex';
                    s.style.position = 'relative';
                    s.style.inset = 'auto';
                });
                const deck = document.querySelector('.deck');
                if (deck) { deck.style.height = 'auto'; deck.style.overflow = 'visible'; }
            }"""
        )
        page.wait_for_timeout(700)
        page.emulate_media(media="print")
        page.wait_for_timeout(300)
        page.pdf(
            path=str(pdf_path),
            width="1280px",
            height="720px",
            print_background=True,
            prefer_css_page_size=False,
            margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
        )
        browser.close()


def main() -> None:
    # Read the current title slide member list BEFORE overwriting deck.html.
    team, members_html = read_member_list()

    bundle = load_analysis()
    slides = build_slides(bundle, team, members_html)
    assert len(slides) == 12, f"expected 12 slides, got {len(slides)}"

    html = HTML_TEMPLATE.format(css=CSS, slides="\n".join(slides), mark=MARK_SVG)
    DECK_HTML.write_text(html, encoding="utf-8")
    print(f"wrote {DECK_HTML} ({DECK_HTML.stat().st_size / 1e3:.0f} kB)")

    render_pdf(DECK_HTML, DECK_PDF)
    print(f"wrote {DECK_PDF} ({DECK_PDF.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
