"""Cross-check: the rollback oracle used on the large databases against the released clone-based oracle
(invariantguard/oracle.py, commit on a disposable clone), on one-warehouse TPC-C where cloning is cheap.
Both read the same invariant YAML; the labels, the violated-invariant sets and the DBMS-rejected cases must agree.

Usage: python3 check_oracle.py
"""
from __future__ import annotations

import json

from common import RESULTS, db, dump
from invariantguard.oracle import oracle_label
from tpc_oracle import RollbackOracle, connect
from tpc_workloads import tpcc_scenarios

DB, TPL = "tpcc_w1", "tpcc_w1_template"
INV = db.DATA / "invariants" / "tpcc_v1.yaml"


def main():
    db.drop_db(TPL)
    with db.connect() as c:
        c.execute(f'CREATE DATABASE "{TPL}" TEMPLATE "{DB}"')
    c = connect(DB)
    scenarios = tpcc_scenarios(c)
    c.close()
    ro = RollbackOracle(DB, INV)
    rows, agree_label, agree_set, agree_status = [], 0, 0, 0
    for s in scenarios:
        a = ro.label(s["statements"])
        b = oracle_label(TPL, INV, s["statements"], mode="final")
        same_status = (a["status"] == b["status"])
        same_label = same_status and a["label"] == b["label"]
        same_set = same_status and sorted(a["violated"]) == sorted(b["violated"])
        agree_status += same_status
        agree_label += same_label
        agree_set += same_set
        rows.append({"id": s["id"], "category": s["category"], "rollback": [a["status"], a["label"], a["violated"]],
                     "clone": [b["status"], b["label"], b["violated"]], "same_label": same_label, "same_violated_set": same_set})
    ro.close()
    out = {"scenarios": len(rows), "same_status": agree_status, "same_label": agree_label, "same_violated_set": agree_set,
           "disagreements": [r for r in rows if not r["same_violated_set"]]}
    dump("tpc/oracle_crosscheck.json", out)
    print(json.dumps({k: v for k, v in out.items() if k != "disagreements"}), "disagreements:", len(out["disagreements"]))
    for r in out["disagreements"][:10]:
        print(r)
    db.drop_db(TPL)


if __name__ == "__main__":
    (RESULTS / "tpc").mkdir(exist_ok=True)
    main()
