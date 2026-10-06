"""E6: compactness of the E3 DMRG singlets in each orbital basis.

Loads the final SU2 MPS of each E3 basis and enumerates the configuration
state functions with |c| above a cutoff. The captured weight sum(c^2) and the
count show how many spin-adapted configurations a selected-space method would
need for a given fidelity in that basis. Configurations are reported with
occupation codes 0 / + / - / 2 in the basis's DMRG site order.

Usage: python e6_csf_compactness.py [--bases localized_fiedler,canonical_fiedler,...] [--cutoffs 0.05,0.02,0.01]
"""
import argparse
import time

import numpy as np
from pyblock2.driver.core import DMRGDriver, SymmetryTypes

from common import NELEC, NORB, RESULTS, environment, peak_rss_gib, write_json

CODE = "0+-2"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bases", default="localized_fiedler,canonical_fiedler,canonical,uno_fiedler")
    ap.add_argument("--cutoffs", default="0.05,0.02,0.01,0.005")
    ap.add_argument("--threads", type=int, default=20)
    args = ap.parse_args()
    t0 = time.time()
    out = {"experiment": "E6 CSF compactness", "bases": {}}
    for name in args.bases.split(","):
        meta = __import__("json").load(open(RESULTS / f"e3_dmrg_{name}.json"))
        driver = DMRGDriver(scratch=f"/root/fe4s4/scratch_{name}", symm_type=SymmetryTypes.SU2,
                            n_threads=args.threads, stack_mem=int(4 * 2**30))
        driver.initialize_system(n_sites=NORB, n_elec=NELEC, spin=0, orb_sym=[0] * NORB)
        ket = driver.load_mps("KET")
        rows = []
        for cut in [float(c) for c in args.cutoffs.split(",")]:
            ts = time.time()
            csfs, coefs = driver.get_csf_coefficients(ket, cutoff=cut, max_print=0, iprint=0)
            coefs = np.asarray(coefs)
            w = np.sort(coefs**2)[::-1]
            rows.append({"cutoff": cut, "n_csf": int(len(coefs)), "captured_weight": float(w.sum()),
                         "top_weights": w[:10].round(5), "seconds": round(time.time() - ts, 1)})
            print(f"[{name}] |c|>{cut}: {len(coefs)} CSFs, weight {w.sum():.4f}, t={rows[-1]['seconds']}s",
                  flush=True)
            if cut == float(args.cutoffs.split(",")[0]):
                top = np.argsort(-np.abs(coefs))[:5]
                leading = [{"coef": float(coefs[i]), "config": "".join(CODE[int(x)] for x in csfs[i])}
                           for i in top]
        out["bases"][name] = {"M": meta["stages"][-1]["M"], "energy": meta["stages"][-1]["energy"],
                              "rows": rows, "leading_csfs": leading}
        write_json("e6_csf_compactness.json", out)
    out.update({"seconds_total": round(time.time() - t0, 1), "peak_rss_gib": peak_rss_gib(),
                "environment": environment()})
    print(write_json("e6_csf_compactness.json", out))


if __name__ == "__main__":
    main()
