"""ASCENT-core detector and rarity baselines.

ASCENT-core (design doc §11.1) implements:
  * Credential Exposure Ledger (CEL) from logon types
  * owner home-set model (frequent sources per credential)
  * exposure-sourced-use (ESU) detection and credential-provenance chain linking
  * progress potential Phi over the (ground-truth) privilege graph, with
    optional one-step lookahead gamma (passive harvestable exposures)
  * Mondrian conformal p-values -> e-values -> e-CUSUM per chain
Baselines score each authentication edge by rarity (no notion of progress).
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .sim import LT_NETWORK, LT_SERVICE, SESSION_TYPES, DAY, Env

HOLD = 30 * DAY      # harvested material stays usable (until password change)
LINGER = 24 * 3600   # material still harvestable from memory after logoff


# --------------------------------------------------------------------------- CEL
class Ledger:
    def __init__(self):
        self.rec = defaultdict(dict)   # principal -> host -> [t_on, live, t_off, persistent]
        self.on_host = defaultdict(set)  # host -> principals with records

    def logon(self, e):
        if e.lt in SESSION_TYPES or e.lt == LT_SERVICE:
            self.rec[e.user][e.dst] = [e.t, True, None, e.lt == LT_SERVICE]
            self.on_host[e.dst].add(e.user)

    def logoff(self, e):
        r = self.rec[e.user].get(e.dst)
        if r and not r[3]:
            r[1], r[2] = False, e.t

    def harvestable(self, c, h, t) -> bool:
        """Could someone controlling h have harvested c's material by time t?"""
        r = self.rec.get(c, {}).get(h)
        return bool(r) and (r[1] or r[3] or t - r[2] <= HOLD)

    def live_on(self, h, t):
        """Principals whose material is in memory on h right now (lookahead)."""
        out = []
        for c in self.on_host.get(h, ()):
            r = self.rec[c][h]
            if r[1] or r[3] or t - r[2] <= LINGER:
                out.append(c)
        return out


# ------------------------------------------------------------------------ chains
@dataclass
class Chain:
    cid: int
    root: str
    ctrl: set
    cr: set
    phi: float
    M: float = 1.0
    maxM: float = 1.0
    G: float = 0.0          # accumulated privilege gain (ASCENT-core CUSUM statistic)
    S: float = 0.0          # Session-Seeking Test CUSUM (bits)
    T: float = 0.0          # combined CUSUM: gain + session-seeking evidence
    hops: list = field(default_factory=list)
    alerted_at: float | None = None
    labels: set = field(default_factory=set)
    last_t: float = 0.0


