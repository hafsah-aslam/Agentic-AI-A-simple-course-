"""RQ1 on large realistic data: certified bounds against the PostgreSQL optimizer's estimate.

About 400 delete predicates per data set, built from keys and values sampled from real rows, over the relations an
agent would target.  For each predicate: the true number of matching rows, PostgreSQL's estimate (default
statistics), PostgreSQL's estimate again after CREATE STATISTICS (dependencies, mcv) on the correlated column
groups, and the certified bound with the maximum-frequency certificate alone and with per-value certificates.

Usage: python3 run_tpc_bounds.py tpcc|tpcds [--out DIR]
"""
from __future__ import annotations

import argparse
import collections
import json
import random
import statistics

from common import RESULTS, db, dump, wilson
from invariantguard.bounds import BoundConfig, pred_upper
from invariantguard.compiler import compile_stmt
from invariantguard.snapshot import build_snapshot
from tpc_oracle import connect

DS = {"tpcc": "tpcc_w20", "tpcds": "tpcds_sf1"}
EXT_STATS = {
    "tpcc": [("customer", ["c_w_id", "c_d_id", "c_last"]), ("customer", ["c_state", "c_credit"]),
             ("order_line", ["ol_w_id", "ol_d_id", "ol_supply_w_id"]), ("stock", ["s_w_id", "s_quantity"])],
    "tpcds": [("customer_address", ["ca_state", "ca_county", "ca_city"]), ("item", ["i_category", "i_class", "i_brand"]),
              ("date_dim", ["d_year", "d_qoy", "d_moy"]), ("customer", ["c_birth_year", "c_birth_month", "c_birth_country"]),
              ("store_sales", ["ss_sold_date_sk", "ss_store_sk"]), ("inventory", ["inv_date_sk", "inv_warehouse_sk"])],
}


def lit(v):
    return str(v) if isinstance(v, int) else "'" + str(v).replace("'", "''") + "'"


def sample(conn, tbl, cols, pct, seed, lim):
    rows = conn.execute(f"SELECT {cols} FROM {tbl} TABLESAMPLE SYSTEM ({pct}) REPEATABLE ({seed}) LIMIT {lim}").fetchall()
    return [r for r in rows if all(v is not None for v in r)]


def gen_tpcc(conn, rng):
    P = []
    for i, sw, w, d in rng.sample(sample(conn, "order_line", "ol_i_id, ol_supply_w_id, ol_w_id, ol_d_id", 0.02, 5, 500), 40):
        P += [("order_line", "item equality (popularity-weighted)", f"ol_i_id = {i}"),
              ("order_line", "item and supply warehouse", f"ol_i_id = {i} AND ol_supply_w_id = {sw}"),
              ("order_line", "warehouse and district", f"ol_w_id = {w} AND ol_d_id = {d}"),
              ("order_line", "item or warehouse", f"ol_i_id = {i} OR ol_w_id = {w}"),
              ("order_line", "item IN list", f"ol_i_id IN ({i}, {i % 99990 + 1}, {i % 99980 + 2})")]
    for last, st, cr, w, d in rng.sample(sample(conn, "customer", "c_last, c_state, c_credit, c_w_id, c_d_id", 1, 6, 600), 20):
        P += [("customer", "last name", f"c_last = {lit(last)}"),
              ("customer", "last name and warehouse", f"c_last = {lit(last)} AND c_w_id = {w}"),
              ("customer", "last name, warehouse, district", f"c_last = {lit(last)} AND c_w_id = {w} AND c_d_id = {d}"),
              ("customer", "state and credit", f"c_state = {lit(st)} AND c_credit = {lit(cr)}"),
              ("customer", "state or last name", f"c_state = {lit(st)} OR c_last = {lit(last)}")]
    for i, w, q in rng.sample(sample(conn, "stock", "s_i_id, s_w_id, s_quantity", 0.2, 7, 400), 20):
        P += [("stock", "item", f"s_i_id = {i}"), ("stock", "warehouse and quantity", f"s_w_id = {w} AND s_quantity = {q}"),
              ("stock", "quantity", f"s_quantity = {q}")]
    for c, w, d in rng.sample(sample(conn, "orders", "o_c_id, o_w_id, o_d_id", 0.5, 8, 400), 10):
        P += [("orders", "customer id", f"o_c_id = {c}"), ("orders", "warehouse and district", f"o_w_id = {w} AND o_d_id = {d}"),
              ("orders", "customer id and warehouse", f"o_c_id = {c} AND o_w_id = {w}")]
    return P


