# ASCENT: lateral movement detection by privilege progress

Research prototype for the ASCENT design (detect credential-based lateral movement by the
**privilege an attacker gains**, not by how rare each login looks).

> **Status (2026-12-03): pipeline runs end to end on a *simulated* AD network only.**
> No real-data results exist yet. Simulator numbers are a pipeline check and directional
> evidence. They are **not** paper results: the simulator's behaviour was written by us,
> which is exactly the circularity reviewers will reject.

## Layout

| Path | What it is |
|---|---|
| `ascent/sim.py` | Synthetic AD enterprise: 300 workstations, 30 servers, helpdesk/server/tier-0 admins, backup service account, shared local admin (no LAPS). LANL-format export. |
| `ascent/attacks.py` | Attack path u → helpdesk → server admin → backup service → DC, in three variants: `noisy`, `mimic` (white-box vs. the structural rarity baseline: in-session, Kerberos, most common-looking targets), `slow` (~12 days). |
| `ascent/detect.py` | **ASCENT-core**: credential exposure ledger, owner home sets, exposure-sourced-use detection, credential-provenance chains (with multi-hypothesis rooting), Φ with lookahead γ, gain-CUSUM, plus the conformal e-value statistic. Rarity baselines. |
| `ascent/evaluate.py` | Leakage-free timeline (fit days 0–9, calibrate 10–16, thresholds 17–30, test 31–44) and recall at a fixed alert budget. |
| `ascent/lanl.py` | Streaming reader for LANL 2015 `auth.txt.gz` / `redteam.txt.gz`. |
| `scripts/run_sim_experiment.py` | Full simulated experiment → `results/`. |
| `scripts/gate1_lanl.py` | **Gate 1** on real LANL data: red-team events per day and harvest-chain structure. |
| `tests/test_smoke.py` | Smoke tests (attack chain gains privilege; LANL round-trip + Gate 1 script). |

## Run

```bash
pip install -r requirements.txt
python3 tests/test_smoke.py
python3 scripts/run_sim_experiment.py --quick                    # ~1 min
python3 scripts/run_sim_experiment.py --seeds 5 --attacks 30   # ~6 min on 4 cores
```

Real data, once downloaded from https://csr.lanl.gov/data/cyber1/ (form asks for an email):

```bash
python3 scripts/gate1_lanl.py --auth auth.txt.gz --redteam redteam.txt.gz --out results/gate1.json
```

## What the simulation showed (see `results/sim_results.md`)

1. **Lookahead matters a lot.** With noisy benign traffic, ASCENT-core finds 92–98% of
   attacks before tier-0 at ~1 false alert/day with γ=0.5, and almost nothing below
   5 alerts/day with γ=0. Scoring "the chain now controls a host holding a stronger
   credential" is what separates attacks from benign admin hops in this simulator.
2. **The e-value statistic starves for calibration data.** Only ~8 benign scored hops in
   a 7-day window, so conformal p-values can't get small. This is the §9.4 evidence cap.
   It needs far more benign data (LANL scale) or pooled groups.
3. **Triple novelty works on clean benign traffic but collapses on noisy traffic**
   (≤10% recall at 1 alert/day), which is the base-rate argument of the paper.
4. **The structural rarity proxy finds nothing.** It is a weak stand-in, not Euler/ARGUS;
   real baselines must be run before any comparison is claimed.
5. **Bug found and fixed:** an attack could be absorbed into an older benign chain that
   already held the stolen credential (zero gain). Fixed with multi-hypothesis rooting.

## Not done yet (needed before any submission)

- Real data: LANL Gate 1, inferred privilege graph for LANL, OpTC, and an AD lab
  (GOAD + Sysmon + SharpHound) with an independent red team.
- Real baselines (Euler, ARGUS, Jbeil, LARES, Hopper reimplementation).
- An attacker that is white-box against **ASCENT itself** (owner mimicry, chain
  fragmentation, beam flooding), the N1–N3 attribution terms, and L(R) measurement.
- Chain-level conformal threshold (Prop. 1b) and a corrected Prop. 3.