class AscentCore:
    def __init__(self, env: Env, gamma=0.5, kappa=0.2, n_min=20, lam=float("inf"),
                 seek=True, seek_rho=0.5, seek_bits=0.5):
        self.env, self.gamma, self.kappa, self.n_min, self.lam = env, gamma, kappa, n_min, lam
        self.seek, self.seek_rho, self.seek_bits = seek, seek_rho, seek_bits
        self.cel = Ledger()
        self.home = defaultdict(set)
        self.chains: list[Chain] = []
        self.by_ctrl = defaultdict(set)
        self.roots = defaultdict(list)
        self.cal = defaultdict(list)          # group -> sorted benign hop scores
        self.collect = None                    # when a dict: collect hop scores per group
        self.collect_from = 0.0
        self.n_scored = 0

    # ---- training -----------------------------------------------------------
    def fit_home(self, evs, min_count=2):
        cnt = Counter((e.user, e.src) for e in evs if e.kind == "logon")
        for (u, s), n in cnt.items():
            if n >= min_count:
                self.home[u].add(s)
        for u, h in self.env.home.items():
            if h:
                self.home[u].add(h)

    def freeze_calibration(self):
        self.cal = {g: sorted(v) for g, v in self.collect.items()}
        self.collect = None

    # ---- potential ----------------------------------------------------------
    def reach(self, cr):
        r = set()
        for c in cr:
            r |= self.env.admin_to.get(c, frozenset())
        return r

    def phi(self, cr, ctrl, t):
        base = self.reach(cr)
        val = self.env.phi_sum(base)
        if self.gamma > 0:
            harv = set()
            for h in ctrl:
                harv.update(self.cel.live_on(h, t))
            extra = self.reach(harv - cr) - base
            val += self.gamma * self.env.phi_sum(extra)
        return math.log2(1.0 + val)

    # ---- statistic ----------------------------------------------------------
    def group(self, c, src):
        return (self.env.role.get(c, "?"), self.env.hosts.get(src, "?"))

    def pvalue(self, g, s):
        arr = self.cal.get(g)
        if arr is None or len(arr) < self.n_min:
            arr = self.cal.get(("*", "*"), [])
        n = len(arr)
        # count calibration scores >= s (conservative, ties counted against us)
        lo, hi = 0, n
        while lo < hi:
            mid = (lo + hi) // 2
            if arr[mid] < s:
                lo = mid + 1
            else:
                hi = mid
        return (1 + (n - lo)) / (n + 1)

    # ---- NEW: Session-Seeking Test ----------------------------------------
    def seek_llr(self, K: Chain, c, d, t):
        """Log-likelihood ratio (bits) that this move was chosen BECAUSE d holds a
        stronger credential in memory right now.

        Options = hosts the chain's credentials (incl. c) can log into, restricted
        to the SAME host class as d (workstation vs. server ...), so a host type
        that always holds service secrets does not count as "seeking".
        q = fraction of options holding a live credential that would raise the
        chain's privilege value by >= seek_bits. Benign movement lands on such a
        host by chance (prob ~ q); a session-hunting attacker does so with prob rho.
        """
        if not self.seek:
            return 0.0
        cr2 = K.cr | {c}
        reach = self.reach(cr2)
        if d not in reach:
            return 0.0
        cls = self.env.hosts.get(d)
        opts = {h for h in reach if self.env.hosts.get(h) == cls}
        n = len(opts)
        if n < 2:
            return 0.0
        base = 1.0 + self.env.phi_sum(reach)
        need = base * (2.0 ** self.seek_bits - 1.0)
        rich = set()
        for p, recs in self.cel.rec.items():
            if p in cr2:
                continue
            gain = self.env.phi_sum(self.env.admin_to.get(p, frozenset()) - reach)
            if gain < need:
                continue
            for h, r in recs.items():
                if h in opts and (r[1] or r[3] or t - r[2] <= LINGER):
                    rich.add(h)
        q = min(max(len(rich) / n, 1.0 / n), 1.0 - 1.0 / n)
        rho = self.seek_rho
        return math.log2(rho / q) if d in rich else math.log2((1 - rho) / (1 - q))

    def score_hop(self, K: Chain, c, src, dpp, e, llr=0.0):
        g = self.group(c, src)
        if self.collect is not None:
            if e.t >= self.collect_from and dpp > 0:
                self.collect[g].append(dpp)
                self.collect[("*", "*")].append(dpp)
            return
        p, ev = 1.0, 1.0
        if dpp > 0:
            K.G += dpp
            p = self.pvalue(g, dpp)
            ev = self.kappa * p ** (self.kappa - 1)
            K.M = ev * max(1.0, K.M)
            K.maxM = max(K.maxM, K.M)
        K.S = max(0.0, K.S + llr)
        K.T = max(0.0, K.T + dpp + llr)
        self.n_scored += 1
        K.hops.append((e.t, c, src, e.dst, round(dpp, 3), round(p, 5), round(ev, 2), e.label, e.step, K.M, K.G, K.S, K.T))
        if K.alerted_at is None and K.M >= self.lam:
            K.alerted_at = e.t

    # ---- streaming ----------------------------------------------------------
    def process(self, e):
        if e.kind == "logoff":
            self.cel.logoff(e)
            return
        if e.lt == LT_NETWORK and e.src != e.dst:
            self._use(e)
        self.cel.logon(e)
        if e.lt in SESSION_TYPES:   # new exposure on a controlled host -> passive progress
            for cid in list(self.by_ctrl.get(e.dst, ())):
                K = self.chains[cid]
                if e.user in K.cr:
                    continue
                newphi = self.phi(K.cr, K.ctrl, e.t)
                if newphi > K.phi + 1e-9 and self.gamma > 0:
                    d = newphi - K.phi
                    K.phi = newphi
                    K.labels.add(e.label)
                    self.score_hop(K, e.user, e.dst, d, e)

    def _use(self, e):
        c, s, d, t = e.user, e.src, e.dst, e.t
        # 1) credential-provenance link: c harvestable on a host a chain controls
        best = None
        for cid in self.by_ctrl.get(s, ()):
            K = self.chains[cid]
            if c in K.cr or self.cel.harvestable(c, s, t):
                if best is None or K.M > best.M:
                    best = K
        targets = [best] if best is not None else []
        # 2) exposure-sourced use (ESU): c used from a non-home host where it was
        #    exposed. Also start a NEW chain rooted at s (multi-hypothesis): an old
        #    chain that already holds c would otherwise absorb the use as zero gain.
        esu = s not in self.home.get(c, ()) and self.cel.harvestable(c, s, t)
        if esu and not any(K.root == s for K in targets) and not self._recent_root(s, c, t):
            residents = {u for u, h in self.env.home.items() if h == s}
            K = Chain(len(self.chains), s, {s}, set(residents), 0.0, last_t=t)
            # Phi_0 = the foothold's own reach, WITHOUT lookahead: the credential
            # being used now must count as gain, not as pre-existing potential.
            K.phi = math.log2(1.0 + self.env.phi_sum(self.reach(K.cr)))
            self.chains.append(K)
            self.by_ctrl[s].add(K.cid)
            self.roots[s].append(K.cid)
            targets.append(K)
        for K in targets:
            self._extend(K, e)

    def _recent_root(self, s, c, t):
        """A chain rooted at s that already holds c and is still active."""
        for cid in self.roots.get(s, ()):
            K = self.chains[cid]
            if c in K.cr and t - K.last_t <= HOLD:
                return True
        return False

    def _extend(self, K, e):
        c, s, d, t = e.user, e.src, e.dst, e.t
        K.labels.add(e.label)
        K.last_t = t
        llr = self.seek_llr(K, c, d, t)        # decided BEFORE the move changes state
        newcr = K.cr | {c}
        if d in self.reach(newcr) and d not in K.ctrl:
            K.ctrl.add(d)
            self.by_ctrl[d].add(K.cid)
        newphi = self.phi(newcr, K.ctrl, t)
        dphi = newphi - K.phi
        K.cr, K.phi = newcr, max(K.phi, newphi)
        if dphi > 1e-9 or llr != 0.0:
            self.score_hop(K, c, s, max(dphi, 0.0), e, llr)

    def run(self, evs):
        for e in evs:
            self.process(e)


