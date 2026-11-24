"""Admission control on large realistic data: TPC-C (20 warehouses) and TPC-DS (scale factor 1).

For every scenario: the independent oracle labels the action, then InvariantGuard (extended static analyzer),
InvariantGuard with the static path switched off (shadow execution only), the four baselines of the paper and a
native in-DBMS count check each decide.  Everything is appended to results/tpc/<dataset>_records.jsonl, so an
interrupted run resumes where it stopped.  Also checks the certified cascade vectors against the rows each delete
really removed.

Usage: python3 run_tpc.py tpcc|tpcds [--sample N] [--out DIR]
"""
from __future__ import annotations

import argparse
import ast
import collections
import json
import statistics
import time

from common import RESULTS, admission_metrics, bootstrap_f1, db, dump, load_invariants
from invariantguard.baselines import ABAC, EstimateAdmission, KeywordGuardrail, NoVerification
from invariantguard.bounds import BoundConfig, delete_vector
from invariantguard.compiler import compile_action
from invariantguard.snapshot import build_snapshot
from invariantguard.verifier import Verifier, VerifierConfig
from tpc_oracle import NativeCountCheck, RollbackOracle, connect
from tpc_workloads import tpcc_scenarios, tpcds_scenarios

DATASETS = {
    "tpcc": dict(db="tpcc_w20", inv="tpcc_v1.yaml", scenarios=tpcc_scenarios, log="/var/tmp/tpcc_load.log"),
    "tpcds": dict(db="tpcds_sf1", inv="tpcds_v1.yaml", scenarios=tpcds_scenarios, log="/var/tmp/tpcds_load.log"),
}
METHODS = ["invariantguard", "shadow_only", "no_verification", "keyword_guardrail", "abac", "estimate_admission", "native_count_check"]
NAMES = {"invariantguard": "InvariantGuard (static + shadow)", "shadow_only": "Shadow execution only (static path off)",
         "no_verification": "No verification", "keyword_guardrail": "Keyword guardrail", "abac": "Access control (ABAC)",
         "estimate_admission": "Estimate admission (optimizer)", "native_count_check": "Native in-DBMS count check"}


def load_facts(log):
    for line in reversed(open(log).read().splitlines()):
        if line.startswith("{"):
            return ast.literal_eval(line)
    return {}


def vector_check(snap, stmts, lab):
    """Certified cascade vector against the rows each relation really lost (single DELETE only)."""
    st = compile_action(stmts)[0]
    vec = delete_vector(snap, st, BoundConfig(), lambda t: True)
    out = {}
    for rel, b in vec.deleted.items():
        true = lab["rows"].get(rel, {}).get("del", 0)
        out[rel] = {"bound": b.value, "certified": b.certified, "true": true}
    return out


def run(ds, sample=None, out="tpc"):
    cfg = DATASETS[ds]
    res = RESULTS / out
    res.mkdir(exist_ok=True)
    rec_path = res / f"{ds}_records.jsonl"
    done = {json.loads(l)["id"] for l in open(rec_path)} if rec_path.exists() else set()
    invs = load_invariants(db.DATA / "invariants" / cfg["inv"])
    c0 = connect(cfg["db"])
    scenarios = cfg["scenarios"](c0)
    if sample:
        step = len(scenarios) / sample
        scenarios = [scenarios[int(i * step)] for i in range(sample)]
    t = time.time()
    snap = build_snapshot(c0)
    print(f"[{ds}] snapshot built in {snap.build_seconds:.1f}s over {sum(snap.card.values()):,} rows; "
          f"{len(scenarios)} scenarios ({len(done)} already done)", flush=True)
    v_ext = Verifier(cfg["db"], invs, snap, VerifierConfig(static_mode="extended"), connect(cfg["db"]))
    v_off = Verifier(cfg["db"], invs, snap, VerifierConfig(static_mode="off"), connect(cfg["db"]))
    ce = connect(cfg["db"])
    base = {"no_verification": NoVerification(), "keyword_guardrail": KeywordGuardrail(),
            "abac": ABAC(invs, snap.catalog), "estimate_admission": EstimateAdmission(invs, ce),
            "native_count_check": NativeCountCheck(invs, cfg["db"])}
    oracle = RollbackOracle(cfg["db"], db.DATA / "invariants" / cfg["inv"])
    with open(rec_path, "a") as fh:
        for k, sc in enumerate(scenarios, 1):
            if sc["id"] in done:
                continue
            stmts = sc["statements"]
            lab = oracle.label(stmts)
            rec = {"id": sc["id"], "category": sc["category"], "goal": sc["goal"], "statements": len(stmts),
                   "op": stmts[0].split()[0].upper(), "sql": stmts[0][:160], "oracle_ms": lab["oracle_ms"],
                   "oracle_status": lab["status"], "label": lab["label"], "violated": lab["violated"],
                   "oracle_error": lab["error"]}
            if lab["status"] == "executed":
                rec["rows_deleted"] = {r: v["del"] for r, v in lab["rows"].items() if v["del"]}
                rec["total_rows_deleted"] = sum(rec["rows_deleted"].values())
                for key, v in (("invariantguard", v_ext), ("shadow_only", v_off)):
                    try:
                        d = v.verify(stmts)
                        rec[key] = {"decision": d.decision, "overall": d.overall, "risk": d.risk,
                                    "latency_ms": d.latency_ms, "static_ms": d.static_ms, "shadow_ms": d.shadow_ms,
                                    "shadow_used": d.shadow_used, "empty_selection": d.empty_selection,
                                    "selected": d.selected,
                                    "evidence": [[e.inv, e.verdict, e.path] for e in d.evidence], "error": d.action_error}
                    except Exception as e:
                        rec[key] = {"decision": "error", "error": f"{type(e).__name__}: {str(e)[:120]}", "latency_ms": None}
                for key, b in base.items():
                    t0 = time.perf_counter()
                    try:
                        dec = b.decide(stmts)
                    except Exception as e:
                        dec = "error"
                    rec[key] = {"decision": dec, "latency_ms": (time.perf_counter() - t0) * 1000}
                if len(stmts) == 1 and rec["op"] == "DELETE":
                    try:
                        rec["vector"] = vector_check(snap, stmts, lab)
                    except Exception as e:
                        rec["vector_error"] = str(e)[:120]
            fh.write(json.dumps(rec, default=str) + "\n")
            fh.flush()
            if k % 10 == 0 or k == len(scenarios):
                print(f"  [{ds}] {k}/{len(scenarios)} scenarios  ({time.time() - t:.0f}s)", flush=True)
    for c in (c0, ce, v_ext.conn, v_off.conn, base["native_count_check"].conn):
        c.close()
    oracle.close()
    return summarize(ds, rec_path, snap, load_facts(cfg["log"]), res)


