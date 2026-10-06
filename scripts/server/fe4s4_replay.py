"""Independent fresh-process replay of the retained 4Fe-4S MPS from fe4s4_dmrg_worker.py.

Rebuilds the MPO from the written rotated FCIDUMP (hash-checked), copies the retained KET MPS
to a new tag and evaluates <psi|H|psi>/<psi|psi>. Writes <run>/replay.json.
"""
import argparse, json, os, time
import numpy as np

from fe4s4_dmrg_worker import load_rotated, make_driver, sha256


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--stack-gib", type=float, default=80)
    a = ap.parse_args()
    run = os.path.abspath(a.run_dir)
    P = json.load(open(os.path.join(run, "progress.json")))
    ham = P["stages"]["hamiltonian"]
    assert sha256(ham["rotated_fcidump"]) == ham["rotated_sha256"], "rotated FCIDUMP changed"
    h1, g2, ecore = load_rotated(ham["rotated_fcidump"])
    idx = P["order"]
    drv = make_driver(run, a.threads, a.stack_gib)
    mpo = drv.get_qc_mpo(h1e=h1[np.ix_(idx, idx)], g2e=g2[np.ix_(idx, idx, idx, idx)], ecore=ecore, iprint=0)
    t = time.time()
    ket = drv.copy_mps(drv.load_mps(tag="KET"), tag="REPLAY")
    num = drv.expectation(ket, mpo, ket)
    nrm = drv.expectation(ket, drv.get_identity_mpo(), ket)
    last = P["stages"].get("polish") or P["ladder"][-1]
    out = dict(replay_energy=float(num / nrm), norm=float(nrm), source_energy=last["energy"], source_M=last["M"],
               delta_eh=float(num / nrm - last["energy"]), rotated_sha256=ham["rotated_sha256"],
               source_sha256=ham["source_sha256"], bond_dim=int(ket.info.bond_dim), wall_s=time.time() - t)
    json.dump(out, open(os.path.join(run, "replay.json"), "w"), indent=1)
    P["status"] = "replayed" if abs(out["delta_eh"]) < 1e-8 else "replay_mismatch"
    tmp = os.path.join(run, "progress.json.tmp")
    json.dump(P, open(tmp, "w"), indent=1)
    os.replace(tmp, os.path.join(run, "progress.json"))
    print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
