"""Stage A (ground truth): exact half-string truncation curve from the Phase-B FCI vector.

1. Load the canonical tracker FCIDUMP (hash-checked) and the Phase-B CI vector.
2. Optional: recompute <c|H|c> with PySCF direct_spin1 (provenance).
3. Natural orbitals from the vector's 1-RDM; rotate the vector into the NO basis exactly
   (pyscf.fci.addons.transform_ci) and check the Rayleigh energy is unchanged.
4. Exact alpha/beta half-string marginals in canonical and NO bases -> ideal-sampling coverage.
5. For each N: top-N strings by exact marginal, product space S x S, warm start from the projected
   exact vector, full re-diagonalization. Records projected and re-diagonalized energies.

Answers: the true number of half-strings needed to beat HI-VQE, and what any sampler can supply
at a given shot budget. Resumable per N; results in <run>/progress.json.
"""
import argparse, os, time
import numpy as np

from fe2s_common import (E_PHASE_B, Progress, coverage, gaps, load_hamiltonian, log, peak_rss_gib, rotate,
                         save_vector, sha256, solve_product)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ci", required=True, help="Phase-B fci_ritz_vector.npy")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--sizes", default="2000,3000,4000,5000,6000,7000,8000,10000")
    ap.add_argument("--canonical-sizes", default="3500,7000")
    ap.add_argument("--budget-gib", type=float, default=40.0, help="Davidson subspace memory budget")
    ap.add_argument("--s2shift", type=float, default=0.05, help="spin penalty in the Davidson operator; 0 = physical H")
    ap.add_argument("--tol", type=float, default=1e-5, help="Davidson residual tolerance of the solved operator")
    ap.add_argument("--no-save-vectors", action="store_true", help="do not retain <run>/<basis>_<N>.npz")
    ap.add_argument("--replay", action="store_true",
                    help="after the ladder, replay every retained vector in a fresh process (with --pyscf)")
    ap.add_argument("--verify-energy", action="store_true")
    ap.add_argument("--fcidump", default=None, help="testing only; skips the canonical hash check")
    a = ap.parse_args()
    from pyscf.fci import addons, cistring, direct_spin1

    H = load_hamiltonian(a.fcidump, None) if a.fcidump else load_hamiltonian()
    n, ne = H["n"], H["nelec"]
    P = Progress(a.run_dir)
    run = os.path.abspath(a.run_dir)
    P.d.update(pid=os.getpid(), host=os.uname().nodename, fcidump=H["path"], fcidump_sha256=H["sha256"],
               ci=os.path.abspath(a.ci), status="running")
    P.save()
    ci = np.load(a.ci, mmap_mode="r")
    na = cistring.num_strings(n, ne[0])
    ci = np.asarray(ci, dtype=np.float64).reshape(na, na)
    nrm = float(np.linalg.norm(ci))
    ci = ci / nrm
    strs = cistring.make_strings(range(n), ne[0])

    if "input" not in P.d["steps"]:
        rec = dict(ci_sha256=sha256(a.ci), ci_norm=nrm, shape=list(ci.shape))
        if a.verify_energy:
            t = time.time()
            e = direct_spin1.energy(H["h1"], H["eri"], ci, n, ne) + H["ecore"]
            rec.update(rayleigh_energy_eh=float(e), verify_s=time.time() - t, delta_vs_phase_b=float(e - E_PHASE_B))
            log(f"Rayleigh energy {e:.12f}")
            if not a.fcidump and abs(e - E_PHASE_B) > 1e-7:
                P.d["status"] = "failed_input_energy"; P.d["steps"]["input_failed"] = rec; P.save()
                raise SystemExit(f"CI vector energy {e} does not match Phase B {E_PHASE_B}")
        P.d["steps"]["input"] = rec; P.save()

    nopath = os.path.join(run, "no_basis.npz")
    if "natural" not in P.d["steps"]:
        t = time.time()
        da, db = direct_spin1.make_rdm1s(ci, n, ne)
        gam = (da + db) / 2
        w, v = np.linalg.eigh(gam)
        o = np.argsort(-w)
        U, occ = v[:, o], w[o]
        ci_no = addons.transform_ci(ci, ne, U)
        np.save(os.path.join(run, "ci_no.npy"), ci_no)
        np.savez(nopath, U=U, occ=occ)
        rec = dict(occupations_per_spin=occ.tolist(), wall_s=time.time() - t, norm_after=float(np.linalg.norm(ci_no)))
        if a.verify_energy:
            h, g = rotate(H, U)
            rec["rayleigh_energy_no_basis_eh"] = float(direct_spin1.energy(h, g, ci_no, n, ne) + H["ecore"])
        P.d["steps"]["natural"] = rec; P.d["peak_rss_gib"] = peak_rss_gib(); P.save()
        log("natural orbitals", np.round(occ, 4))
    U = np.load(nopath)["U"]
    ci_no = np.load(os.path.join(run, "ci_no.npy"))

    marg = {}
    for basis, vec in (("canonical", ci), ("natural", ci_no)):
        pa = (vec ** 2).sum(1); pb = (vec ** 2).sum(0)
        marg[basis] = (pa + pb) / 2
    if "coverage" not in P.d["steps"]:
        P.d["steps"]["coverage"] = {b: coverage(v) for b, v in (("canonical", ci), ("natural", ci_no))}; P.save()
        np.save(os.path.join(run, "marginals.npy"), np.stack([marg["canonical"], marg["natural"]]))

    jobs = [("natural", int(x)) for x in a.sizes.split(",") if x] + \
           [("canonical", int(x)) for x in a.canonical_sizes.split(",") if x]
    ham = {"natural": rotate(H, U), "canonical": (H["h1"], H["eri"])}
    vecs = {"natural": ci_no, "canonical": ci}
    for basis, N in jobs:
        key = f"{basis}_{N}"
        if key in P.d["steps"] or N > na:
            continue
        order = np.argsort(-marg[basis], kind="stable")[:N]
        sel = np.sort(order)
        S = strs[sel]
        C0 = vecs[basis][np.ix_(sel, sel)]
        log(f"{key}: dim {N * N:,}, captured weight {float((C0 ** 2).sum()):.6f}")
        h, g = ham[basis]
        _, c, rec = solve_product(h, g, H, S, C0=C0, budget_gib=a.budget_gib, s2shift=a.s2shift, tol=a.tol)
        rec.update(basis=basis, captured_weight_exact=float((C0 ** 2).sum()))
        if rec["projected_guess_energy_eh"] is not None:
            rec.update({f"projected_{k}": v for k, v in gaps(rec["projected_guess_energy_eh"]).items()})
        if not a.no_save_vectors:
            rec["vector"] = save_vector(os.path.join(run, f"{key}.npz"), U if basis == "natural" else np.eye(n),
                                        S, c, rec, H)
        P.d["steps"][key] = rec; P.d["peak_rss_gib"] = peak_rss_gib(); P.save()
        log(f"{key}: E={rec['energy_eh']:.10f} S2={rec['s2']:.2e} r_phys={rec['physical_residual']:.2e} "
            f"gap_PB={rec['gap_to_phase_b_meh']:.3f} mEh "
            f"gap_HIVQE={rec['gap_to_hivqe_meh']:.3f} mEh  t={rec['davidson_s']:.0f}s rss={rec['peak_rss_gib']:.1f}GiB")
    P.d["status"] = "complete"; P.save()
    log("complete")
    vecs = [os.path.join(run, f"{b}_{N}.npz") for b, N in jobs]
    vecs = [v for v in vecs if os.path.exists(v)]
    if a.replay and vecs:
        import subprocess, sys
        cmd = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fe2s_replay_vector.py"),
               *vecs, "--pyscf"] + (["--fcidump", a.fcidump] if a.fcidump else [])
        P.d["replay_returncode"] = subprocess.run(cmd).returncode; P.save()


if __name__ == "__main__":
    main()
