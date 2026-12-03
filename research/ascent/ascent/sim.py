"""Synthetic Active Directory enterprise simulator.

Produces authentication events in a LANL-like schema plus session logoffs, so
ASCENT and the baselines can be run end to end before real data is available.

IMPORTANT: every rate in this file is an assumption chosen by the authors.
Results on simulated data validate the pipeline and give directional evidence;
they are not evidence that the method works on real networks.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import NamedTuple

import numpy as np

DAY = 86_400
HOUR = 3_600
MIN = 60

# Windows logon types
LT_INTERACTIVE = 2
LT_NETWORK = 3
LT_SERVICE = 5
LT_REMOTE_INTERACTIVE = 10
SESSION_TYPES = {LT_INTERACTIVE, LT_REMOTE_INTERACTIVE}


class Ev(NamedTuple):
    t: float
    user: str
    src: str
    dst: str
    pkg: str          # "Kerberos" | "NTLM"
    lt: int           # logon type
    kind: str         # "logon" | "logoff"
    label: str        # "" benign, "support" benign-injected, else attack id
    step: int = -1    # attack step index (-1 benign)


@dataclass
class Env:
    hosts: dict                      # host -> class: ws | admws | paw | srv | t0
    weight: dict                     # host -> asset value V(h)
    role: dict                       # principal -> role
    admin_to: dict                   # principal -> frozenset(hosts)
    home: dict                       # principal -> home host
    local_admin_users: list
    shared_local: frozenset
    user_ws: list
    servers: list
    file_servers: list
    t0: list
    reach_w: dict = field(default_factory=dict)

    def phi_sum(self, hosts) -> float:
        return float(sum(self.weight[h] for h in hosts))


def build_env(n_ws=300, n_srv=30, n_fs=3, n_hd=5, n_sa=4, n_da=2,
              local_admin_frac=0.2, laps_missing_frac=0.4, seed=0) -> Env:
    rng = np.random.default_rng(seed)
    hosts, role, admin_to, home = {}, {}, {}, {}
    user_ws = [f"W{i:04d}" for i in range(n_ws)]
    servers = [f"SRV{i:03d}" for i in range(n_srv)]
    file_servers = servers[:n_fs]
    t0 = ["DC1", "DC2", "BKP"]
    for h in user_ws:
        hosts[h] = "ws"
    for h in servers:
        hosts[h] = "srv"
    for h in t0:
        hosts[h] = "t0"

    local_admin_users = []
    for i, w in enumerate(user_ws):
        u = f"u{i:04d}"
        role[u], home[u] = "user", w
        if rng.random() < local_admin_frac:
            admin_to[u] = frozenset({w})
            local_admin_users.append(u)
        else:
            admin_to[u] = frozenset()
    for k in range(n_hd):
        p, h = f"hd{k}", f"ADMWS-H{k}"
        hosts[h] = "admws"
        role[p], home[p], admin_to[p] = "helpdesk", h, frozenset(user_ws)
    for k in range(5):  # shared jump hosts used by roaming administrators
        hosts[f"JUMP{k}"] = "admws"
    for k in range(n_sa):
        p, h = f"sa{k}", f"ADMWS-S{k}"
        hosts[h] = "admws"
        role[p], home[p], admin_to[p] = "srvadmin", h, frozenset(servers)
    for k in range(n_da):
        p, h = f"da{k}", f"PAW{k}"
        hosts[h] = "paw"
        role[p], home[p] = "tier0", h
    all_hosts = frozenset(hosts)
    for k in range(n_da):
        admin_to[f"da{k}"] = all_hosts
    # Backup agent runs as svc_backup on every server (classic misconfiguration);
    # svc_backup is a Backup Operator, i.e. effectively tier-0.
    role["svc_backup"], home["svc_backup"] = "service", "BKP"
    admin_to["svc_backup"] = frozenset(servers) | frozenset(t0)
    shared = frozenset(w for w in user_ws if rng.random() < laps_missing_frac)
    role["LOCALADM"], home["LOCALADM"] = "localadmin", None
    admin_to["LOCALADM"] = shared

    weight = {}
    for h, c in hosts.items():
        weight[h] = {"ws": 1.0, "admws": 1.0, "paw": 1.0, "srv": 10.0}.get(c, 0.0)
    w0 = 2.0 * sum(weight.values())
    for h in t0:
        weight[h] = w0
    env = Env(hosts, weight, role, admin_to, home, local_admin_users, shared,
              user_ws, servers, file_servers, t0)
    env.reach_w = {p: env.phi_sum(r) for p, r in admin_to.items()}
    return env


def _session(out, t, user, src, dst, pkg, lt, dur, label=""):
    out.append(Ev(t, user, src, dst, pkg, lt, "logon", label))
    out.append(Ev(t + dur, user, dst, dst, pkg, lt, "logoff", label))


def gen_day(env: Env, day: int, rng, p2p_rate=0.0, hd_esu=0.03,
            sa_hygiene=0.15, sa_hyg_esu=0.3, sa_roam=0.0) -> list:
    """Benign activity for one day."""
    out = []
    base = day * DAY
    if day == 0:  # persistent service logons (LSA secrets) for the backup agent
        for h in env.servers + ["BKP"]:
            out.append(Ev(base, "svc_backup", h, h, "Kerberos", LT_SERVICE, "logon", ""))
    work = lambda: base + 8 * HOUR + rng.uniform(0, 9 * HOUR)
    for i, w in enumerate(env.user_ws):
        u = f"u{i:04d}"
        start = base + 8 * HOUR + rng.normal(0, 30 * MIN)
        _session(out, start, u, w, w, "Kerberos", LT_INTERACTIVE, 9 * HOUR)
        for _ in range(rng.poisson(2)):
            out.append(Ev(work(), u, w, rng.choice(env.file_servers), "Kerberos", LT_NETWORK, "logon", ""))
        if rng.random() < 0.1:
            out.append(Ev(work(), u, w, rng.choice(env.servers), "Kerberos", LT_NETWORK, "logon", ""))
        for _ in range(rng.poisson(p2p_rate)):
            out.append(Ev(work(), u, w, rng.choice(env.user_ws), "Kerberos", LT_NETWORK, "logon", ""))
    for p, r in env.role.items():
        h = env.home[p]
        if r == "helpdesk":
            for _ in range(6):
                t, w = work(), rng.choice(env.user_ws)
                dur = rng.uniform(20, 40) * MIN
                _session(out, t, p, h, w, "Kerberos", LT_REMOTE_INTERACTIVE, dur)
                if rng.random() < hd_esu:  # onward hop from the serviced workstation
                    out.append(Ev(t + dur / 2, p, w, rng.choice(env.user_ws), "Kerberos", LT_NETWORK, "logon", ""))
            if env.shared_local:
                out.append(Ev(work(), "LOCALADM", h, rng.choice(sorted(env.shared_local)), "NTLM", LT_NETWORK, "logon", ""))
        elif r == "srvadmin":
            for _ in range(10):
                src = f"JUMP{rng.integers(5)}" if rng.random() < sa_roam else h
                out.append(Ev(work(), p, src, rng.choice(env.servers), "Kerberos", LT_NETWORK, "logon", ""))
            for _ in range(2):
                _session(out, work(), p, h, rng.choice(env.servers), "Kerberos",
                         LT_REMOTE_INTERACTIVE, rng.uniform(30, 60) * MIN)
            if rng.random() < sa_hygiene:  # admin logs on at a user's desk
                t, w = work(), rng.choice(env.user_ws)
                dur = rng.uniform(20, 40) * MIN
                _session(out, t, p, w, w, "Kerberos", LT_INTERACTIVE, dur)
                if rng.random() < sa_hyg_esu:
                    out.append(Ev(t + dur / 2, p, w, rng.choice(env.servers), "Kerberos", LT_NETWORK, "logon", ""))
        elif r == "tier0":
            _session(out, work(), p, h, "DC1", "Kerberos", LT_REMOTE_INTERACTIVE, 30 * MIN)
    night = base + HOUR
    for s in env.servers:
        out.append(Ev(night + rng.uniform(0, HOUR), "svc_backup", s, "BKP", "Kerberos", LT_NETWORK, "logon", ""))
        out.append(Ev(night + rng.uniform(0, HOUR), "svc_backup", s, "DC1", "Kerberos", LT_NETWORK, "logon", ""))
    out.append(Ev(night + 2 * HOUR, "svc_backup", "BKP", "DC1", "Kerberos", LT_NETWORK, "logon", ""))
    return out


def gen_benign(env: Env, days: range, seed=1, **kw) -> list:
    rng = np.random.default_rng(seed)
    evs = []
    for d in days:
        evs.extend(gen_day(env, d, rng, **kw))
    evs.sort(key=lambda e: e.t)
    return evs


def to_lanl_lines(evs) -> list[str]:
    """Export to the LANL auth.txt format (for testing the LANL parser)."""
    names = {LT_INTERACTIVE: "Interactive", LT_NETWORK: "Network",
             LT_SERVICE: "Service", LT_REMOTE_INTERACTIVE: "RemoteInteractive"}
    lines = []
    for e in evs:
        orient = "LogOn" if e.kind == "logon" else "LogOff"
        lines.append(f"{int(e.t)},{e.user}@DOM1,{e.user}@DOM1,{e.src},{e.dst},"
                     f"{e.pkg},{names.get(e.lt, '?')},{orient},Success")
    return lines
