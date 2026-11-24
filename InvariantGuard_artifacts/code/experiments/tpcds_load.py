"""TPC-DS data set (scale factor SF) loaded into PostgreSQL.

Rows come from dsdgen, the TPC-DS data generator, as embedded in DuckDB's ``tpcds`` extension
(``CALL dsdgen(sf=...)``).  They are exported to CSV and bulk-loaded with COPY.  The 24 tables keep the
specification's column names and the specification's primary keys.  The specification declares its foreign keys
(tpcds_ri.sql) without referential actions; this loader declares the 20 below with ON DELETE CASCADE (the two
nullable customer keys with SET NULL) so that deleting a dimension row removes the fact rows that depend on it.
Composite foreign keys tie each returns table to its sales table.  Not an audited TPC-DS benchmark run.

Usage: python3 tpcds_load.py [SF=1] [dbname=tpcds_sf1]
"""
from __future__ import annotations

import os
import re
import sys
import time

import duckdb

from common import db

CSV_DIR = "/var/tmp/tpcds_csv"
TABLES = ["call_center", "catalog_page", "catalog_returns", "catalog_sales", "customer", "customer_address",
          "customer_demographics", "date_dim", "household_demographics", "income_band", "inventory", "item",
          "promotion", "reason", "ship_mode", "store", "store_returns", "store_sales", "time_dim", "warehouse",
          "web_page", "web_returns", "web_sales", "web_site"]
PK = {
    "call_center": "cc_call_center_sk", "catalog_page": "cp_catalog_page_sk",
    "catalog_returns": "cr_item_sk, cr_order_number", "catalog_sales": "cs_item_sk, cs_order_number",
    "customer": "c_customer_sk", "customer_address": "ca_address_sk", "customer_demographics": "cd_demo_sk",
    "date_dim": "d_date_sk", "household_demographics": "hd_demo_sk", "income_band": "ib_income_band_sk",
    "inventory": "inv_date_sk, inv_item_sk, inv_warehouse_sk", "item": "i_item_sk", "promotion": "p_promo_sk",
    "reason": "r_reason_sk", "ship_mode": "sm_ship_mode_sk", "store": "s_store_sk",
    "store_returns": "sr_item_sk, sr_ticket_number", "store_sales": "ss_item_sk, ss_ticket_number",
    "time_dim": "t_time_sk", "warehouse": "w_warehouse_sk", "web_page": "wp_web_page_sk",
    "web_returns": "wr_item_sk, wr_order_number", "web_sales": "ws_item_sk, ws_order_number",
    "web_site": "web_site_sk",
}
# (child table, child columns, parent table, parent columns, on delete)
FKS = [
    ("store_sales", "ss_sold_date_sk", "date_dim", "d_date_sk", "CASCADE"),
    ("store_sales", "ss_item_sk", "item", "i_item_sk", "CASCADE"),
    ("store_sales", "ss_customer_sk", "customer", "c_customer_sk", "CASCADE"),
    ("store_sales", "ss_store_sk", "store", "s_store_sk", "CASCADE"),
    ("store_returns", "sr_item_sk, sr_ticket_number", "store_sales", "ss_item_sk, ss_ticket_number", "CASCADE"),
    ("store_returns", "sr_customer_sk", "customer", "c_customer_sk", "CASCADE"),
    ("catalog_sales", "cs_sold_date_sk", "date_dim", "d_date_sk", "CASCADE"),
    ("catalog_sales", "cs_item_sk", "item", "i_item_sk", "CASCADE"),
    ("catalog_sales", "cs_bill_customer_sk", "customer", "c_customer_sk", "CASCADE"),
    ("catalog_sales", "cs_warehouse_sk", "warehouse", "w_warehouse_sk", "CASCADE"),
    ("catalog_returns", "cr_item_sk, cr_order_number", "catalog_sales", "cs_item_sk, cs_order_number", "CASCADE"),
    ("web_sales", "ws_sold_date_sk", "date_dim", "d_date_sk", "CASCADE"),
    ("web_sales", "ws_item_sk", "item", "i_item_sk", "CASCADE"),
    ("web_sales", "ws_bill_customer_sk", "customer", "c_customer_sk", "CASCADE"),
    ("web_sales", "ws_warehouse_sk", "warehouse", "w_warehouse_sk", "CASCADE"),
    ("web_returns", "wr_item_sk, wr_order_number", "web_sales", "ws_item_sk, ws_order_number", "CASCADE"),
    ("inventory", "inv_date_sk", "date_dim", "d_date_sk", "CASCADE"),
    ("inventory", "inv_item_sk", "item", "i_item_sk", "CASCADE"),
    ("inventory", "inv_warehouse_sk", "warehouse", "w_warehouse_sk", "CASCADE"),
    ("customer", "c_current_addr_sk", "customer_address", "ca_address_sk", "SET NULL"),
]
# child-key indexes the cascades need (columns already covered by a primary-key prefix are omitted)
INDEXES = ["store_sales(ss_sold_date_sk)", "store_sales(ss_customer_sk)", "store_sales(ss_store_sk)",
           "store_returns(sr_customer_sk)", "catalog_sales(cs_sold_date_sk)", "catalog_sales(cs_bill_customer_sk)",
           "catalog_sales(cs_warehouse_sk)", "web_sales(ws_sold_date_sk)", "web_sales(ws_bill_customer_sk)",
           "web_sales(ws_warehouse_sk)", "inventory(inv_item_sk)", "inventory(inv_warehouse_sk)",
           "customer(c_current_addr_sk)"]