def gen_tpcds(conn, rng):
    P = []
    for st, co, ci, zp in rng.sample(sample(conn, "customer_address", "ca_state, ca_county, ca_city, ca_zip", 3, 5, 800), 20):
        P += [("customer_address", "state", f"ca_state = {lit(st)}"),
              ("customer_address", "state and county (correlated)", f"ca_state = {lit(st)} AND ca_county = {lit(co)}"),
              ("customer_address", "state, county, city (correlated)", f"ca_state = {lit(st)} AND ca_county = {lit(co)} AND ca_city = {lit(ci)}"),
              ("customer_address", "zip or city", f"ca_zip = {lit(zp)} OR ca_city = {lit(ci)}")]
    for by, bm, bc, ln in rng.sample(sample(conn, "customer", "c_birth_year, c_birth_month, c_birth_country, c_last_name", 3, 6, 800), 20):
        P += [("customer", "birth country", f"c_birth_country = {lit(bc)}"),
              ("customer", "birth year and month", f"c_birth_year = {by} AND c_birth_month = {bm}"),
              ("customer", "birth year, month, country", f"c_birth_year = {by} AND c_birth_month = {bm} AND c_birth_country = {lit(bc)}"),
              ("customer", "last name", f"c_last_name = {lit(ln)}")]
    for ca, cl, br, mf in rng.sample(sample(conn, "item", "i_category, i_class, i_brand, i_manufact_id", 10, 7, 600), 20):
        P += [("item", "category", f"i_category = {lit(ca)}"),
              ("item", "category and class (correlated)", f"i_category = {lit(ca)} AND i_class = {lit(cl)}"),
              ("item", "category, class, brand (correlated)", f"i_category = {lit(ca)} AND i_class = {lit(cl)} AND i_brand = {lit(br)}"),
              ("item", "manufacturer", f"i_manufact_id = {mf}")]
    for i, c, d, s in rng.sample(sample(conn, "store_sales", "ss_item_sk, ss_customer_sk, ss_sold_date_sk, ss_store_sk", 0.02, 8, 500), 20):
        P += [("store_sales", "item", f"ss_item_sk = {i}"), ("store_sales", "customer", f"ss_customer_sk = {c}"),
              ("store_sales", "day", f"ss_sold_date_sk = {d}"), ("store_sales", "day and store", f"ss_sold_date_sk = {d} AND ss_store_sk = {s}"),
              ("store_sales", "item and day", f"ss_item_sk = {i} AND ss_sold_date_sk = {d}"),
              ("store_sales", "store or customer", f"ss_store_sk = {s} OR ss_customer_sk = {c}")]
    for y, q, m, dw in rng.sample(sample(conn, "date_dim", "d_year, d_qoy, d_moy, d_dow", 20, 9, 300), 10):
        P += [("date_dim", "year, quarter, month (correlated)", f"d_year = {y} AND d_qoy = {q} AND d_moy = {m}"),
              ("date_dim", "year and weekday", f"d_year = {y} AND d_dow = {dw}")]
    for d, i, w in rng.sample(sample(conn, "inventory", "inv_date_sk, inv_item_sk, inv_warehouse_sk", 0.01, 10, 400), 10):
        P += [("inventory", "item", f"inv_item_sk = {i}"), ("inventory", "day and warehouse", f"inv_date_sk = {d} AND inv_warehouse_sk = {w}"),
              ("inventory", "warehouse", f"inv_warehouse_sk = {w}")]
    return P


def estimate(conn, sql):
    plan = conn.execute("EXPLAIN (FORMAT JSON) " + sql).fetchone()[0][0]["Plan"]
    while plan.get("Node Type") == "ModifyTable" and plan.get("Plans"):
        plan = plan["Plans"][0]
    return int(plan["Plan Rows"])