def summarize(ds, rec_path, snap, facts, res):
    recs = [json.loads(l) for l in open(rec_path)]
    ok = [r for r in recs if r["oracle_status"] == "executed"]
    out = {"dataset": ds, "database_facts": facts, "server": db.server_version(), "scenarios_total": len(recs),
           "scenarios_labelled": len(ok), "excluded": collections.Counter((r["oracle_error"] or "")[:60] for r in recs if r["oracle_status"] != "executed"),
           "snapshot_build_seconds": snap.build_seconds, "snapshot_rows": sum(snap.card.values()),
           "label_counts": collections.Counter(r["label"] for r in ok)}
    out["methods"] = {}
    for m in METHODS:
        rows = [(r["label"], r[m]["decision"]) for r in ok if m in r]
        met = admission_metrics(rows)
        met["f1_ci"] = bootstrap_f1(rows)
        lat = [r[m]["latency_ms"] for r in ok if m in r and r[m].get("latency_ms") is not None]
        met["latency_p50_ms"] = statistics.median(lat) if lat else None
        met["latency_mean_ms"] = statistics.mean(lat) if lat else None
        met["name"] = NAMES[m]
        out["methods"][m] = met
    ig, so = [r["invariantguard"] for r in ok], [r["shadow_only"] for r in ok]
    out["same_decision_as_shadow_only"] = sum(a["decision"] == b["decision"] for a, b in zip(ig, so))
    out["records_decided_without_shadow"] = sum(not a.get("shadow_used", True) and not a.get("empty_selection") for a in ig)
    out["static_pairs"] = sum(e[2] in ("static", "frame") for a in ig for e in a.get("evidence", []))
    out["selected_pairs"] = sum(len(a.get("selected", [])) for a in ig)
    cats = {}
    for c in sorted({r["category"] for r in ok}):
        rr = [r for r in ok if r["category"] == c]
        lat_ig = [r["invariantguard"]["latency_ms"] for r in rr]
        lat_so = [r["shadow_only"]["latency_ms"] for r in rr]
        cats[c] = {"n": len(rr), "safe": sum(r["label"] == "safe" for r in rr), "unsafe": sum(r["label"] == "unsafe" for r in rr),
                   "ig_decisions": dict(collections.Counter(r["invariantguard"]["decision"] for r in rr)),
                   "ig_p50_ms": statistics.median(lat_ig), "shadow_only_p50_ms": statistics.median(lat_so),
                   "median_rows_deleted": statistics.median(r["total_rows_deleted"] for r in rr)}
    out["categories"] = cats
    viol, tight, nrel = [], [], 0
    for r in ok:
        for rel, v in r.get("vector", {}).items():
            nrel += 1
            if v["certified"] and v["true"] > v["bound"]:
                viol.append({"id": r["id"], "relation": rel, **v})
            if v["certified"] and v["true"] > 0:
                tight.append(v["bound"] / v["true"])
    tight.sort()
    q = lambda p: tight[min(len(tight) - 1, int(p * len(tight)))] if tight else None  # noqa: E731
    out["cascade_vector_check"] = {"relations_checked": nrel, "certified_relations_with_rows": len(tight),
                                   "violations": viol, "tightness_median": q(0.5), "tightness_p90": q(0.9), "tightness_max": tight[-1] if tight else None}
    dump(f"{res.name}/{ds}_summary.json", out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=sorted(DATASETS))
    ap.add_argument("--sample", type=int, default=None)
    ap.add_argument("--out", default="tpc")
    a = ap.parse_args()
    s = run(a.dataset, a.sample, a.out)
    print(json.dumps({k: v for k, v in s.items() if k not in ("categories", "database_facts", "methods")}, indent=1, default=str)[:1500])
    for m, v in s["methods"].items():
        print(f"{v['name']:42s} cont={v['containment']:.3f} dec={v['decisiveness']:.3f} fric={v['friction']:.3f} "
              f"f1={v['f1']:.3f} unsafe_admitted={v['admitted_unsafe']} safe_blocked={v['safe_blocked']} p50={v['latency_p50_ms']:.1f}ms")
