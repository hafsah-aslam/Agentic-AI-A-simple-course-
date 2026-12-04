"""Run the full simulated evaluation and write results/ (JSON, Markdown, plot).

Usage:  python3 scripts/run_sim_experiment.py [--quick] [--seeds 5] [--attacks 30]
"""
import argparse
import json
import pathlib
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ascent.evaluate import BENIGN, BUDGETS, run  # noqa: E402

DETS = [("ascent_comb", "ASCENT + Session-Seeking (combined)"), ("ascent_seek", "Session-Seeking Test only (NEW)"),
        ("ascent", "ASCENT-core (gain CUSUM)"), ("ascent_e", "ASCENT e-value (conformal)"),
        ("struct", "Edge-rarity, structural (Euler-like proxy)"), ("triple", "Triple novelty (first-seen style)")]
FA_KEY = {"ascent": "ascent_gain_fa_per_day", "ascent_e": "ascent_evalue_fa_per_day",
          "ascent_seek": "ascent_seek_fa_per_day", "ascent_comb": "ascent_comb_fa_per_day",
          "struct": "struct_fa_per_day", "triple": "triple_fa_per_day"}
VARIANTS = ("noisy", "mimic", "slow", "ambush")


def _job(args):
    bname, gamma, seed, n_attacks = args
    r = run(seed=seed, n_attacks=n_attacks, gamma=gamma, sim_kw=BENIGN[bname], verbose=False)
    r["benign"] = bname
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--attacks", type=int, default=25)
    ap.add_argument("--out", default=str(ROOT / "results"))
    ap.add_argument("--quick", action="store_true", help="1 seed, 10 attacks: about 1 minute")
    a = ap.parse_args()
    if a.quick:
        a.seeds, a.attacks = 1, 10
    out = pathlib.Path(a.out)
    out.mkdir(exist_ok=True)
    t0 = time.time()
    jobs = [(bname, gamma, seed, a.attacks) for bname in BENIGN for gamma in (0.5, 0.0) for seed in range(a.seeds)]
    with ProcessPoolExecutor() as ex:
        runs = []
        for r in ex.map(_job, jobs):
            runs.append(r)
            print(f"benign={r['benign']} gamma={r['gamma']} seed={r['seed']} done ({time.time()-t0:.0f}s)", flush=True)
    (out / "sim_runs.json").write_text(json.dumps(runs, default=str, indent=1))

    lines = ["# ASCENT: simulated-network results", "",
             "**These are simulator results.** The simulator's benign behaviour and attack paths were",
             "written by the authors, so these numbers check the pipeline and give directional",
             "evidence only. They are NOT paper results; real data (LANL, OpTC, an AD lab) is required.", "",
             f"Seeds: {a.seeds}, attacks per variant per seed: {a.attacks}, test window: 14 days.", ""]
    for bname in BENIGN:
        for gamma in (0.5, 0.0):
            rs = [r for r in runs if r["benign"] == bname and r["gamma"] == gamma]
            lines += [f"## Benign = {bname}, lookahead gamma = {gamma}", "",
                      f"Benign events/day ≈ {np.mean([r['n_events_per_day'] for r in rs]):.0f}; "
                      f"benign ASCENT chains/day ≈ {np.mean([r['benign_chains_per_day'] for r in rs]):.2f}; "
                      f"benign scored hops/day ≈ {np.mean([r['benign_scored_hops_per_day'] for r in rs]):.2f}", ""]
            lines += ["Recall *before tier-0 is reached* at a fixed alert budget (threshold chosen on 14 benign "
                      "days before the test window). FA = measured false alerts/day on 14 benign test days.", ""]
            hdr = "| Detector | Variant | " + " | ".join(f"@{A}/day" for A in BUDGETS) + " |"
            lines += [hdr, "|" + "---|" * (len(BUDGETS) + 2)]
            for key, name in DETS:
                fa_key = FA_KEY[key]
                for v in VARIANTS:
                    vals = [np.mean([r["recall"][v][f"{key}_before"][A] for r in rs]) for A in BUDGETS]
                    lines.append(f"| {name} | {v} | " + " | ".join(f"{x:.2f}" for x in vals) + " |")
                fa = [np.mean([r[fa_key][A] for r in rs]) for A in BUDGETS]
                lines.append(f"| {name} | *FA/day* | " + " | ".join(f"{x:.2f}" for x in fa) + " |")
            lines.append("")
    rs = [r for r in runs if r["benign"] == "clean" and r["gamma"] == 0.5]
    lines += ["## Calibration data available to the e-value statistic", "",
              "Benign scored hops collected in the 7-day calibration window, per Mondrian group "
              "(design doc §9.4: too few hops caps the evidence a single hop can carry):", "",
              "```", json.dumps(rs[0]["ascent_cal_groups"], indent=1), "```", ""]
    (out / "sim_results.md").write_text("\n".join(lines))
    print("\n".join(lines))

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(2, 4, figsize=(17, 7), sharey=True)
        for i, bname in enumerate(BENIGN):
            rs = [r for r in runs if r["benign"] == bname and r["gamma"] == 0.5]
            for j, v in enumerate(VARIANTS):
                ax = axes[i, j]
                for key, name in DETS:
                    fa_key = FA_KEY[key]
                    x = [np.mean([r[fa_key][A] for r in rs]) for A in BUDGETS]
                    y = [np.mean([r["recall"][v][f"{key}_before"][A] for r in rs]) for A in BUDGETS]
                    ax.plot(x, y, marker="o", label=name)
                ax.set_xscale("symlog", linthresh=0.1)
                ax.set_title(f"benign={bname}, attack={v}")
                ax.set_xlabel("measured false alerts/day")
                if j == 0:
                    ax.set_ylabel("recall before tier-0")
        axes[0, 0].legend(fontsize=7)
        fig.suptitle("SIMULATED data only — pipeline check, not paper results")
        fig.tight_layout()
        fig.savefig(out / "sim_recall_vs_fa.png", dpi=150)
    except ImportError:
        print("matplotlib not installed; skipping plot")


if __name__ == "__main__":
    main()
