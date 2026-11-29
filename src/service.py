"""MEDINE dispatch service - the engine, outside the app.

The console is the demo. *This* is the deployable part: the same models, reachable
over HTTP, emitting transfer orders a logistics team can load into whatever they
already use. A dashboard asks a human to look; a service lets a hospital system
ask a question.

Two ways in, one engine:

* **No arguments** - serves the challenge fixture, so the demo is reproducible
  from a clean checkout.
* **``MEDINE_LEDGER=/path/to/export.csv``** - serves a real stock export instead.
  Point it at a pharmacy or stores system and the same engine runs on live data.
  That swap is the only difference between a demo and a deployment, so it is a
  single environment variable rather than a rewrite.

The ingest contract is deliberately small. A stock system already knows these
five things about a batch; if it can export them, it can use MEDINE::

    item,system_id,qty,daily_use,expiry_date
    Insulin glargine 100IU,101,768,17.0,2026-12-05

Region name, country, income group, unit and unit cost are filled in from the
challenge region dimension when absent, because a pharmacy system should not have
to know WHO income groups to save a batch of insulin.

Run::

    ./.venv/bin/python src/service.py --export        # write the order files
    ./.venv/bin/python src/service.py --serve 8000    # JSON API on :8000

    curl -s localhost:8000/orders?limit=5 | python -m json.tool
    curl -s "localhost:8000/stranded?horizon=45" | python -m json.tool
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
sys.path.insert(0, str(ROOT / "src"))

import data as datalayer           # noqa: E402
import inventory                   # noqa: E402
import network as netlayer         # noqa: E402

HORIZON_DAYS = inventory.HORIZON_DAYS
SAFETY_DAYS = 7          # handling + transport buffer before a batch must land
ENGINE = "medine/1.0"

REQUIRED = ("item", "system_id", "qty", "daily_use")
EXPIRY_KEYS = ("expiry_date", "days_to_expiry")


# ------------------------------------------------------------------ ingest ----
def read_ledger(path: str | Path | None = None,
                con=None, as_of: pd.Timestamp | None = None) -> pd.DataFrame:
    """Load a stock export and normalise it to the engine's contract.

    Accepts either an absolute ``expiry_date`` (what a stores system holds) or a
    ``days_to_expiry`` integer (what a dashboard already computes). Anything the
    export does not carry is joined from the region dimension rather than
    guessed, and a missing required column fails loudly with the column named -
    a silent zero here would produce a confident, wrong order.
    """
    path = Path(path or os.environ.get("MEDINE_LEDGER") or inventory.LEDGER)
    if not path.exists():
        raise FileNotFoundError(f"{path} not found")
    df = pd.read_csv(path)
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"{path.name} is missing required column(s): {', '.join(missing)}")
    if not any(k in df.columns for k in EXPIRY_KEYS):
        raise ValueError(
            f"{path.name} needs one of {EXPIRY_KEYS}; without an expiry there is "
            "no waste risk to compute")

    as_of = pd.Timestamp(as_of or inventory.AS_OF)
    if "expiry_date" in df.columns:
        df["expiry_date"] = pd.to_datetime(df["expiry_date"])
        df["days_to_expiry"] = (df["expiry_date"] - as_of).dt.days
    else:
        df["days_to_expiry"] = df["days_to_expiry"].astype(int)
        df["expiry_date"] = as_of + pd.to_timedelta(df["days_to_expiry"], unit="D")

    # Fill the region metadata a stock system should not have to know.
    if con is not None and {"system_name", "country_name"} - set(df.columns):
        dim = con.execute(
            "SELECT DISTINCT system_id, system_name, country_name, iso3, "
            "income_group FROM v_perf").df()
        df = df.merge(dim, on="system_id", how="left", suffixes=("", "_dim"))
        for col in ("system_name", "country_name", "iso3", "income_group"):
            alt = f"{col}_dim"
            if alt in df.columns:
                df[col] = df[col].fillna(df[alt]) if col in df.columns else df[alt]
                df = df.drop(columns=[alt])
        df["system_name"] = df["system_name"].fillna(
            "Region " + df["system_id"].astype(str))
        df["country_name"] = df["country_name"].fillna("Unknown")
        df["iso3"] = df["iso3"].fillna("XXX")
        df["income_group"] = df["income_group"].fillna("Unknown")

    if "batch_id" not in df.columns:
        df["batch_id"] = ["B%04d" % i for i in range(len(df))]
    df = inventory.enrich_ledger(df)
    df["value_usd"] = df["qty"] * df["unit_usd"]
    return df


# ------------------------------------------------------------------ orders ----
def to_orders(matches: pd.DataFrame, ledger: pd.DataFrame,
              region_country: dict | None = None) -> pd.DataFrame:
    """Turn engine matches into transfer orders a stores team can execute.

    One row is one move: this batch, from here, to there, by this date, worth
    this much. ``must_move_by`` is expiry minus the handling buffer, not expiry
    itself - an order that lands on the last legal day is not an order.

    ``region_country`` is the full region -> country lookup. It cannot be read
    off the ledger: the ledger only holds regions that *hold stock*, so a
    destination region with nothing on its own shelf would come back blank.
    """
    cols = ["order_id", "batch_id", "item", "unit", "qty",
            "from_region", "from_country", "to_region", "to_country",
            "days_to_expiry", "must_move_by", "value_usd", "need_score",
            "route", "priority"]
    if matches is None or matches.empty:
        return pd.DataFrame(columns=cols)

    meta = ledger.drop_duplicates("batch_id").set_index("batch_id")
    lookup = dict(ledger.drop_duplicates("system_name")
                  .set_index("system_name")["country_name"].to_dict())
    lookup.update(region_country or {})
    rows = []
    for r in matches.itertuples():
        if r.batch_id not in meta.index:
            continue
        m = meta.loc[r.batch_id]
        days = int(r.days_to_expiry)
        rows.append(dict(
            order_id=f"MO-{r.batch_id}",
            batch_id=r.batch_id,
            item=r.item,
            unit=m["unit"],
            qty=int(r.stranded_qty),
            from_region=r.from_region,
            from_country=m["country_name"],
            to_region=r.to_region,
            to_country=lookup.get(r.to_region, "-"),
            days_to_expiry=days,
            must_move_by=(m["expiry_date"] - timedelta(days=SAFETY_DAYS)).date().isoformat(),
            value_usd=round(float(r.stranded_usd), 2),
            need_score=round(float(r.dest_pull_z), 3),
            route=r.route,
            priority=("CRITICAL" if days <= 14 else
                      "HIGH" if days <= 30 else "NORMAL"),
        ))
    out = pd.DataFrame(rows, columns=cols)
    rank = {"CRITICAL": 0, "HIGH": 1, "NORMAL": 2}
    return (out.sort_values(["priority", "days_to_expiry", "value_usd"],
                            key=lambda s: s.map(rank) if s.name == "priority" else s,
                            ascending=[True, True, False])
            .reset_index(drop=True))


def build(con=None, ledger_path: str | Path | None = None) -> dict:
    """Run the whole dispatch loop once and hand back every surface the API serves."""
    own_con = con is None
    con = con or datalayer.build(read_only=(ROOT / "out" / "challenge.duckdb").exists())
    led = read_ledger(ledger_path, con=con)
    risk = inventory.waste_risk(led, HORIZON_DAYS)
    signal = inventory.demand_signal(con)
    matches = inventory.rescue_matches(risk, signal)
    region_country = con.execute(
        "SELECT DISTINCT system_name, country_name FROM v_perf").df() \
        .set_index("system_name")["country_name"].to_dict()
    orders = to_orders(matches, led, region_country)
    radar = netlayer.capacity_radar(con)
    docs = netlayer.doctor_network(con)
    if own_con:
        con.close()
    return dict(orders=orders, risk=risk, radar=radar, doctors=docs,
                ledger=led, as_of=inventory.AS_OF)


# ---------------------------------------------------------------- export -----
def export(bundle: dict | None = None, out_dir: Path = OUT) -> dict[str, Path]:
    """Write the order files. These are the deliverables a logistics team loads."""
    bundle = bundle or build()
    out_dir.mkdir(exist_ok=True)
    files = {}
    files["orders"] = out_dir / "transfer_orders.csv"
    bundle["orders"].to_csv(files["orders"], index=False)

    shifts = bundle["doctors"]["matches"].copy()
    if not shifts.empty:
        shifts = shifts[shifts["shifts_assigned"] > 0]
    files["shifts"] = out_dir / "doctor_shifts.csv"
    shifts.to_csv(files["shifts"], index=False)
    return files


# ------------------------------------------------------------------ serve -----
def _jsonable(df: pd.DataFrame) -> list[dict]:
    d = df.copy()
    for c in d.columns:
        if pd.api.types.is_datetime64_any_dtype(d[c]):
            d[c] = d[c].dt.strftime("%Y-%m-%d")
    return json.loads(d.to_json(orient="records"))


def serve(port: int = 8000, ledger_path: str | Path | None = None) -> None:
    state = build(ledger_path=ledger_path)
    source = str(Path(ledger_path or os.environ.get("MEDINE_LEDGER")
                      or inventory.LEDGER).name)

    class Handler(BaseHTTPRequestHandler):
        server_version = ENGINE

        def log_message(self, *a):        # keep the console quiet
            pass

        def _send(self, payload, code: int = 200) -> None:
            body = json.dumps(payload, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):             # noqa: N802
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def do_POST(self):                # noqa: N802
            u = urlparse(self.path)
            route = u.path.rstrip("/") or "/"
            if route != "/ingest":
                return self._send({"error": "not found", "path": route}, 404)
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8", errors="replace")
            if self.headers.get("Content-Type", "").startswith("application/json"):
                try:
                    raw = json.loads(raw).get("csv", "")
                except Exception as exc:
                    return self._send({"error": f"invalid JSON: {exc}"}, 400)
            if not raw.strip():
                return self._send({"error": "empty CSV payload"}, 400)
            import tempfile
            try:
                with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as tf:
                    tf.write(raw)
                    tmp = Path(tf.name)
                try:
                    new_state = build(ledger_path=tmp)
                finally:
                    tmp.unlink(missing_ok=True)
                state.update(new_state)
                risk = inventory.waste_risk(state["ledger"], HORIZON_DAYS)
                hot = risk[risk["at_risk"]]
                return self._send({
                    "status": "ok",
                    "orders": int(len(state["orders"])),
                    "rescuable_usd": round(float(state["orders"]["value_usd"].sum()), 2) if len(state["orders"]) else 0.0,
                    "stranded_batches": int(len(hot)),
                    "stranded_usd": round(float(hot["stranded_usd"].sum()), 2),
                })
            except Exception as exc:
                return self._send({"error": str(exc)}, 400)

        def do_GET(self):                 # noqa: N802
            u = urlparse(self.path)
            q = parse_qs(u.query)
            limit = int(q.get("limit", ["200"])[0])
            route = u.path.rstrip("/") or "/"

            if route in ("/", "/health"):
                return self._send({
                    "service": ENGINE,
                    "status": "ok",
                    "as_of": state["as_of"],
                    "ledger": source,
                    "orders": len(state["orders"]),
                    "endpoints": ["/health", "/orders", "/stranded",
                                  "/radar", "/doctors"],
                })
            if route == "/orders":
                return self._send(_jsonable(state["orders"].head(limit)))
            if route == "/stranded":
                horizon = int(q.get("horizon", [str(HORIZON_DAYS)])[0])
                risk = inventory.waste_risk(state["ledger"], horizon)
                hot = risk[risk["at_risk"]]
                return self._send({
                    "horizon_days": horizon,
                    "batches": int(len(hot)),
                    "value_usd": round(float(hot["stranded_usd"].sum()), 2),
                    "batches_detail": _jsonable(
                        hot.nlargest(limit, "stranded_usd")[
                            ["batch_id", "item", "system_name", "country_name",
                             "qty", "daily_use", "days_to_expiry",
                             "stranded_qty", "stranded_usd", "risk_band"]]),
                })
            if route == "/radar":
                r = state["radar"]
                return self._send({
                    "regions": int(len(r)),
                    "critical": int(r["full"].sum()),
                    "idle": int(r["idle"].sum()),
                    "regions_detail": _jsonable(
                        r.nlargest(limit, "coverage_gap")[
                            ["system_name", "country_name", "coverage_gap",
                             "stress_band", "beds_free"]]),
                })
            if route == "/doctors":
                d = state["doctors"]
                return self._send({
                    "requests": int(d["totals"]["requests"]),
                    "matched": int(d["totals"]["matched"]),
                    "shifts_assigned": int(d["totals"]["shifts_assigned"]),
                    "matches": _jsonable(d["matches"].head(limit)),
                })
            return self._send({"error": "not found", "path": route}, 404)

    print(f"{ENGINE}  as_of={state['as_of']}  ledger={source}")
    print(f"  orders={len(state['orders'])}  "
          f"radar={int(state['radar']['full'].sum())} critical  "
          f"shifts={state['doctors']['totals']['shifts_assigned']}")
    print(f"  serving on http://0.0.0.0:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


# ------------------------------------------------------------------- main -----
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="MEDINE dispatch service")
    ap.add_argument("--serve", type=int, metavar="PORT", help="run the JSON API")
    ap.add_argument("--export", action="store_true", help="write out/transfer_orders.csv")
    ap.add_argument("--ledger", help="stock export to serve instead of the fixture")
    a = ap.parse_args()
    if a.export:
        files = export(build(ledger_path=a.ledger))
        for k, p in files.items():
            print(f"wrote {p}  ({sum(1 for _ in open(p)) - 1} rows)")
    elif a.serve:
        serve(a.serve, a.ledger)
    else:
        ap.print_help()