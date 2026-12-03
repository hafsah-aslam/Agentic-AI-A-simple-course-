"""Streaming readers for the LANL 2015 Comprehensive Cyber-Security Events data.

auth.txt(.gz):    time,src_user@dom,dst_user@dom,src_comp,dst_comp,auth_type,
                  logon_type,auth_orientation,success   ('?' = missing)
redteam.txt(.gz): time,user@dom,src_comp,dst_comp
Field order taken from https://csr.lanl.gov/data/cyber1/ (checked 2026-12-03).
"""
from __future__ import annotations

import gzip
from typing import Iterator, NamedTuple

from .sim import Ev

LOGON_TYPES = {"Interactive": 2, "Network": 3, "Batch": 4, "Service": 5, "Unlock": 7,
               "NetworkCleartext": 8, "NewCredentials": 9, "RemoteInteractive": 10,
               "CachedInteractive": 11}
SESSION_NAMES = {"Interactive", "RemoteInteractive", "CachedInteractive", "Unlock"}


class Auth(NamedTuple):
    t: int
    src_user: str
    dst_user: str
    src: str
    dst: str
    auth_type: str
    logon_type: str
    orient: str
    success: bool


def _open(path):
    return gzip.open(path, "rt") if str(path).endswith(".gz") else open(path)


def iter_auth(path, max_lines=None) -> Iterator[Auth]:
    with _open(path) as f:
        for i, line in enumerate(f):
            if max_lines and i >= max_lines:
                break
            p = line.rstrip("\n").split(",")
            if len(p) != 9:
                continue
            yield Auth(int(p[0]), p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8] == "Success")


def read_redteam(path):
    out = []
    with _open(path) as f:
        for line in f:
            p = line.strip().split(",")
            if len(p) == 4:
                out.append((int(p[0]), p[1], p[2], p[3]))
    return out


def user_name(u: str) -> str:
    return u.split("@")[0]


def is_machine(u: str) -> bool:
    return user_name(u).endswith("$")


def to_events(auths, skip_machine=True) -> Iterator[Ev]:
    """Convert LANL auth records into the Ev stream used by the detectors.

    Only successful LogOn/LogOff records are kept; machine accounts are skipped
    by default (they have no reusable human credential semantics here).
    """
    for a in auths:
        if not a.success or a.orient not in ("LogOn", "LogOff"):
            continue
        if skip_machine and is_machine(a.src_user):
            continue
        lt = LOGON_TYPES.get(a.logon_type, -1)
        pkg = "NTLM" if a.auth_type == "NTLM" else ("Kerberos" if a.auth_type == "Kerberos" else a.auth_type)
        kind = "logon" if a.orient == "LogOn" else "logoff"
        yield Ev(float(a.t), user_name(a.src_user), a.src, a.dst, pkg, lt, kind, "")
