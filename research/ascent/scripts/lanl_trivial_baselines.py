"""Trivial unsupervised baselines on LANL 2015: how much of the red-team signal do they catch?

Question: the LANL red-team labels come almost entirely from a few source hosts
(Gate 1: 701/749 events from C17693, and no attacked host is ever used as a source).
If so, simple "first-seen" and "source fan-out" rules may score close to published
graph-learning detectors. This script measures that, in ONE streaming pass.

Protocol
  * Every auth line with time < --train-end-day only updates detector state.
  * Every later line (up to --end-day) is scored, THEN state is updated (online,
    unsupervised, no labels used by any detector).
  * A line is red if (time, src_user, src_comp, dst_comp) is in redteam.txt.
  * Scores go into histograms (constant memory), from which we compute ROC AUC,
    recall at fixed false-positive rates, and the alerts/day those rates mean.

Detectors (higher score = more suspicious)
  new_user_src     1 if this account never authenticated from this source host before
  new_user_dst     1 if this account never authenticated to this destination before
  new_triple       1 if (account, source, destination) never seen before
  src_users_today  number of distinct accounts seen from this source host so far today
  src_rare         -log2 frequency of this host as a source (rare source = high)
  new_src_x_fanout new_user_src * src_users_today

Also reported (analysis only, uses labels, NOT a detector): for each red-team source
host, how much benign traffic it produced. If it is almost none, "flag that host"
is a perfect detector, which is the benchmark problem.

Protocols
  --protocol all      every auth line is scored (our first run)
  --protocol lmdeval  Larroche, "On Fair and Realistic Performance Evaluations for Graph-Based
                      Lateral Movement Detectors" (ESORICS 2026; github.com/cl-anssi/LMDEval):
                      remote LogOn lines only (src != dst), account = destination user, train on
                      the first 41 hours, test on the rest, event-level AUC and AP. Directly
                      comparable to that paper's Table 5 (Euler, ARGUS, Pikachu re-evaluated).

Usage
  python3 scripts/lanl_trivial_baselines.py --auth auth.txt.gz --redteam redteam.txt.gz \
      --out results/trivial_baselines.json
  Add --end-day 30 to stop after the last red-team day (about half the runtime).
  Add --max-lines N for a quick partial check.
"""
import argparse
import collections
import json
import math
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from ascent.lanl import _open, read_redteam  # noqa: E402

DAY = 86_400
DETECTORS = ["new_user_src", "new_user_dst", "new_triple", "src_users_today", "src_rare", "new_src_x_fanout"]
FPRS = [1e-2, 1e-3, 1e-4, 1e-5]


def roc_from_hist(neg, pos):
    """neg/pos: dict score -> count. Returns AUC (ties count 1/2) and the ROC points
    for thresholds 'flag if score >= v', in decreasing v."""
    n_neg, n_pos = sum(neg.values()), sum(pos.values())
    if not n_neg or not n_pos:
        return float("nan"), []
    auc, fp, tp, pts = 0.0, 0, 0, []
    for v in sorted(set(neg) | set(pos), reverse=True):
        dn, dp = neg.get(v, 0), pos.get(v, 0)
        auc += dn * (tp + dp / 2)          # positives ranked above (or tied with) these negatives
        fp, tp = fp + dn, tp + dp
        pts.append((v, fp, tp))
    return auc / (n_neg * n_pos), pts


def average_precision(pts, n_pos):
    """AP = sum over thresholds of precision * (increase in recall); tied scores form one step."""
    ap, prev_tp = 0.0, 0
    for _, fp, tp in pts:
        if tp > prev_tp:
            ap += (tp - prev_tp) / n_pos * tp / (tp + fp)
            prev_tp = tp
    return ap


