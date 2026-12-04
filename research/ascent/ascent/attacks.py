"""Attack generators for the simulator.

Path (design doc §2.3 style): foothold user u on W1 (local admin)
  -> harvest helpdesk H when H RDPs to W1
  -> use H from W1 to W2, where server admin S has a live interactive session
  -> harvest S, use S from W2 to a server SRV (svc_backup LSA secret stored there)
  -> harvest svc_backup, use it from SRV to DC1 (tier-0 reached = final step)

Variants
  noisy : credential reused after the owner logged off, NTLM, random targets
  mimic : white-box against the rarity baseline: reuse during the owner's live
          session, Kerberos, and every target chosen to minimise the baseline's
          rarity score (route through the most common-looking edges)
  slow  : noisy, but steps spread over ~12 days
  ambush: evades the Session-Seeking Test: moves H to W2 while NO stronger
          credential is there, then waits for the server admin to log on to W2
          and steals it (in-session, Kerberos, rarity-minimising targets)
Only the 'support' sessions (helpdesk ticket on W1, admin logon on W2) are
benign activity we force to happen so the path exists; they are labelled
'support' and counted as benign.
"""
from __future__ import annotations

from .sim import DAY, HOUR, MIN, LT_INTERACTIVE, LT_NETWORK, LT_REMOTE_INTERACTIVE, Ev, _session


def make_attack(env, rng, aid, variant, day0, rarity=None, n_cand=15):
    out = []
    u = rng.choice(env.local_admin_users)
    w1 = env.home[u]
    hd = rng.choice([p for p, r in env.role.items() if r == "helpdesk"])
    sa = rng.choice([p for p, r in env.role.items() if r == "srvadmin"])
    mimic = variant in ("mimic", "ambush")
    pkg = "Kerberos" if mimic else "NTLM"
    gap = (lambda: rng.uniform(3, 5) * DAY) if variant == "slow" else (lambda: 0.0)

    def pick(cands, user, src):
        if rarity is None or not mimic:
            return rng.choice(cands)
        return min(cands, key=lambda d: rarity.score(Ev(0, user, src, d, pkg, LT_NETWORK, "logon", "")))

    # --- support: helpdesk ticket on the foothold workstation
    t1 = day0 * DAY + 10 * HOUR + rng.uniform(0, 4 * HOUR)
    _session(out, t1, hd, env.home[hd], w1, "Kerberos", LT_REMOTE_INTERACTIVE, 30 * MIN, "support")
    ta = t1 + rng.uniform(5, 25) * MIN if mimic else t1 + 30 * MIN + rng.uniform(30, 120) * MIN
    ta += gap()
    # --- support: server admin logged on at W2's desk around the time H is used
    cands = [w for w in rng.choice(env.user_ws, n_cand, replace=False) if w != w1]
    w2 = pick(cands, hd, w1)
    if variant == "ambush":   # admin arrives on W2 only AFTER the attacker is there
        ts = ta + rng.uniform(1, 6) * HOUR
        _session(out, ts, sa, w2, w2, "Kerberos", LT_INTERACTIVE, 1 * HOUR, "support")
    else:
        _session(out, ta - 10 * MIN, sa, w2, w2, "Kerberos", LT_INTERACTIVE, 3 * HOUR, "support")
    # step 0: H from W1 -> W2
    out.append(Ev(ta, hd, w1, w2, pkg, LT_NETWORK, "logon", aid, 0))
    # step 1: S from W2 -> server holding svc_backup's secret
    if variant == "ambush":
        tb = ts + rng.uniform(5, 50) * MIN
    else:
        tb = ta + (rng.uniform(5, 60) * MIN if mimic else 3 * HOUR + rng.uniform(10, 120) * MIN)
    if variant == "slow":
        tb = ta + gap()
        # S must have been harvested while live; the hash stays valid afterwards
    srv = pick(list(env.servers), sa, w2)
    out.append(Ev(tb, sa, w2, srv, pkg, LT_NETWORK, "logon", aid, 1))
    # step 2 (final): svc_backup from SRV -> DC (tier-0)
    tc = tb + rng.uniform(10, 60) * MIN + gap()
    dc = pick(["DC1", "DC2"], "svc_backup", srv)
    out.append(Ev(tc, "svc_backup", srv, dc, pkg, LT_NETWORK, "logon", aid, 2))
    return out, {"aid": aid, "variant": variant, "foothold": u, "w1": w1, "w2": w2,
                 "hd": hd, "sa": sa, "srv": srv, "dc": dc, "t_final": tc}
