"""Unpenalized product-space reference for the SBD validation (lowest eigenvalue of H in S x S).

Stage A reports <H> of an S^2-penalized eigenvector; SBD returns the lowest eigenvalue of H itself.
This rebuilds the same S x S space with the project's product-space solver and no penalty, warm-
started from the exact projected Phase-B vector, so SBD can be compared like for like.

Usage: python psci_reference_2fe2s.py --stage-a RUN/stage_A --sbd-inputs DIR --sizes 2000,3000,7000
"""
import argparse, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "server"))
from fe2s_common import load_hamiltonian, rotate, solve_product  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage-a", required=True)
    ap.add_argument("--sbd-inputs", required=True)
    ap.add_argument("--sizes", default="2000,3000,7000")
    ap.add_argument("--budget-gib", type=float, default=30.0)
    ap.add_argument("--tol", type=float, default=1e-6)
    a = ap.parse_args()
    from pyscf.fci import cistring

    H = load_hamiltonian()
    n, (na, _) = H["n"], H["nelec"]
    U = np.load(os.path.join(a.stage_a, "no_basis.npz"))["U"]
    marg = np.load(os.path.join(a.stage_a, "marginals.npy"))[1]
    ci_no = np.load(os.path.join(a.stage_a, "ci_no.npy"), mmap_mode="r")
    strs = cistring.make_strings(range(n), na)
    h, g = rotate(H, U)
    out_path = os.path.join(a.sbd_inputs, "psci_unpenalized.json")
    out = json.load(open(out_path)) if os.path.exists(out_path) else {}
    for N in [int(x) for x in a.sizes.split(",")]:
        if str(N) in out:
            continue
        sel = np.sort(np.argsort(-marg, kind="stable")[:N])
        C0 = np.asarray(ci_no[np.ix_(sel, sel)])
        _, c, rec = solve_product(h, g, H, strs[sel], C0=C0, budget_gib=a.budget_gib, tol=a.tol, s2shift=0.0)
        out[str(N)] = rec
        json.dump(out, open(out_path, "w"), indent=1)
        print(f"N={N}: unpenalized E={rec['energy_eh']:.12f} S2={rec['s2']:.3e} t={rec['davidson_s']:.0f}s", flush=True)


if __name__ == "__main__":
    main()
