"""End-to-end evaluation at a fixed alert budget (alerts/day), simulator data.

Timeline (days): 0-9 fit owner/home models and baseline counts;
10-16 collect benign calibration hops for ASCENT; 17-30 choose thresholds for
each alert budget; 31-44 test (14 days). No test data is used for any choice.
"""
from __future__ import annotations

import copy
import heapq
from collections import defaultdict

import numpy as np

from .attacks import make_attack
from .detect import AscentCore, EdgeRarity
from .sim import DAY, build_env, gen_benign

FIT, CAL, THR, TEST = (0, 10), (10, 17), (17, 31), (31, 45)
BUDGETS = [0.1, 0.25, 0.5, 1, 2, 5]
BENIGN = {
    "clean": {},
    "noisy": dict(p2p_rate=0.3, hd_esu=0.10, sa_hygiene=0.4, sa_hyg_esu=0.5, sa_roam=0.3),
}


def window(evs, a, b):
    return [e for e in evs if a * DAY <= e.t < b * DAY]


def merge(*lists):
    return list(heapq.merge(*[sorted(x, key=lambda e: e.t) for x in lists], key=lambda e: e.t))


STATS = {"gain": -3, "evalue": -4, "seek": -2, "comb": -1}   # index in a hop record
KEY = {"gain": "ascent", "evalue": "ascent_e", "seek": "ascent_seek", "comb": "ascent_comb"}


def first_cross(hops, lam, idx=-1, t0=-1.0):
    for h in hops:
        if h[0] >= t0 and h[idx] >= lam:
            return h[0]
    return None


def chain_max(K, idx, t0):
    v = [h[idx] for h in K.hops if h[0] >= t0]
    return max(v) if v else None


def ascent_thresholds(det, idx, t0, days):
    vals = sorted((m for K in det.chains if (m := chain_max(K, idx, t0)) is not None), reverse=True)
    floor = 1.0 if idx == STATS["evalue"] else 0.0
    out = {}
    for A in BUDGETS:
        k = int(A * days)
        out[A] = max(floor, vals[k] if len(vals) > k else floor) * (1 + 1e-9) + 1e-12
    return out


def baseline_thresholds(scores, days):
    s = sorted(scores, reverse=True)
    return {A: (s[int(A * days)] if len(s) > int(A * days) else -np.inf) for A in BUDGETS}


def jitter(scored, seed):
    """Break score ties uniformly at random (many novel edges share one score)."""
    r = np.random.default_rng(seed)
    return [(s + 1e-6 * r.random(), e) for s, e in scored]