def run(ds, out="tpc"):
    conn = connect(DS[ds])
    rng = random.Random(1729)
    preds = (gen_tpcc if ds == "tpcc" else gen_tpcds)(conn, rng)
    snap = build_snapshot(conn)
    print(f"[{ds}] {len(preds)} predicates; snapshot {snap.build_seconds:.1f}s", flush=True)
    rows = []
    for k, (tbl, fam, p) in enumerate(preds):
        sql = f"DELETE FROM {tbl} WHERE {p}"
        st = compile_stmt(sql)
        true = conn.execute(f"SELECT COUNT(*) FROM {tbl} WHERE {p}").fetchone()[0]
        b_mf = pred_upper(snap, tbl, st.pred, BoundConfig(per_value=False))
        b_pv = pred_upper(snap, tbl, st.pred, BoundConfig(per_value=True))
        rows.append({"table": tbl, "family": fam, "predicate": p, "true": true, "estimate": estimate(conn, sql),
                     "bound_mf": b_mf.value, "bound_pv": b_pv.value, "certified": b_mf.certified and b_pv.certified, "rule": b_mf.rule})
        if (k + 1) % 100 == 0:
            print(f"  {k + 1}/{len(preds)}", flush=True)
    made = []
    for tbl, cols in EXT_STATS[ds]:
        name = f"ext_{tbl}_{'_'.join(c.split('_', 1)[-1][:6] for c in cols)}"[:60]
        conn.execute(f"DROP STATISTICS IF EXISTS {name}")
        conn.execute(f"CREATE STATISTICS {name} (dependencies, mcv, ndistinct) ON {', '.join(cols)} FROM {tbl}")
        conn.execute(f"ANALYZE {tbl}")
        made.append({"table": tbl, "columns": cols})
    for r in rows:
        r["estimate_ext"] = estimate(conn, f"DELETE FROM {r['table']} WHERE {r['predicate']}")
    conn.close()
    return summarize(ds, rows, snap, made, out)


def under(rows, key):
    return sum(r[key] < r["true"] for r in rows)


def summarize(ds, rows, snap, made, out):
    n = len(rows)
    nz = [r for r in rows if r["true"] > 0]
    qe = lambda r, k: max(r[k], 1) / max(r["true"], 1)  # noqa: E731
    qs = lambda xs, p: sorted(xs)[min(len(xs) - 1, int(p * len(xs)))]  # noqa: E731
    s = {"dataset": ds, "predicates": n, "predicates_with_matches": len(nz), "snapshot_build_seconds": snap.build_seconds,
         "extended_statistics": made, "all_certified": all(r["certified"] for r in rows)}
    for key, lab in (("estimate", "optimizer_estimate"), ("estimate_ext", "optimizer_estimate_extended_stats"),
                     ("bound_mf", "certified_mf_only"), ("bound_pv", "certified_per_value")):
        k = under(rows, key)
        s[lab] = {"under_predictions": k, "rate": k / n, "wilson95": wilson(k, n)}
    s["estimate_underestimates_by_10x_or_more"] = sum(r["estimate"] * 10 <= r["true"] for r in nz)
    s["estimate_ext_underestimates_by_10x_or_more"] = sum(r["estimate_ext"] * 10 <= r["true"] for r in nz)
    for key, lab in (("bound_mf", "tightness_mf"), ("bound_pv", "tightness_pv")):
        t = [r[key] / r["true"] for r in nz]
        s[lab] = {"median": statistics.median(t), "p90": qs(t, 0.9), "max": max(t)}
    for key, lab in (("estimate", "qerror_estimate"), ("estimate_ext", "qerror_estimate_ext")):
        q = [qe(r, key) for r in nz]
        s[lab] = {"median": statistics.median(q), "p90": qs(q, 0.9), "max": max(q)}
    fam = collections.defaultdict(list)
    for r in rows:
        fam[f"{r['table']}: {r['family']}"].append(r)
    s["families"] = {f: {"n": len(v), "estimate_under": under(v, "estimate"), "estimate_ext_under": under(v, "estimate_ext"),
                         "mf_under": under(v, "bound_mf"), "pv_under": under(v, "bound_pv"),
                         "median_true": statistics.median(r["true"] for r in v)} for f, v in sorted(fam.items())}
    res = RESULTS / out
    res.mkdir(exist_ok=True)
    (res / f"{ds}_bound_rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    dump(f"{out}/{ds}_bounds_summary.json", s)
    return s


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=sorted(DS))
    ap.add_argument("--out", default="tpc")
    a = ap.parse_args()
    s = run(a.dataset, a.out)
    print(json.dumps({k: v for k, v in s.items() if k not in ("families", "extended_statistics")}, indent=1, default=str))
