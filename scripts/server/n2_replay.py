"""Independent fresh-process replay of the retained N2 MPS from n2_d2h_no_worker.py.

Rebuilds the MPO from the *written* rotated FCIDUMP (not the in-memory integrals), copies the
retained KET MPS to a new tag, and evaluates <psi|H|psi>/<psi|psi>. Writes <run>/replay.json.
"""
import argparse, json, os, time
import numpy as np
from pyscf import ao2mo
from pyscf.tools import fcidump

from n2_d2h_no_worker import make_driver, sha256


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--stack-gib", type=float, default=60)
    a = ap.parse_args()
    run = os.path.abspath(a.run_dir)
    P = json.load(open(os.path.join(run, "progress.json")))
    nat = P["stages"]["natural"]
    assert sha256(nat["fcidump"]) == nat["fcidump_sha256"], "rotated FCIDUMP changed"
    d = fcidump.read(nat["fcidump"], verbose=0)
    n = d["NORB"]
    h1 = d["H1"]; g2 = ao2mo.restore(1, d["H2"], n)
    nos = [int(x) for x in np.load(os.path.join(run, "no_rotation.npz"))["orbsym"]]
    idx = P["order"]
    drv = make_driver(run, n, [nos[i] for i in idx], a.threads, a.stack_gib)
    mpo = drv.get_qc_mpo(h1e=h1[np.ix_(idx, idx)], g2e=g2[np.ix_(idx, idx, idx, idx)], ecore=d["ECORE"], iprint=0)
    t = time.time()
    ket = drv.copy_mps(drv.load_mps(tag="KET"), tag="REPLAY")
    num = drv.expectation(ket, mpo, ket)
    nrm = drv.expectation(ket, drv.get_identity_mpo(), ket)
    last = P["stages"].get("polish") or P["ladder"][-1]
    out = dict(replay_energy=float(num / nrm), norm=float(nrm), source_energy=last["energy"], source_M=last["M"],
               delta_eh=float(num / nrm - last["energy"]), fcidump_sha256=nat["fcidump_sha256"],
               bond_dim=int(ket.info.bond_dim), wall_s=time.time() - t)
    json.dump(out, open(os.path.join(run, "replay.json"), "w"), indent=1)
    P["status"] = "replayed" if abs(out["delta_eh"]) < 1e-8 else "replay_mismatch"
    tmp = os.path.join(run, "progress.json.tmp")
    json.dump(P, open(tmp, "w"), indent=1)
    os.replace(tmp, os.path.join(run, "progress.json"))
    print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
