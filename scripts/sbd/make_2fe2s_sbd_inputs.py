"""Inputs for validating the RIKEN SBD eigensolver against the 2Fe-2S product-space truth curve.

Reproduces the exact string sets of Stage A (scripts/server/fe2s_exact_truncation.py): the same
natural orbitals (no_basis.npz) and the top-N alpha strings by the exact natural-orbital marginal
(marginals.npy row 1, stable sort). Writes, into --out:

  fcidump_2fe2s_no.txt   tracker Hamiltonian rotated to those natural orbitals (FCIDUMP)
  adets_<N>.txt          SBD tensor-product basis strings, one per line, rightmost bit = orbital 1
  manifest.json          hashes, sizes, and the Stage A energies for each N

The beta set equals the alpha set (S x S), as in Stage A, so SBD runs without --bdetfile.

Usage: python make_2fe2s_sbd_inputs.py --stage-a RUN/stage_A --out DIR [--sizes 2000,3000,7000]
"""
import argparse, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "server"))
from fe2s_common import E_HCI, E_HIVQE, E_PHASE_B, load_hamiltonian, rotate, sha256  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage-a", required=True, help="Stage A run directory (no_basis.npz, marginals.npy, progress.json)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--sizes", default="2000,3000,7000")
    a = ap.parse_args()
    from pyscf.fci import cistring
    from pyscf.tools import fcidump

    H = load_hamiltonian()  # hash-checked tracker FCIDUMP (bd6ef317...)
    n, (na, nb) = H["n"], H["nelec"]
    U = np.load(os.path.join(a.stage_a, "no_basis.npz"))["U"]
    marg = np.load(os.path.join(a.stage_a, "marginals.npy"))[1]
    stage = json.load(open(os.path.join(a.stage_a, "progress.json")))["steps"]
    strs = cistring.make_strings(range(n), na)
    assert len(marg) == len(strs)
    os.makedirs(a.out, exist_ok=True)

    h, g = rotate(H, U)
    fpath = os.path.join(a.out, "fcidump_2fe2s_no.txt")
    fcidump.from_integrals(fpath, h, g, n, na + nb, nuc=H["ecore"], ms=0, tol=1e-15, float_format=" %.16g")
    man = dict(source_fcidump=H["path"], source_sha256=H["sha256"], no_basis_sha256=sha256(os.path.join(a.stage_a, "no_basis.npz")),
               marginals_sha256=sha256(os.path.join(a.stage_a, "marginals.npy")), fcidump=fpath,
               fcidump_sha256=sha256(fpath), norb=n, nelec=[na, nb], ecore=H["ecore"],
               references=dict(phase_b_eh=E_PHASE_B, hivqe_eh=E_HIVQE, hci_eh=E_HCI), sets={})
    for N in [int(x) for x in a.sizes.split(",")]:
        sel = np.sort(np.argsort(-marg, kind="stable")[:N])  # identical to Stage A
        lines = [format(int(s), f"0{n}b") for s in strs[sel]]  # MSB first: rightmost character = orbital 1
        assert all(l.count("1") == na for l in lines)
        p = os.path.join(a.out, f"adets_{N}.txt")
        with open(p, "w", newline="\n") as fh:
            fh.write("\n".join(lines) + "\n")
        ref = stage.get(f"natural_{N}", {})
        man["sets"][str(N)] = dict(file=p, sha256=sha256(p), n_strings=N, determinants=N * N,
                                   captured_weight_exact=ref.get("captured_weight_exact"),
                                   stage_a_energy_eh=ref.get("energy_eh"), stage_a_s2=ref.get("s2"),
                                   stage_a_s2_penalty=ref.get("s2_penalty"))
        print(f"N={N}: {p}  Stage A E={ref.get('energy_eh')}", flush=True)
    json.dump(man, open(os.path.join(a.out, "manifest.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
