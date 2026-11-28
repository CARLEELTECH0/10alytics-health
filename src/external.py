"""External reference layer.

The challenge dataset describes *what happened* to each health system. It cannot
explain *why* one country recovered and another did not, because it carries no
structural context. This module supplies that context from named public sources,
and records the provenance of every value so the report can cite it.

Two kinds of external input:

1. LIVE INDICATORS — pulled from the World Bank Indicators API per country.
   Cached to ``data/external_indicators.csv`` so the analysis runs offline and
   reproducibly. Each row records the source, indicator code, year and the date
   it was retrieved.

2. REFERENCE CONSTANTS — published factors that are not country-specific
   (emission factors, cost benchmarks). These are curated in ``external/`` with
   their citation in ``external/SOURCES.md`` and are NOT fetched, because they
   come from reports rather than machine-readable APIs.

Nothing here is invented. Where a value is unavailable, it is left null and the
gap is surfaced rather than filled with a guess.
"""
from __future__ import annotations

import csv
import json
import urllib.error
import urllib.request
from dataclasses import dataclass, asdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
EXTERNAL = ROOT / "external"
CACHE = DATA / "external_indicators.csv"

RETRIEVED = date.today().isoformat()

# --------------------------------------------------------------------------
# Provenance registry. Every fetched series is declared here with its source.
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Indicator:
    code: str          # World Bank indicator code
    label: str         # human label used downstream
    unit: str
    institution: str
    url: str
    vintage: str       # latest reference year we expect to be populated


LIVE_INDICATORS: list[Indicator] = [
    Indicator(
        "NY.GDP.PCAP.CD", "gdp_per_capita_usd", "current US$",
        "World Bank, World Development Indicators",
        "https://data.worldbank.org/indicator/NY.GDP.PCAP.CD",
        "2023",
    ),
    Indicator(
        "SP.POP.65UP.TO.ZS", "pop_65plus_pct", "% of total population",
        "World Bank, World Development Indicators",
        "https://data.worldbank.org/indicator/SP.POP.65UP.TO.ZS",
        "2023",
    ),
    Indicator(
        "SH.XPD.CHEX.GD.ZS", "health_spend_pct_gdp", "% of GDP",
        "World Bank / WHO Global Health Expenditure Database",
        "https://data.worldbank.org/indicator/SH.XPD.CHEX.GD.ZS",
        "2022",
    ),
    Indicator(
        "SH.MED.PHYS.ZS", "physicians_per_1000", "per 1,000 people",
        "World Bank / WHO, Global Health Workforce Statistics",
        "https://data.worldbank.org/indicator/SH.MED.PHYS.ZS",
        "2021",
    ),
    Indicator(
        "SP.URB.TOTL.IN.ZS", "urban_pop_pct", "% of total population",
        "World Bank, World Development Indicators",
        "https://data.worldbank.org/indicator/SP.URB.TOTL.IN.ZS",
        "2023",
    ),
    Indicator(
        "EN.GHG.CO2.PC.CE.AR5", "co2_per_capita_t", "t CO2e per capita",
        "World Bank, World Development Indicators (EDGAR)",
        "https://data.worldbank.org/indicator/EN.GHG.CO2.PC.CE.AR5",
        "2022",
    ),
]

# Reference constants live in the repo, not the API. See external/SOURCES.md.
REFERENCE_FACTORS_FILE = EXTERNAL / "reference_factors.json"


# --------------------------------------------------------------------------
# Live fetch
# --------------------------------------------------------------------------

WB_URL = (
    "https://api.worldbank.org/v2/country/{iso3}/indicator/{code}"
    "?format=json&date={y0}:{y1}&per_page=100"
)