def pg_type(duck: str) -> str:
    d = duck.upper()
    m = re.match(r"DECIMAL\((\d+),\s*(\d+)\)", d)
    if m:
        return f"numeric({m.group(1)},{m.group(2)})"
    return {"INTEGER": "integer", "BIGINT": "bigint", "VARCHAR": "varchar", "DATE": "date", "TIME": "time",
            "DOUBLE": "double precision", "SMALLINT": "smallint"}.get(d, "varchar")


def export_csv(sf: float) -> dict:
    os.makedirs(CSV_DIR, exist_ok=True)
    os.chmod(CSV_DIR, 0o777)
    t = time.time()
    d = duckdb.connect()
    d.execute("INSTALL tpcds")
    d.execute("LOAD tpcds")
    d.execute(f"CALL dsdgen(sf={sf})")
    gen = round(time.time() - t, 1)
    print(f"  dsdgen sf={sf}: {gen}s", flush=True)
    ddl = {}
    counts = {}
    for tbl in TABLES:
        cols = d.execute(f"DESCRIBE {tbl}").fetchall()
        ddl[tbl] = ", ".join(f'"{c[0]}" {pg_type(c[1])}' for c in cols)
        counts[tbl] = d.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        d.execute(f"COPY {tbl} TO '{CSV_DIR}/{tbl}.csv' (FORMAT CSV, HEADER FALSE)")
        os.chmod(f"{CSV_DIR}/{tbl}.csv", 0o644)
    d.close()
    return {"dsdgen_seconds": gen, "ddl": ddl, "counts": counts, "export_seconds": round(time.time() - t, 1)}


def load_pg(meta: dict, sf: float, dbname: str) -> dict:
    t_all = time.time()
    db.drop_db(dbname)
    with db.connect() as c:
        c.execute(f'CREATE DATABASE "{dbname}"')
    conn = db.connect(dbname)
    conn.execute("SET synchronous_commit = off")
    timings = {}
    for tbl in TABLES:
        conn.execute(f'CREATE TABLE "{tbl}" ({meta["ddl"][tbl]})')
    for tbl in TABLES:
        t = time.time()
        conn.execute(f"COPY \"{tbl}\" FROM '{CSV_DIR}/{tbl}.csv' (FORMAT CSV)")
        timings[f"copy_{tbl}"] = round(time.time() - t, 1)
        print(f"  copied {tbl:24s} {meta['counts'][tbl]:>10,} rows {timings[f'copy_{tbl}']:6.1f}s", flush=True)
    t = time.time()
    for tbl, cols in PK.items():
        conn.execute(f'ALTER TABLE "{tbl}" ADD PRIMARY KEY ({cols})')
    timings["primary_keys"] = round(time.time() - t, 1)
    print(f"  primary keys {timings['primary_keys']}s", flush=True)
    t = time.time()
    for ix in INDEXES:
        tbl, cols = ix.split("(")
        conn.execute(f"CREATE INDEX ON {tbl} ({cols}")
    timings["child_key_indexes"] = round(time.time() - t, 1)
    print(f"  child-key indexes {timings['child_key_indexes']}s", flush=True)
    t = time.time()
    skipped = []
    for child, ccols, parent, pcols, act in FKS:
        try:
            conn.execute(f'ALTER TABLE "{child}" ADD FOREIGN KEY ({ccols}) REFERENCES "{parent}" ({pcols}) ON DELETE {act}')
        except Exception as e:           # a generator row set that violates a declared key is reported, not hidden
            skipped.append({"fk": f"{child}({ccols}) -> {parent}({pcols})", "error": str(e).splitlines()[0]})
            print("  FK skipped:", skipped[-1], flush=True)
    timings["foreign_keys"] = round(time.time() - t, 1)
    print(f"  foreign keys {timings['foreign_keys']}s ({len(FKS) - len(skipped)} declared, {len(skipped)} skipped)", flush=True)
    db.install_watermarks(conn)
    t = time.time()
    conn.execute("VACUUM ANALYZE")
    timings["vacuum_analyze"] = round(time.time() - t, 1)
    size = conn.execute("SELECT pg_size_pretty(pg_database_size(current_database()))").fetchone()[0]
    conn.close()
    out = {"dataset": "TPC-DS (dsdgen)", "scale_factor": sf, "database": dbname, "rows": meta["counts"],
           "total_rows": sum(meta["counts"].values()), "size": size, "foreign_keys_declared": len(FKS) - len(skipped),
           "foreign_keys_skipped": skipped, "dsdgen_seconds": meta["dsdgen_seconds"], "load_seconds": timings,
           "total_seconds": round(time.time() - t_all, 1)}
    print(out, flush=True)
    return out


if __name__ == "__main__":
    sf = float(sys.argv[1]) if len(sys.argv) > 1 else 1
    name = sys.argv[2] if len(sys.argv) > 2 else f"tpcds_sf{int(sf) if sf == int(sf) else sf}"
    m = export_csv(sf)
    load_pg(m, sf, name)
