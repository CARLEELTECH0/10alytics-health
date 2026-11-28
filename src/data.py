"""Data layer: build a DuckDB star schema from the 10Alytics challenge CSVs.

The schema is intentionally a star: dimensions (country, date, optional
health_system) around two fact tables (health_performance, workforce).
Everything downstream (scorecard, waste model, NL agent) queries these views,
never the raw CSVs.
"""
from __future__ import annotations

import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DB_PATH = ROOT / "out" / "challenge.duckdb"

REQUIRED = {
    "country": "country.csv",
    "date": "date.csv",
    "fact_health_performance": "fact_health_performance.csv",
    "fact_workforce": "workforce.csv",
}
OPTIONAL = {"dim_health_system": "health_system.csv"}


def _resolve(name: str, candidates: list[str]) -> Path | None:
    for c in candidates:
        p = DATA / c
        if p.exists():
            return p
    return None


def build(rebuild: bool = False, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Create (or open) the DuckDB database and register views.

    ``read_only=True`` is for the app: DuckDB allows many read-only processes
    against one writer, which is what lets more than one person use a deployed
    demo at the same time. The pipeline writes, so it keeps the default.
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    fresh = rebuild or not DB_PATH.exists()
    if read_only and fresh:
        read_only = False          # nothing to open read-only yet
    con = duckdb.connect(str(DB_PATH), read_only=read_only)

    if fresh:
        for table, fname in REQUIRED.items():
            path = _resolve(table, [fname])
            if path is None:
                raise FileNotFoundError(
                    f"Missing required file {fname} in {DATA}"
                )
            con.execute(
                f"CREATE OR REPLACE TABLE {table} AS "
                f"SELECT * FROM read_csv_auto('{path}', header=true, union_by_name=true)"
            )

        for table, fname in OPTIONAL.items():
            path = _resolve(table, [fname, "health_system (1).csv"])
            if path is not None:
                con.execute(
                    f"CREATE OR REPLACE TABLE {table} AS "
                    f"SELECT * FROM read_csv_auto('{path}', header=true, union_by_name=true)"
                )

    # Convenience views used by every module. They are stored in the database
    # file, so a read-only connection (the deployed app) already sees them and
    # must not try to recreate them.
    if read_only:
        return con

    # A region is the unit the warehouse actually plans against (212 of them,
    # many per country), so carry its name and its urban/rural class through
    # every query rather than labelling a region by its country.
    region_cols = (
        "s.system_name, s.area_type, s.hospitals_count,"
        if has_region_dim(con)
        else "'Region ' || lpad(CAST(p.system_id AS VARCHAR),3,'0') AS system_name,"
             " 'Unknown' AS area_type, NULL AS hospitals_count,"
    )
    region_join = (
        "LEFT JOIN dim_health_system s USING (system_id)"
        if has_region_dim(con)
        else ""
    )
    con.execute(
        f"""
        CREATE OR REPLACE VIEW v_perf AS
        SELECT
            p.*,
            {region_cols}
            c.country_name, c.iso3, c.who_region, c.income_group,
            c.is_oecd_member, c.is_eu_member, c.healthcare_model,
            c.population_millions,
            d.year, d.quarter, d.year_quarter, d.pandemic_phase, d.is_acute_pandemic
        FROM fact_health_performance p
        {region_join}
        JOIN country c ON c.country_id = p.country_id
        JOIN date d ON d.date_id = p.date_id
        """
    )
    con.execute(
        """
        CREATE OR REPLACE VIEW v_workforce AS
        SELECT
            w.*,
            c.country_name, c.iso3, c.who_region, c.income_group,
            c.is_oecd_member, c.is_eu_member, c.healthcare_model,
            c.population_millions,
            d.year, d.year_quarter, d.pandemic_phase
        FROM fact_workforce w
        JOIN country c USING (country_id)
        JOIN date d USING (date_id)
        """
    )
    return con


def has_region_dim(con: duckdb.DuckDBPyConnection) -> bool:
    row = con.execute(
        "SELECT count(*) FROM information_schema.tables "
        "WHERE table_name = 'dim_health_system'"
    ).fetchone()
    return bool(row and row[0])


def schema_report(con: duckdb.DuckDBPyConnection) -> list[dict]:
    out = []
    for t in ["country", "date", "fact_health_performance", "fact_workforce", "dim_health_system"]:
        try:
            n = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            cols = con.execute(f"DESCRIBE {t}").fetchall()
            out.append({"table": t, "rows": n, "cols": len(cols)})
        except Exception:
            out.append({"table": t, "rows": None, "cols": None})
    return out


if __name__ == "__main__":
    con = build(rebuild=True)
    for r in schema_report(con):
        print(r)
    print("region dim present:", has_region_dim(con))
    print(con.execute("SELECT count(*) FROM v_perf").fetchone())