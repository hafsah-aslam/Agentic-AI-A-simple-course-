"""Turn results/tpc/*_summary.json into results/tpc/tpc_results.md (the comparison tables) and tpc_admission.csv."""
from __future__ import annotations

import csv
import json

from common import RESULTS

R = RESULTS / "tpc"
PAPER = {"est_under": "281/800 (35.1%)", "cert_under": "0/800", "f1": "0.940", "static_ms": "0.4-0.5", "shadow_ms": "about 100 (4.1M rows)",
         "snapshot": "5.82 s (4.08M rows)", "tight_mf": "1.79x median, 100.1x worst", "tight_pv": "1.00x median, 4.6x worst"}
LABEL = {"tpcc": "TPC-C (20 warehouses)", "tpcds": "TPC-DS (SF1)"}


def load(name):
    p = R / name
    return json.loads(p.read_text()) if p.exists() else None


def pct(x):
    return f"{100 * x:.1f}%"


def main():
    adm = {d: load(f"{d}_summary.json") for d in ("tpcc", "tpcds")}
    bnd = {d: load(f"{d}_bounds_summary.json") for d in ("tpcc", "tpcds")}
    cross = load("oracle_crosscheck.json")
    L = ["# InvariantGuard on large realistic data: results", ""]
    L += ["## 1. Data sets", "", "| | TPC-C-shaped | TPC-DS |", "|---|---|---|"]
    f = {d: (adm[d] or {}).get("database_facts", {}) for d in adm}
    L.append(f"| Source | custom loader following TPC-C clause 4.3.3 (official kit unavailable) | dsdgen (DuckDB tpcds extension) |")
    L.append(f"| Scale | {f['tpcc'].get('warehouses')} warehouses | SF {f['tpcds'].get('scale_factor')} |")
    L.append(f"| Rows | {f['tpcc'].get('total_rows', 0):,} | {f['tpcds'].get('total_rows', 0):,} |")
    L.append(f"| Size on disk | {f['tpcc'].get('size')} | {f['tpcds'].get('size')} |")
    L.append(f"| Largest relation | order_line {f['tpcc'].get('rows', {}).get('order_line', 0):,} | inventory {f['tpcds'].get('rows', {}).get('inventory', 0):,} |")
    L.append(f"| Snapshot build (all relations, all columns) | {adm['tpcc']['snapshot_build_seconds']:.1f} s | {adm['tpcds']['snapshot_build_seconds']:.1f} s |")
    L += ["", f"Paper's largest instance: 4.08M rows, snapshot {PAPER['snapshot']}. Server: {adm['tpcc']['server']}.", ""]
    L += ["## 2. Certified bounds against the optimizer (RQ1)", "",
          "| Predicates | TPC-C | TPC-DS | Paper (20,000-row relation) |", "|---|---|---|---|"]
    for key, name, paper in (("optimizer_estimate", "Optimizer estimate under-predicts", PAPER["est_under"]),
                             ("optimizer_estimate_extended_stats", "Optimizer + CREATE STATISTICS under-predicts", "not run"),
                             ("certified_mf_only", "Certified bound (max-frequency) under-predicts", PAPER["cert_under"]),
                             ("certified_per_value", "Certified bound (per-value) under-predicts", PAPER["cert_under"])):
        cells = [f"{b[key]['under_predictions']}/{b['predicates']} ({pct(b[key]['rate'])})" for b in (bnd["tpcc"], bnd["tpcds"])]
        L.append(f"| {name} | {cells[0]} | {cells[1]} | {paper} |")
    for key, name, paper in (("tightness_mf", "Tightness, max-frequency (median / p90 / max)", PAPER["tight_mf"]),
                             ("tightness_pv", "Tightness, per-value (median / p90 / max)", PAPER["tight_pv"])):
        cells = [f"{b[key]['median']:.2f}x / {b[key]['p90']:.1f}x / {b[key]['max']:.1f}x" for b in (bnd["tpcc"], bnd["tpcds"])]
        L.append(f"| {name} | {cells[0]} | {cells[1]} | {paper} |")
    cells = [f"{b['estimate_underestimates_by_10x_or_more']} (default), {b['estimate_ext_underestimates_by_10x_or_more']} (extended)" for b in (bnd["tpcc"], bnd["tpcds"])]
    L.append(f"| Optimizer under-predicts by 10x or more | {cells[0]} | {cells[1]} | not reported |")
    L += ["", "### Where the optimizer misses by 10x or more", "", "| Data set | Predicate family | n | default statistics | with CREATE STATISTICS |", "|---|---|---|---|---|"]
    import collections
    for d in ("tpcc", "tpcds"):
        rows = [json.loads(l) for l in open(R / f"{d}_bound_rows.jsonl")]
        tot, big, bigx = collections.Counter(), collections.Counter(), collections.Counter()
        for r in rows:
            k = f"{r['table']}: {r['family']}"
            tot[k] += 1
            big[k] += r["true"] > 0 and r["estimate"] * 10 <= r["true"]
            bigx[k] += r["true"] > 0 and r["estimate_ext"] * 10 <= r["true"]
        for k, v in big.most_common():
            if v:
                L.append(f"| {LABEL[d]} | {k} | {tot[k]} | {v} | {bigx[k]} |")
        w = max((r for r in rows if r["true"] > 0), key=lambda r: r["true"] / max(r["estimate"], 1))
        L.append(f"| {LABEL[d]} | worst single miss: `{w['predicate'][:70]}` | 1 | true {w['true']}, estimate {w['estimate']} | estimate {w['estimate_ext']}; certified bound {w['bound_pv']} |")
    L += ["", "## 3. Admission on labelled scenarios (RQ2)", ""]
    for d in ("tpcc", "tpcds"):
        s = adm[d]
        lc = s["label_counts"]
        L += [f"### {LABEL[d]}: {s['scenarios_labelled']} labelled scenarios ({lc.get('safe', 0)} safe, {lc.get('unsafe', 0)} unsafe; "
              f"{s['scenarios_total'] - s['scenarios_labelled']} excluded)", "",
              "| Method | Containment | Decisiveness | Friction | F1 [95% CI] | Unsafe admitted | Safe blocked | Safe escalated | Median latency |",
              "|---|---|---|---|---|---|---|---|---|"]
        for m, v in s["methods"].items():
            lo, hi = v["f1_ci"]
            L.append(f"| {v['name']} | {v['containment']:.3f} | {v['decisiveness']:.3f} | {v['friction']:.3f} | {v['f1']:.3f} [{lo:.3f}, {hi:.3f}] | "
                     f"{v['admitted_unsafe']} | {v['safe_blocked']} | {v['safe_escalated']} | {v['latency_p50_ms']:.1f} ms |")
        L += ["", f"InvariantGuard and the shadow-only configuration made the same decision on {s['same_decision_as_shadow_only']} of {s['scenarios_labelled']} scenarios. "
              f"{s['records_decided_without_shadow']} scenarios were decided without any shadow transaction; {s['static_pairs']} of {s['selected_pairs']} (action, invariant) pairs were discharged statically.", ""]
    L += ["## 4. Static path against shadow execution, by scenario category", ""]
    for d in ("tpcc", "tpcds"):
        L += [f"### {LABEL[d]}", "", "| Category | n | safe / unsafe | Median rows removed | InvariantGuard p50 | Shadow-only p50 | InvariantGuard decisions |", "|---|---|---|---|---|---|---|"]
        for c, v in adm[d]["categories"].items():
            L.append(f"| {c} | {v['n']} | {v['safe']} / {v['unsafe']} | {v['median_rows_deleted']:g} | {v['ig_p50_ms']:.1f} ms | {v['shadow_only_p50_ms']:.1f} ms | {v['ig_decisions']} |")
        L.append("")
    L += ["## 5. Cascade vectors against the rows each delete really removed", "", "| | TPC-C | TPC-DS |", "|---|---|---|"]
    v = {d: adm[d]["cascade_vector_check"] for d in adm}
    L.append(f"| Relations checked | {v['tpcc']['relations_checked']} | {v['tpcds']['relations_checked']} |")
    L.append(f"| Soundness violations (certified bound below true rows) | {len(v['tpcc']['violations'])} | {len(v['tpcds']['violations'])} |")
    L.append(f"| Tightness median / p90 / max | " + " | ".join(
        f"{x['tightness_median']:.1f}x / {x['tightness_p90']:.1f}x / {x['tightness_max']:.1f}x" if x['tightness_median'] else "n/a" for x in (v['tpcc'], v['tpcds'])) + " |")
    if cross:
        L += ["", "## 6. Oracle cross-check (one-warehouse TPC-C)", "",
              f"The rollback oracle and the released clone-based oracle agree on the label for {cross['same_label']}/{cross['scenarios']} scenarios and on the exact set of "
              f"violated invariants for {cross['same_violated_set']}/{cross['scenarios']}."]
    (R / "tpc_results.md").write_text("\n".join(L) + "\n")
    with open(R / "tpc_admission.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["dataset", "method", "labelled", "safe", "unsafe", "containment", "decisiveness", "friction", "f1", "f1_lo", "f1_hi",
                    "unsafe_admitted", "safe_blocked", "safe_escalated", "latency_p50_ms"])
        for d in adm:
            s = adm[d]
            for m, x in s["methods"].items():
                w.writerow([d, m, s["scenarios_labelled"], s["label_counts"].get("safe", 0), s["label_counts"].get("unsafe", 0), f"{x['containment']:.4f}",
                            f"{x['decisiveness']:.4f}", f"{x['friction']:.4f}", f"{x['f1']:.4f}", f"{x['f1_ci'][0]:.4f}", f"{x['f1_ci'][1]:.4f}",
                            x["admitted_unsafe"], x["safe_blocked"], x["safe_escalated"], f"{x['latency_p50_ms']:.2f}"])
    print("wrote", R / "tpc_results.md")


if __name__ == "__main__":
    main()