def run(seed=0, n_attacks=25, variants=("noisy", "mimic", "slow", "ambush"), gamma=0.5, sim_kw=None,
        verbose=True, seek=True):
    sim_kw = sim_kw or {}
    env = build_env(seed=seed)
    evs = gen_benign(env, range(0, TEST[1]), seed=seed + 1, **sim_kw)
    test_benign = window(evs, *TEST)
    pre = window(evs, 0, TEST[0])
    thr_days = THR[1] - THR[0]
    test_days = TEST[1] - TEST[0]
    res = {"seed": seed, "gamma": gamma, "sim_kw": sim_kw, "n_events_per_day": len(evs) / TEST[1]}

    # ---------------- ASCENT
    det = AscentCore(env, gamma=gamma, seek=seek)
    det.fit_home(window(evs, *FIT))
    det.collect, det.collect_from = defaultdict(list), CAL[0] * DAY
    det.run(window(evs, 0, CAL[1]))
    det.freeze_calibration()
    det.run(window(evs, *THR))
    lam = {st: ascent_thresholds(det, idx, THR[0] * DAY, thr_days) for st, idx in STATS.items()}
    res["ascent_lambda"] = lam
    res["ascent_cal_groups"] = {"|".join(g): len(v) for g, v in det.cal.items()}
    snap = copy.deepcopy(det)
    # benign test false alarms (chains whose statistic first crosses during test)
    d = copy.deepcopy(snap)
    d.run(test_benign)
    t_test = TEST[0] * DAY
    for st, idx in STATS.items():
        res[f"ascent_{st}_fa_per_day"] = {
            A: sum(1 for K in d.chains if first_cross(K.hops, lam[st][A], idx, t_test) is not None
                   and first_cross(K.hops, lam[st][A], idx) >= t_test) / test_days for A in BUDGETS}
    res["benign_chains_per_day"] = (len(d.chains) - len(snap.chains)) / test_days
    res["benign_scored_hops_per_day"] = sum(1 for K in d.chains for h in K.hops if h[0] >= t_test) / test_days

    # ---------------- baselines
    bases = {}
    for mode in ("struct", "triple"):
        b = EdgeRarity(mode)
        b.fit(window(evs, 0, THR[0]))
        thr_scores = [s for s, _ in jitter(b.run(window(evs, *THR)), seed)]
        tau = baseline_thresholds(thr_scores, thr_days)
        bsnap = copy.deepcopy(b)
        test_scores = [s for s, e in jitter(bsnap.run(test_benign), seed + 1)]
        res[f"{mode}_fa_per_day"] = {A: sum(s > tau[A] for s in test_scores) / test_days for A in BUDGETS}
        bases[mode] = (bsnap, tau)

    # ---------------- attacks
    # Daily snapshots of the detector state over the benign test stream, so each
    # attack replays only from its start day until it reaches tier-0.
    day_snaps, cur, k = {}, copy.deepcopy(snap), 0
    for dd in range(TEST[0], TEST[1]):
        day_snaps[dd] = copy.deepcopy(cur)
        while k < len(test_benign) and test_benign[k].t < (dd + 1) * DAY:
            cur.process(test_benign[k])
            k += 1
    rng = np.random.default_rng(seed + 99)
    per = []
    for variant in variants:
        for i in range(n_attacks):
            hi = TEST[0] + (1 if variant == "slow" else test_days - 2)
            day0 = int(rng.integers(TEST[0], hi + 1))
            aid = f"{variant}-{i}"
            atk, meta = make_attack(env, rng, aid, variant, day0, rarity=bases["struct"][0])
            t_end = meta["t_final"] + 1
            seg = [e for e in test_benign if day0 * DAY <= e.t <= t_end]
            stream = merge(seg, [e for e in atk if e.t <= t_end])
            row = dict(meta)
            a = copy.deepcopy(day_snaps[day0])
            a.run(stream)
            chains = [K for K in a.chains if aid in K.labels]
            for st, idx in STATS.items():
                key = KEY[st]
                for A in BUDGETS:
                    tc = [first_cross(K.hops, lam[st][A], idx, day0 * DAY) for K in chains]
                    tc = [t for t in tc if t is not None]
                    t = min(tc) if tc else None
                    row[f"{key}@{A}"] = t is not None and t <= meta["t_final"]
                    row[f"{key}_before@{A}"] = t is not None and t < meta["t_final"]
            row["ascent_hops"] = [(round(h[0] / 3600, 2), str(h[1]), str(h[2]), str(h[3]), h[4], h[8], round(h[10], 2), round(h[11], 2), round(h[12], 2))
                                  for K in chains for h in K.hops if h[0] >= day0 * DAY and h[7] in (aid, "support")][:12]
            for mode, (bsnap, tau) in bases.items():
                scored = jitter(bsnap.run(atk), seed + 2 + i)
                atk_scores = [(e.step, s) for s, e in scored if e.label == aid]
                for A in BUDGETS:
                    row[f"{mode}@{A}"] = any(s > tau[A] for _, s in atk_scores)
                    row[f"{mode}_before@{A}"] = any(s > tau[A] for st, s in atk_scores if st < 2)
                row[f"{mode}_scores"] = [round(s, 2) for _, s in atk_scores]
            per.append(row)
        if verbose:
            print(f"  done variant={variant}")
    res["attacks"] = per
    summ = {}
    for variant in variants:
        rows = [r for r in per if r["variant"] == variant]
        summ[variant] = {k: {A: float(np.mean([r[f"{k}@{A}"] for r in rows])) for A in BUDGETS}
                         for k in [x for st in STATS for x in (KEY[st], KEY[st] + "_before")]
                         + ["struct", "struct_before", "triple", "triple_before"]}
    res["recall"] = summ
    return res