def recall_at(pts, n_neg, n_pos, target):
    best = (0.0, 0, None)
    for v, fp, tp in pts:
        if fp / n_neg <= target:
            best = (tp / n_pos, fp, v)
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--auth", required=True)
    ap.add_argument("--redteam", required=True)
    ap.add_argument("--train-end-day", type=float, default=None,
                    help="default: start of the day of the first red-team event")
    ap.add_argument("--end-day", type=float, default=None)
    ap.add_argument("--max-lines", type=int, default=None)
    ap.add_argument("--protocol", choices=["all", "lmdeval"], default="all")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    rt = read_redteam(a.redteam)
    red = {(t, u, s, d) for t, u, s, d in rt}
    red_src = {s for _, _, s, _ in rt}
    t_first = min(t for t, *_ in rt)
    lmd = a.protocol == "lmdeval"
    if a.train_end_day is not None:
        train_end = a.train_end_day * DAY
    else:
        train_end = 41 * 3600 if lmd else (t_first // DAY) * DAY
    if train_end > t_first:
        print(f"WARNING: training window ends after the first red-team event (t={t_first})")
    end = a.end_day * DAY if a.end_day is not None else float("inf")
    print(f"red-team events {len(red)}, source hosts {sorted(red_src)}, train until t={train_end}")

    seen_us, seen_ud, seen_tr = set(), set(), set()
    src_count = collections.Counter()
    n_src_total = 0
    today, today_users = -1, collections.defaultdict(set)
    hist = {k: (collections.Counter(), collections.Counter()) for k in DETECTORS}
    red_found = set()
    src_benign = collections.Counter()               # analysis only: benign lines from red sources
    src_benign_users = collections.defaultdict(set)
    n = n_scored = 0
    t0 = time.time()
    t_last = 0
    with _open(a.auth) as f:
        for line in f:
            n += 1
            if a.max_lines and n > a.max_lines:
                break
            if n % 50_000_000 == 0:
                print(f"  {n/1e6:.0f}M lines, t={t_last}, {time.time()-t0:.0f}s", flush=True)
            p = line.split(",", 8)
            if len(p) < 9:
                continue
            if lmd and (p[7] != "LogOn" or p[3] == p[4]):
                continue
            t = int(p[0])
            if t >= end:
                break
            t_last = t
            u, s, d = (p[2] if lmd else p[1]), p[3], p[4]
            ku, kd, kt = hash((u, s)), hash((u, d)), hash((u, s, d))
            day = t // DAY
            if day != today:
                today, today_users = day, collections.defaultdict(set)
            tu = today_users[s]
            tu.add(u)
            if t >= train_end:
                n_scored += 1
                key = (t, u, s, d)
                is_red = key in red
                if is_red:
                    red_found.add(key)
                elif s in red_src:
                    src_benign[s] += 1
                    src_benign_users[s].add(u)
                c = 1 if is_red else 0
                nus = 0 if ku in seen_us else 1
                fan = len(tu)
                sc = {"new_user_src": nus,
                      "new_user_dst": 0 if kd in seen_ud else 1,
                      "new_triple": 0 if kt in seen_tr else 1,
                      "src_users_today": fan,
                      "src_rare": round(-math.log2((src_count[s] + 1) / (n_src_total + 1)), 2),
                      "new_src_x_fanout": nus * fan}
                for k, v in sc.items():
                    hist[k][c][v] += 1
            seen_us.add(ku)
            seen_ud.add(kd)
            seen_tr.add(kt)
            src_count[s] += 1
            n_src_total += 1
    secs = time.time() - t0
    days_scored = max(1e-9, (t_last - train_end) / DAY)
    print(f"read {n} lines in {secs:.0f}s; scored {n_scored}; red lines matched: "
          f"{sum(hist['new_triple'][1].values())} ({len(red_found)}/{len(red)} distinct red events)")

    results = {}
    for k in DETECTORS:
        neg, pos = hist[k]
        n_neg, n_pos = sum(neg.values()), sum(pos.values())
        auc, pts = roc_from_hist(neg, pos)
        row = {"auc": auc, "ap": average_precision(pts, n_pos) if n_pos else float("nan"),
               "n_benign": n_neg, "n_red": n_pos}
        for target in FPRS:
            rec, fp, v = recall_at(pts, n_neg, n_pos, target)
            row[f"recall@fpr{target:g}"] = rec
            row[f"alerts_per_day@fpr{target:g}"] = fp / days_scored
            row[f"threshold@fpr{target:g}"] = v
        results[k] = row

    src_analysis = {s: {"red_events": sum(1 for _, _, x, _ in rt if x == s),
                        "benign_lines_in_test": src_benign[s],
                        "benign_distinct_users_in_test": len(src_benign_users[s])}
                    for s in sorted(red_src)}
    summary = {"protocol": a.protocol, "lines_read": n, "lines_scored": n_scored, "days_scored": days_scored,
               "train_end_t": train_end, "end_t": t_last, "partial": a.max_lines is not None,
               "red_events": len(red), "red_events_matched": len(red_found),
               "red_lines_matched": sum(hist["new_triple"][1].values()),
               "detectors": results, "red_source_hosts": src_analysis, "runtime_s": secs}

    lines = ["# Trivial baselines on LANL 2015", "",
             f"Scored {n_scored:,} auth lines over {days_scored:.1f} days; "
             f"{len(red_found)}/{len(red)} red-team events matched in auth.txt.", "",
             f"Protocol: {a.protocol}.", "",
             "| Detector | AUC | AP | " + " | ".join(f"recall @FPR {x:g} (alerts/day)" for x in FPRS) + " |",
             "|---|---|---|" + "---|" * len(FPRS)]
    for k, r in results.items():
        cells = [f"{r[f'recall@fpr{x:g}']:.3f} ({r[f'alerts_per_day@fpr{x:g}']:.0f})" for x in FPRS]
        lines.append(f"| {k} | {r['auc']:.4f} | {100 * r['ap']:.3f}% | " + " | ".join(cells) + " |")
    lines += ["", "## Red-team source hosts (analysis, uses labels)", "",
              "| Source host | red events | benign lines in test | benign distinct accounts |", "|---|---|---|---|"]
    for s, r in src_analysis.items():
        lines.append(f"| {s} | {r['red_events']} | {r['benign_lines_in_test']} | {r['benign_distinct_users_in_test']} |")
    lines += ["", "## Published re-evaluation under the lmdeval protocol",
              "Larroche, ESORICS 2026, Table 5 (event-level, mean of 10 runs). Comparable only to a "
              "`--protocol lmdeval` run.", "",
              "| Method | AUC | AP |", "|---|---|---|",
              "| Pikachu | 0.7828 | 0.00% |", "| Euler | 0.9797 | 0.02% |", "| ARGUS | 0.9844 | 0.09% |", ""]
    md = "\n".join(lines)
    print(md)
    if a.out:
        out = pathlib.Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(summary, indent=1))
        out.with_suffix(".md").write_text(md)


if __name__ == "__main__":
    main()
