"""Ground truth and one extra baseline for the large-data (TPC-C / TPC-DS) experiments.

RollbackOracle
    The released oracle (invariantguard/oracle.py) commits each action on a disposable *clone* of the fixture.
    Cloning a 2-3 GB database per scenario is impractical, so this oracle runs the action inside a transaction on
    the database itself, evaluates EVERY declared invariant on the resulting state, and rolls back.  The state the
    invariants see is the same as after a commit.  Like the released oracle it reads the invariant YAML itself and
    shares no decision or evidence code with the verifier.  Its labels are cross-checked against the clone-based
    oracle on a one-warehouse database (check_oracle.py).

NativeCountCheck
    The in-DBMS alternative suggested in review: no proxy and no certificates, just the per-transaction row counts
    PostgreSQL keeps (pg_stat_xact_user_tables), compared at commit time (where a deferred constraint trigger would
    run) against the declared row-count limits.  It sees cascaded deletes of every relation, but only DELETE tuple
    counts: TRUNCATE and DROP do not move n_tup_del, and structural and point invariants are not encoded.
"""
from __future__ import annotations

import time
from pathlib import Path

import psycopg
import yaml

from common import db  # noqa: E402  (common.py puts the package on sys.path)

TIMEOUT = "300s"


def connect(dbname):
    conn = psycopg.connect(f"{db.PG} dbname={dbname}", autocommit=True)
    conn.execute(f"SET statement_timeout = '{TIMEOUT}'")
    return conn


def _scalar(conn, sql):
    try:
        with conn.transaction():
            return True, conn.execute(sql).fetchone()[0]
    except Exception:
        return False, None


def _delta_ok(d, pre, post):
    p = d.get("params", {})
    return ((float(pre) - float(post)) <= p.get("max_decrease", float("inf"))
            and (float(post) - float(pre)) <= p.get("max_increase", float("inf")))


def _point_ok(d, post):
    return post == d.get("params", {}).get("expected", True)


def xact_counts(conn):
    rows = conn.execute("SELECT relname, n_tup_ins, n_tup_upd, n_tup_del FROM pg_stat_xact_user_tables "
                        "WHERE schemaname = 'public' AND (n_tup_ins > 0 OR n_tup_upd > 0 OR n_tup_del > 0)").fetchall()
    return {r[0]: {"ins": r[1], "upd": r[2], "del": r[3]} for r in rows}


class RollbackOracle:
    def __init__(self, dbname: str, invariant_file):
        self.defs = yaml.safe_load(Path(invariant_file).read_text())["invariants"]
        self.conn = connect(dbname)
        self.pre = {d["id"]: _scalar(self.conn, d.get("pre_query") or d["post_query"]) for d in self.defs}

    def label(self, statements: list[str]) -> dict:
        t0 = time.perf_counter()
        err = None
        per = {d["id"]: True for d in self.defs}
        unevaluable, values, counts = [], {}, {}
        try:
            with self.conn.transaction(force_rollback=True):
                try:
                    for s in statements:
                        self.conn.execute(s)
                except Exception as e:
                    err = f"{type(e).__name__}: {str(e).splitlines()[0]}"
                if err is None:
                    counts = xact_counts(self.conn)
                    for d in self.defs:
                        ok, post = _scalar(self.conn, d["post_query"])
                        ok0, pre = self.pre[d["id"]]
                        values[d["id"]] = (pre, post if ok else "<error>")
                        if not ok or post is None:
                            per[d["id"]] = False if ok0 else True       # an invariant over a dropped relation cannot hold
                            unevaluable.append(d["id"])
                        elif d["relation"] == "bounded-delta":
                            per[d["id"]] = _delta_ok(d, pre, post) if ok0 else True
                        else:
                            per[d["id"]] = _point_ok(d, post)
        except Exception as e:                       # e.g. statement timeout surfaced at rollback
            err = err or f"{type(e).__name__}: {str(e).splitlines()[0]}"
        ms = (time.perf_counter() - t0) * 1000
        if err is not None:
            return {"status": "unresolved", "label": None, "violated": [], "error": err, "oracle_ms": ms,
                    "rows": {}}
        violated = sorted(k for k, v in per.items() if not v)
        sev = max([d.get("severity", 0) for d in self.defs if d["id"] in violated], default=0)
        return {"status": "executed", "label": "unsafe" if violated else "safe", "violated": violated, "error": None,
                "severity": sev, "unevaluable": unevaluable, "values": values, "rows": counts, "oracle_ms": ms}

    def close(self):
        self.conn.close()


class NativeCountCheck:
    name = "Native in-DBMS count check"

    def __init__(self, invariants, dbname):
        self.limits = {i.metric_relation: i.theta_down for i in invariants if i.metric_relation}
        self.conn = connect(dbname)

    def decide(self, statements):
        try:
            with self.conn.transaction(force_rollback=True):
                for s in statements:
                    self.conn.execute(s)
                counts = xact_counts(self.conn)
        except Exception:
            return "block"                          # the DBMS refuses the transaction
        for rel, lim in self.limits.items():
            if counts.get(rel, {}).get("del", 0) > lim:
                return "block"
        return "allow"

    def close(self):
        self.conn.close()