# ---------------------------------------------------------------------- baselines
class EdgeRarity:
    """Rarity baselines, scored per authentication logon event (online counts).

    mode="triple": -log P(src,dst | user)          (first-seen-triple style)
    mode="struct": -log P(dst|src) - log P(user|dst) (structural link-likelihood
                    proxy for Euler/ARGUS-style detectors; NOT those systems)
    """

    def __init__(self, mode="struct", alpha=0.1):
        self.mode, self.a = mode, alpha
        self.n = Counter()

    def score(self, e):
        n, a = self.n, self.a
        if self.mode == "triple":
            return -math.log((n["usd", e.user, e.src, e.dst] + a) / (n["u", e.user] + 1000 * a))
        return (-math.log((n["sd", e.src, e.dst] + a) / (n["s", e.src] + 100 * a))
                - math.log((n["ud", e.user, e.dst] + a) / (n["d", e.dst] + 100 * a)))

    def update(self, e):
        for k in (("usd", e.user, e.src, e.dst), ("u", e.user), ("sd", e.src, e.dst),
                  ("s", e.src), ("ud", e.user, e.dst), ("d", e.dst)):
            self.n[k] += 1

    def fit(self, evs):
        for e in evs:
            if e.kind == "logon" and e.src != e.dst:
                self.update(e)

    def run(self, evs, update=False):
        # Frozen after training by default (like a trained link predictor);
        # online updates make novelty scores drift and break fixed thresholds.
        out = []
        for e in evs:
            if e.kind == "logon" and e.src != e.dst:
                out.append((self.score(e), e))
                if update:
                    self.update(e)
        return out
