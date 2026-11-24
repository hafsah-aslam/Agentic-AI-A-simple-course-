"""TPC-C data set at W warehouses, loaded into PostgreSQL.

The official TPC-C kits (HammerDB, BenchmarkSQL) are not available in the sandbox this was run in, so the
population is generated here, in SQL, following clause 4.3.3 of the specification: cardinalities per warehouse
(10 districts, 3,000 customers per district, one initial order per customer, 5-15 order lines per order,
100,000 stock rows, a global 100,000-row item table), NURand-skewed customer last names and order-line item ids,
10% remote supply warehouses at 1%, and 900 open new orders per district.  The text columns are random strings of
the specified lengths.  This is a TPC-C-*shaped* data set for admission-control experiments, not an audited
TPC-C benchmark run.

Usage: python3 tpcc_load.py [W=20] [dbname=tpcc_w20]
"""
from __future__ import annotations

import sys
import time

from common import db

HELPERS = """
CREATE OR REPLACE FUNCTION tpcc_rstr(n int) RETURNS text LANGUAGE sql VOLATILE AS $$
  SELECT left(translate(md5(random()::text) || md5(random()::text) || md5(random()::text) || md5(random()::text),
                        '0123456789', 'ghijklmnop'), n) $$;
CREATE OR REPLACE FUNCTION tpcc_rstr(lo int, hi int) RETURNS text LANGUAGE sql VOLATILE AS $$
  SELECT tpcc_rstr(lo + floor(random() * (hi - lo + 1))::int) $$;
CREATE OR REPLACE FUNCTION tpcc_nurand(a int, x int, y int, c int) RETURNS int LANGUAGE sql VOLATILE AS $$
  SELECT ((((floor(random() * (a + 1)))::int | (x + floor(random() * (y - x + 1))::int)) + c) % (y - x + 1)) + x $$;
CREATE OR REPLACE FUNCTION tpcc_lastname(n int) RETURNS text LANGUAGE sql IMMUTABLE AS $$
  SELECT (ARRAY['BAR','OUGHT','ABLE','PRI','PRES','ESE','ANTI','CALLY','ATION','EING'])[1 + (n / 100) % 10]
      || (ARRAY['BAR','OUGHT','ABLE','PRI','PRES','ESE','ANTI','CALLY','ATION','EING'])[1 + (n / 10) % 10]
      || (ARRAY['BAR','OUGHT','ABLE','PRI','PRES','ESE','ANTI','CALLY','ATION','EING'])[1 + n % 10] $$;
CREATE OR REPLACE FUNCTION tpcc_zip() RETURNS text LANGUAGE sql VOLATILE AS $$
  SELECT lpad(floor(random() * 10000)::int::text, 4, '0') || '11111' $$;
"""


