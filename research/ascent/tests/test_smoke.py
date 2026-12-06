"""Fast smoke tests. Run:  python3 -m pytest -q tests   (or python3 tests/test_smoke.py)"""
import gzip
import pathlib
import subprocess
import sys
import tempfile

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ascent.attacks import make_attack  # noqa: E402
from ascent.detect import AscentCore  # noqa: E402
from ascent.lanl import iter_auth, to_events  # noqa: E402
from ascent.sim import DAY, build_env, gen_benign, to_lanl_lines  # noqa: E402


def small_env():
    return build_env(n_ws=60, n_srv=8, seed=3)


def test_attack_chain_gains_privilege():
    env = small_env()
    evs = gen_benign(env, range(0, 6), seed=4)
    atk, meta = make_attack(env, np.random.default_rng(5), "A", "noisy", 4)
    det = AscentCore(env, gamma=0.5)
    det.fit_home([e for e in evs if e.t < 3 * DAY])
    det.run(sorted(evs + atk, key=lambda e: e.t))
    chains = [K for K in det.chains if "A" in K.labels]
    assert chains, "attack produced no chain"
    gain = max(h[-1] for K in chains for h in K.hops)
    assert gain > 8, f"attack chain gain too small: {gain}"
    steps = {h[8] for K in chains for h in K.hops}
    assert {0, 1} <= steps, f"attack steps not attributed to the chain: {steps}"


def test_lanl_roundtrip_and_gate1():
    env = small_env()
    evs = gen_benign(env, range(0, 3), seed=6)
    atk, meta = make_attack(env, np.random.default_rng(7), "A", "noisy", 1)
    allev = sorted(evs + atk, key=lambda e: e.t)
    with tempfile.TemporaryDirectory() as d:
        auth = pathlib.Path(d, "auth.txt.gz")
        with gzip.open(auth, "wt") as f:
            f.write("\n".join(to_lanl_lines(allev)) + "\n")
        parsed = list(to_events(iter_auth(auth)))
        assert len(parsed) == len(allev)
        rt = pathlib.Path(d, "redteam.txt")
        rt.write_text("".join(f"{int(e.t)},{e.user}@DOM1,{e.src},{e.dst}\n" for e in atk if e.label == "A"))
        out = subprocess.run([sys.executable, str(ROOT / "scripts/gate1_lanl.py"), "--auth", str(auth),
                              "--redteam", str(rt)], capture_output=True, text=True, check=True).stdout
        assert '"frac_exposed_on_src": 1.0' in out, out
        res = pathlib.Path(d, "triv.json")
        subprocess.run([sys.executable, str(ROOT / "scripts/lanl_trivial_baselines.py"), "--auth", str(auth),
                        "--redteam", str(rt), "--train-end-day", "1", "--out", str(res)],
                       capture_output=True, text=True, check=True)
        import json
        r = json.loads(res.read_text())
        assert r["red_events_matched"] == r["red_events"] > 0, r
        assert 0.0 <= r["detectors"]["new_triple"]["auc"] <= 1.0, r


if __name__ == "__main__":
    test_attack_chain_gains_privilege()
    test_lanl_roundtrip_and_gate1()
    print("all smoke tests passed")
