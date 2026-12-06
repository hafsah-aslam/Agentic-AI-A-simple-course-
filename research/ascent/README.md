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
| `scripts/lanl_trivial_baselines.py` | Trivial unsupervised detectors (first-seen pairs, source fan-out, source rarity) on LANL, with AUC and recall at fixed FPR. Tests whether the LANL red-team labels are trivially separable. |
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

## Real-data result: Gate 1 on LANL 2015 FAILED (2026-12-05)

Full run, 1,051,430,459 auth lines, 749 red-team events:

| Measure | Value |
|---|---|
| Distinct red-team source hosts | 4 (C17693: 701 events = 94%; C22409: 26; C19932: 19; C18025: 3) |
| Accounts / destinations | 98 / 301 |
| Attacked hosts later used as a source | **0** |
| Credential exposed on the source beforehand | 2.7% (20 events, 18 of them U737 on C19932) |
| Harvest-chain links | **0%** (gate needs ≥ 50%) |

The labelled LANL red-team activity is a **star** (one foothold, many already-held credentials), not a
multi-hop credential-harvesting chain. LANL therefore cannot evaluate ASCENT's chain hypothesis; that needs
an AD lab with ground truth. Candidate finding to check (prior art + `lanl_trivial_baselines.py`): the
standard lateral-movement benchmark contains no multi-hop lateral movement, and trivial source-host
rules may match published detectors.

```bash
python3 scripts/lanl_trivial_baselines.py --auth auth.txt.gz --redteam redteam.txt.gz --out results/trivial_baselines.json
```

**Result (full run, 1.04B scored lines, 57 days, 702 red lines matched):**

| Trivial detector | AUC | recall @FPR 1e-2 (alerts/day) | recall @FPR 1e-3 (alerts/day) |
|---|---|---|---|
| rare source host (`src_rare`) | **0.993** | 0.97 (180k) | 0.01 (18k) |
| never-seen (account, src, dst) | 0.79 | 0.59 (22k) | 0 |
| never-seen (account, dst) | 0.64 | 0.28 (10k) | 0.28 (10k) |
| never-seen (account, src) | 0.55 | 0.11 (8k) | 0.11 (8k) |

A one-line "rare source host" rule reaches AUC 0.993, the same range as the AUCs published for
graph-learning detectors, yet is useless at any workable alert budget. C17693 also produced 1,047
unlabelled lines from 248 accounts in the test window (labels are a subset of red-team activity).
These confirm prior audits (Larroche, arXiv 2607.29390; "Never-Seen Edges Rival Knowledge-Enabled
Detectors") and are **not** a new finding; they motivate evaluating on data with real chains.

**Next run: Larroche's protocol** (ESORICS 2026, github.com/cl-anssi/LMDEval: remote LogOn only,
destination user, train 41 h, event-level AUC and AP), directly comparable to his re-evaluation of
Euler (AUC 0.9797, AP 0.02%) and ARGUS (AUC 0.9844, AP 0.09%):

```bash
python3 scripts/lanl_trivial_baselines.py --auth auth.txt.gz --redteam redteam.txt.gz --protocol lmdeval --out results/trivial_lmdeval.json
```

**Result under the LMDEval protocol** (358.9M remote LogOn test events, 702 red):

| Detector | AUC | AP |
|---|---|---|
| rare source host | **0.981** | 0.005% |
| new (account, src, dst) | 0.793 | **0.044%** |
| new (account, dst) | 0.667 | 0.032% |
| Euler (Larroche Table 5) | 0.980 | 0.02% |
| ARGUS (Larroche Table 5) | 0.984 | 0.09% |

A one-line rare-source rule ties Euler and ARGUS on AUC; first-seen rules beat Euler on AP and are
within ~2x of ARGUS. No method exceeds 0.1% AP. Confirms prior audits; used as motivation only.

About 250k lines/s in pure Python (roughly 1 hour for the full file); `--end-day 30` stops after the last
red-team day.

## New component: the Session-Seeking Test (SST)

Attackers move **toward machines where a more powerful account is currently logged in**,
because that is where a stronger credential can be stolen ("user hunting", BloodHound
`HasSession`). Benign users and admins choose targets by their task, not by where other
admins happen to be logged in.

For every move a credential chain makes to a host `d` (`AscentCore.seek_llr` in `ascent/detect.py`):

1. **Options:** hosts the chain's credentials can log into, *of the same class as d*
   (workstations vs. servers), so host types that always hold service secrets don't count.
2. **q:** fraction of those options that currently hold, in memory, a credential that would
   raise the chain's privilege value by ≥ 0.5 bit (from the credential exposure ledger).
3. **Evidence:** if `d` is one of them, `log2(ρ/q)` bits, otherwise `log2((1−ρ)/(1−q))`
   (ρ = 0.5 = assumed attacker seek rate). Accumulated per chain with a CUSUM.

It needs only authentication logs and the privilege graph, gives evidence on hops with
**zero** privilege gain (credential reuse that mimics the owner), and is cheap. Its known
blind spot is an **ambush** (move first, wait for the admin to arrive), which the privilege
gain/lookahead signal covers. Prior work we know of detects session *enumeration*
(reconnaissance queries); we found none that tests *movement choices* against where
privileged sessions currently live. **This still needs a proper literature check.**

## What the simulation showed (see `results/sim_results.md`)

Realistic ("noisy") benign traffic, lookahead γ = 0.5, recall before tier-0:

| Detector | session-chasing attacks @0.25 FA/day | ambush @0.25 | ambush @1 | measured FA/day (@0.25 / @1) |
|---|---|---|---|---|
| **Session-Seeking only (new)** | **0.90–0.99** | 0.01 | 0.01 | 0.05 / 0.05 |
| Privilege gain only | 0.00–0.16 | 0.00 | 1.00 | 0.21 / 0.95 |
| **Combined** | **0.90–0.99** | 0.01 | **0.97** | 0.10 / 1.10 |
| Triple novelty | ≤ 0.01 | 0.02 | 0.11 | 0.31 / 1.00 |

Caveat: the simulated attacker (except `ambush`) chases sessions by construction, so this
shows the test works *if* real attackers do, not *that* they do. Checking that on the LANL red
team and an independent lab red team is the key next experiment.

Earlier findings:

1. **Lookahead matters a lot** for the gain statistic. With noisy benign traffic, ASCENT-core finds 92–98% of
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