def _get_json(url: str, timeout: int = 30):
    req = urllib.request.Request(
        url, headers={"User-Agent": "10alytics-health/1.0 (research)"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


MULTI_URL = (
    "https://api.worldbank.org/v2/country/{codes}/indicator/{code}"
    "?format=json&date={y0}:{y1}&per_page=5000"
)


def fetch_indicator_all_countries(
    iso3_codes: list[str], ind: Indicator, y0: int = 2018, y1: int = 2024
) -> dict[str, list[tuple[int, float]]]:
    """One request per indicator, all countries at once.

    The World Bank API accepts semicolon-separated country codes, so the whole
    panel costs six requests instead of 192. Sequential per-country fetching
    takes minutes and hits timeouts; this takes seconds.
    """
    url = MULTI_URL.format(codes=";".join(iso3_codes), code=ind.code, y0=y0, y1=y1)
    try:
        payload = _get_json(url, timeout=60)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"  ! {ind.code}: {exc}")
        return {}
    if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
        return {}
    out: dict[str, list[tuple[int, float]]] = {}
    for r in payload[1]:
        iso = r.get("countryiso3code") or (r.get("country") or {}).get("id")
        if not iso or r.get("value") is None:
            continue
        out.setdefault(iso, []).append((int(r["date"]), float(r["value"])))
    return {k: sorted(v, key=lambda t: -t[0]) for k, v in out.items()}


def fetch_all(iso3_codes: list[str]) -> list[dict]:
    """Pull every declared indicator for every country. Returns tidy rows."""
    out: list[dict] = []
    for ind in LIVE_INDICATORS:
        print(f"fetching {ind.code} ({ind.label}) ...")
        series_by_country = fetch_indicator_all_countries(iso3_codes, ind)
        missing = [c for c in iso3_codes if c not in series_by_country]
        print(f"  got {len(series_by_country)}/{len(iso3_codes)} countries"
              + (f"; missing {missing}" if missing else ""))
        for iso3 in iso3_codes:
            series = series_by_country.get(iso3, [])
            if not series:
                out.append({
                    "iso3": iso3, "indicator_code": ind.code, "label": ind.label,
                    "unit": ind.unit, "basis": "unavailable", "year": None,
                    "value": None, "institution": ind.institution, "url": ind.url,
                    "retrieved": RETRIEVED,
                })
                continue
            # Baseline = last pre-pandemic year; latest = newest available.
            pre = next((v for y, v in series if y <= 2019), None)
            latest_year, latest_val = series[0]
            if pre is not None:
                out.append({
                    "iso3": iso3, "indicator_code": ind.code, "label": ind.label,
                    "unit": ind.unit, "basis": "pre_pandemic", "year": 2019,
                    "value": pre, "institution": ind.institution, "url": ind.url,
                    "retrieved": RETRIEVED,
                })
            out.append({
                "iso3": iso3, "indicator_code": ind.code, "label": ind.label,
                "unit": ind.unit, "basis": "latest", "year": latest_year,
                "value": latest_val, "institution": ind.institution, "url": ind.url,
                "retrieved": RETRIEVED,
            })
    return out


def write_cache(rows: list[dict]) -> Path:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    fields = ["iso3", "indicator_code", "label", "unit", "basis", "year",
              "value", "institution", "url", "retrieved"]
    with CACHE.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})
    return CACHE


# --------------------------------------------------------------------------
# Load
# --------------------------------------------------------------------------

def load_indicators(iso3_codes: list[str] | None = None) -> dict[str, dict]:
    """Return {iso3: {label: value}} from the cache, preferring the
    pre-pandemic baseline so structural comparison is not contaminated by
    pandemic-era spending spikes."""
    if not CACHE.exists():
        return {}
    table: dict[str, dict] = {}
    seen_basis: dict[tuple[str, str], str] = {}
    with CACHE.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            key = (r["iso3"], r["label"])
            basis = r.get("basis", "latest")
            # first write wins for pre_pandemic; latest only fills gaps
            if key in seen_basis and not (seen_basis[key] == "latest" and basis == "pre_pandemic"):
                continue
            seen_basis[key] = basis
            try:
                val = float(r["value"])
            except (TypeError, ValueError):
                continue
            table.setdefault(r["iso3"], {})[r["label"]] = val
            table[r["iso3"]]["_source_" + r["label"]] = r["url"]
            table[r["iso3"]]["_year_" + r["label"]] = r["year"]
    if iso3_codes:
        return {k: v for k, v in table.items() if k in iso3_codes}
    return table


def load_reference_factors() -> dict:
    """Published, non-country-specific constants (emission factors, costs)."""
    if REFERENCE_FACTORS_FILE.exists():
        return json.loads(REFERENCE_FACTORS_FILE.read_text(encoding="utf-8"))
    return {}


def citation_index() -> list[dict]:
    """Flat list of every external source used, for the report's references."""
    rows = []
    for ind in LIVE_INDICATORS:
        rows.append({
            "variable": ind.label, "unit": ind.unit,
            "source": ind.institution, "url": ind.url,
            "vintage": ind.vintage, "retrieved": RETRIEVED, "access": "live API (cached)",
        })
    for key, v in load_reference_factors().items():
        if isinstance(v, dict) and "source" in v:
            rows.append({
                "variable": v.get("label", key), "unit": v.get("unit", ""),
                "source": v["source"], "url": v.get("url", ""),
                "vintage": v.get("year", ""), "retrieved": RETRIEVED,
                "access": "published report",
            })
    return rows


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from data import build  # noqa: E402

    con = build()
    iso3 = [r[0] for r in con.execute("SELECT DISTINCT iso3 FROM country ORDER BY iso3").fetchall()]
    print(f"countries to fetch: {len(iso3)}")
    rows = fetch_all(iso3)
    path = write_cache(rows)
    ok = sum(1 for r in rows if r["value"] is not None)
    print(f"wrote {path} — {ok}/{len(rows)} values non-null")
    print("citations:", len(citation_index()))
