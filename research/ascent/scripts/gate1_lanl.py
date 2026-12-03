"""Gate 1 (design doc §17.1), check (a), on the real LANL 2015 data.

Questions answered:
  1. How are red-team events distributed over the 58 days? (fixes the train/test split)
  2. For each red-team event (t, user, src, dst): was `user`'s credential exposed
     on `src` earlier (an Interactive/RemoteInteractive/CachedInteractive/Unlock/
     Service/Batch LogOn of that user at that host), i.e. is there harvest structure?
  3. Was `src` itself reached by an earlier red-team event (chain structure)?
Pass criterion from the design doc: >= 50% of red-team credential uses have a
prior exposure on a host the red team reached before.

Usage:
  python3 scripts/gate1_lanl.py --auth auth.txt.gz --redteam redteam.txt.gz [--max-lines N]
Streaming over the full ~1B-line auth file in pure Python takes on the order of
an hour; use --max-lines for a quick partial check.
"""
import argparse
import collections
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from ascent.lanl import SESSION_NAMES, iter_auth, read_redteam, user_name  # noqa: E402

# Logon types that leave reusable credential material on the destination host:
# interactive-style sessions plus stored service/batch secrets (LSA secrets).
EXPOSING = SESSION_NAMES | {"Service", "Batch"}

DAY = 86_400


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--auth", required=True)
    ap.add_argument("--redteam", required=True)
    ap.add_argument("--max-lines", type=int, default=None)
    ap.add_argument("--hold-days", type=float, default=30.0)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    rt = sorted(read_redteam(a.redteam))
    users = {user_name(u) for _, u, _, _ in rt}
    per_day = collections.Counter(t // DAY for t, *_ in rt)
    print(f"red-team events: {len(rt)}, users: {len(users)}, "
          f"src hosts: {len({s for *_, s, _ in rt})}, dst hosts: {len({d for *_, d in rt})}")
    print("red-team events per day:", dict(sorted(per_day.items())))

    # exposures of red-team users only (keeps memory small): (user, host) -> sorted times
    expo = collections.defaultdict(list)
    t0, n = time.time(), 0
    for r in iter_auth(a.auth, a.max_lines):
        n += 1
        if n % 50_000_000 == 0:
            print(f"  {n/1e6:.0f}M lines, {time.time()-t0:.0f}s", flush=True)
        if r.orient != "LogOn" or not r.success or r.logon_type not in EXPOSING:
            continue
        u = user_name(r.dst_user if r.dst_user != "?" else r.src_user)
        if u in users:
            expo[(u, r.dst)].append(r.t)
    print(f"read {n} auth lines in {time.time()-t0:.0f}s; red-team-user exposures on {len(expo)} (user,host) pairs")

    hold = a.hold_days * DAY
    reached = {}                    # host -> first time the red team reached it
    rows = []
    for t, u, s, d in rt:
        u = user_name(u)
        prior = [x for x in expo.get((u, s), []) if t - hold <= x <= t]
        src_reached = s in reached and reached[s] <= t
        rows.append({"t": t, "user": u, "src": s, "dst": d,
                     "exposed_on_src": bool(prior), "src_reached_before": src_reached,
                     "harvest_link": bool(prior) and src_reached})
        reached.setdefault(d, t)
    k = len(rows)
    summary = {
        "n_redteam": k,
        "frac_exposed_on_src": sum(r["exposed_on_src"] for r in rows) / k,
        "frac_src_reached_before": sum(r["src_reached_before"] for r in rows) / k,
        "frac_harvest_link": sum(r["harvest_link"] for r in rows) / k,
        # the first use from each initial foothold can never have a "reached before" source
        "frac_harvest_link_excl_footholds": (
            sum(r["harvest_link"] for r in rows if r["src_reached_before"] or r["exposed_on_src"])
            / max(1, sum(1 for r in rows if r["src_reached_before"] or r["exposed_on_src"]))),
        "per_day": {int(d): c for d, c in sorted(per_day.items())},
        "lines_read": n,
        "partial": a.max_lines is not None,
    }
    summary["gate1a_pass"] = summary["frac_harvest_link"] >= 0.5
    print(json.dumps(summary, indent=1))
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps({"summary": summary, "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