def populate(W: int) -> list[tuple[str, str]]:
    cl, ci = 173, 5987      # NURand run-time constants C (any value in range is allowed by the specification)
    return [
        ("item", f"""INSERT INTO item SELECT g, 1 + floor(random() * 10000)::int, tpcc_rstr(14, 24),
              round((1 + random() * 99)::numeric, 2),
              CASE WHEN random() < 0.1 THEN 'ORIGINAL' || tpcc_rstr(18, 42) ELSE tpcc_rstr(26, 50) END
              FROM generate_series(1, 100000) g"""),
        ("warehouse", f"""INSERT INTO warehouse SELECT w, tpcc_rstr(6, 10), tpcc_rstr(10, 20), tpcc_rstr(10, 20),
              tpcc_rstr(10, 20), tpcc_rstr(2), tpcc_zip(), round((random() * 0.2)::numeric, 4), 300000.00
              FROM generate_series(1, {W}) w"""),
        ("district", f"""INSERT INTO district SELECT d, w, tpcc_rstr(6, 10), tpcc_rstr(10, 20), tpcc_rstr(10, 20),
              tpcc_rstr(10, 20), tpcc_rstr(2), tpcc_zip(), round((random() * 0.2)::numeric, 4), 30000.00, 3001
              FROM generate_series(1, {W}) w, generate_series(1, 10) d"""),
        ("customer", f"""INSERT INTO customer SELECT c, d, w, tpcc_rstr(8, 16), 'OE',
              CASE WHEN c <= 1000 THEN tpcc_lastname(c - 1) ELSE tpcc_lastname(tpcc_nurand(255, 0, 999, {cl})) END,
              tpcc_rstr(10, 20), tpcc_rstr(10, 20), tpcc_rstr(10, 20), tpcc_rstr(2), tpcc_zip(),
              lpad(floor(random() * 1e15)::bigint::text, 16, '0'), now(),
              CASE WHEN random() < 0.1 THEN 'BC' ELSE 'GC' END, 50000.00, round((random() * 0.5)::numeric, 4),
              -10.00, 10.00, 1, 0, tpcc_rstr(300, 500)
              FROM generate_series(1, {W}) w, generate_series(1, 10) d, generate_series(1, 3000) c"""),
        ("history", """INSERT INTO history (h_c_id, h_c_d_id, h_c_w_id, h_d_id, h_w_id, h_date, h_amount, h_data)
              SELECT c_id, c_d_id, c_w_id, c_d_id, c_w_id, now(), 10.00, tpcc_rstr(12, 24) FROM customer"""),
        ("stock", f"""INSERT INTO stock SELECT i, w, 10 + floor(random() * 91)::int,
              left(md5(i::text || w::text || '1'), 24), left(md5(i::text || w::text || '2'), 24),
              left(md5(i::text || w::text || '3'), 24), left(md5(i::text || w::text || '4'), 24),
              left(md5(i::text || w::text || '5'), 24), left(md5(i::text || w::text || '6'), 24),
              left(md5(i::text || w::text || '7'), 24), left(md5(i::text || w::text || '8'), 24),
              left(md5(i::text || w::text || '9'), 24), left(md5(i::text || w::text || '10'), 24), 0, 0, 0,
              CASE WHEN random() < 0.1 THEN 'ORIGINAL' || tpcc_rstr(18, 42) ELSE tpcc_rstr(26, 50) END
              FROM generate_series(1, {W}) w, generate_series(1, 100000) i"""),
        ("orders", f"""INSERT INTO orders SELECT o, d, w, perm, now(),
              CASE WHEN o <= 2100 THEN 1 + floor(random() * 10)::int END, 5 + floor(random() * 11)::int, 1
              FROM (SELECT w, d, o, row_number() OVER (PARTITION BY w, d ORDER BY random()) AS perm
                    FROM generate_series(1, {W}) w, generate_series(1, 10) d, generate_series(1, 3000) o) t"""),
        ("new_order", "INSERT INTO new_order SELECT o_id, o_d_id, o_w_id FROM orders WHERE o_id > 2100"),
        ("order_line", f"""INSERT INTO order_line SELECT o.o_id, o.o_d_id, o.o_w_id, n,
              tpcc_nurand(8191, 1, 100000, {ci}),
              CASE WHEN {W} > 1 AND random() < 0.01
                   THEN ((o.o_w_id - 1 + 1 + floor(random() * ({W} - 1))::int) % {W}) + 1 ELSE o.o_w_id END,
              CASE WHEN o.o_id <= 2100 THEN now() END, 5,
              CASE WHEN o.o_id <= 2100 THEN 0.00 ELSE round((0.01 + random() * 9999.98)::numeric, 2) END,
              left(md5(random()::text), 24)
              FROM orders o CROSS JOIN LATERAL generate_series(1, o.o_ol_cnt) n"""),
    ]


def load(W: int = 20, dbname: str = "tpcc_w20") -> dict:
    fdir = db.DATA / "fixtures" / "tpcc_cascade"
    t_all = time.time()
    db.drop_db(dbname)
    with db.connect() as c:
        c.execute(f'CREATE DATABASE "{dbname}"')
    conn = db.connect(dbname)
    conn.execute("SELECT setseed(0.42)")
    conn.execute("SET synchronous_commit = off")
    conn.execute(HELPERS)
    conn.execute((fdir / "schema.sql").read_text())
    timings = {}
    for tbl, sql in populate(W):
        t = time.time()
        conn.execute(sql)
        timings[tbl] = round(time.time() - t, 1)
        print(f"  loaded {tbl:11s} {timings[tbl]:7.1f}s", flush=True)
    t = time.time()
    conn.execute((fdir / "constraints.sql").read_text())
    timings["constraints_and_indexes"] = round(time.time() - t, 1)
    print(f"  constraints+indexes {timings['constraints_and_indexes']}s", flush=True)
    db.install_watermarks(conn)
    t = time.time()
    conn.execute("VACUUM ANALYZE")
    timings["vacuum_analyze"] = round(time.time() - t, 1)
    counts = {r[0]: conn.execute(f'SELECT COUNT(*) FROM "{r[0]}"').fetchone()[0] for r in conn.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1").fetchall()}
    size = conn.execute("SELECT pg_size_pretty(pg_database_size(current_database()))").fetchone()[0]
    conn.close()
    out = {"dataset": "TPC-C-shaped", "warehouses": W, "database": dbname, "rows": counts,
           "total_rows": sum(counts.values()), "size": size, "load_seconds": timings,
           "total_seconds": round(time.time() - t_all, 1)}
    print(out, flush=True)
    return out


if __name__ == "__main__":
    W = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    load(W, sys.argv[2] if len(sys.argv) > 2 else f"tpcc_w{W}")
