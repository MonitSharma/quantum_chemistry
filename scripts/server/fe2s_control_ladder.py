"""Stage B (classical control, no reference-vector knowledge): iterated natural-orbital ladder.

start   ER-localized orbitals, <=1 ligand hole (2,352 half-strings), or canonical:N for testing.
step k  natural orbitals of the previous solution; half-strings ranked by independent-NO
        likelihood; top N_k; warm start = previous solution rotated exactly into the new basis
        and projected; full re-diagonalization in S x S.

This is the matched classical pipeline any quantum-seeded entry must be compared against, and a
classical upper-bound ladder in its own right. Resumable per step; results in <run>/progress.json.
"""
import argparse, itertools, os, sys
import numpy as np

from fe2s_common import HERE, Progress, load_hamiltonian, log, peak_rss_gib, rdm1, rotate, save_vector, solve_product

sys.path.insert(0, os.path.join(HERE, "..", "product_space_sci"))
from er_localize import er_localize  # noqa: E402


def holes_strings(g, n, max_holes=1):
    J = np.array([g[i, i, i, i] for i in range(n)])
    D = [i for i in range(n) if J[i] > 0.6]; L = [i for i in range(n) if J[i] < 0.6]
    if len(D) != 10 or len(L) != 10:
        raise SystemExit(f"unexpected Fe-3d/S-3p split: {D} {L}")
    return np.array(sorted(sum(1 << k for k in lo + do) for hh in range(max_holes + 1)
                           for lo in itertools.combinations(L, 10 - hh)
                           for do in itertools.combinations(D, 5 + hh)), np.int64)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--sizes", default="3500,5000,7000,9000")
    ap.add_argument("--start", default="holes1")
    ap.add_argument("--budget-gib", type=float, default=40.0)
    ap.add_argument("--fcidump", default=None, help="testing only; skips the canonical hash check")
    a = ap.parse_args()
    from pyscf.fci import addons, cistring

    H = load_hamiltonian(a.fcidump, None) if a.fcidump else load_hamiltonian()
    n, ne = H["n"], H["nelec"]
    run = os.path.abspath(a.run_dir)
    P = Progress(run)
    P.d.update(pid=os.getpid(), host=os.uname().nodename, fcidump=H["path"], fcidump_sha256=H["sha256"],
               status="running", start=a.start)
    P.save()
    allS = cistring.make_strings(range(n), ne[0])
    pos = {int(s): i for i, s in enumerate(allS)}
    bits = ((allS[:, None] >> np.arange(n)) & 1).astype(float)

    def save(tag, U, S, c, rec):
        rec["vector"] = save_vector(os.path.join(run, f"{tag}.npz"), U, S, c, rec, H)
        P.d["steps"][tag] = rec; P.d["peak_rss_gib"] = peak_rss_gib(); P.save()
        log(f"{tag}: N={rec['n_strings']} E={rec['energy_eh']:.10f} S2={rec['s2']:.2e} "
            f"r_phys={rec['physical_residual']:.2e} "
            f"gap_PB={rec['gap_to_phase_b_meh']:.3f} mEh gap_HIVQE={rec['gap_to_hivqe_meh']:.3f} mEh "
            f"t={rec['davidson_s']:.0f}s rss={rec['peak_rss_gib']:.1f}GiB")

    tags = ["start"] + [f"no_{N}" for N in (int(x) for x in a.sizes.split(","))]
    if "start" not in P.d["steps"]:
        if a.start == "holes1":
            U = er_localize(H["eri"])
            h, g = rotate(H, U)
            S = holes_strings(g, n, 1)
        else:
            N0 = int(a.start.split(":")[1])
            U = np.eye(n)
            f = np.diag(H["h1"] + sum(2 * H["eri"][:, :, k, k] - H["eri"][:, k, k, :] for k in range(ne[0])))
            S = np.sort(allS[np.argsort(bits @ f, kind="stable")[:N0]])
            h, g = H["h1"], H["eri"]
        _, c, rec = solve_product(h, g, H, S, budget_gib=a.budget_gib)
        save("start", U, S, c, dict(rec, basis=a.start))

    prev = "start"
    for tag in tags[1:]:
        N = int(tag.split("_")[1])
        if tag in P.d["steps"]:
            prev = tag
            continue
        Z = np.load(os.path.join(run, f"{prev}.npz"))
        Up, Sp, cp = Z["U"], Z["S"], Z["c"]
        h, g = rotate(H, Up)
        from psci import ProductSpace
        Pp = ProductSpace(h, g, n, ne, Sp, Sp, ecore=H["ecore"])
        ga, gb = rdm1(Pp, cp)
        del Pp
        gam = (ga + gb) / 2; gam = (gam + gam.T) / 2
        w, v = np.linalg.eigh(gam); o = np.argsort(-w); w, v = w[o], v[:, o]
        U = Up @ v
        occ = np.clip(w, 1e-12, 1 - 1e-12)
        score = bits @ np.log(occ) + (1 - bits) @ np.log(1 - occ)
        sel = np.sort(np.argsort(-score, kind="stable")[:N])
        S = allS[sel]
        full = np.zeros((len(allS), len(allS)))
        ip = np.array([pos[int(s)] for s in Sp])
        full[np.ix_(ip, ip)] = cp
        full = addons.transform_ci(full, ne, v)  # previous basis -> new NO basis
        C0 = full[np.ix_(sel, sel)]
        del full
        h, g = rotate(H, U)
        _, c, rec = solve_product(h, g, H, S, C0=C0, budget_gib=a.budget_gib)
        rec.update(basis="natural orbitals of previous step", occupations_per_spin=w.tolist())
        save(tag, U, S, c, rec)
        prev = tag
    P.d["status"] = "complete"; P.save()
    log("complete")


if __name__ == "__main__":
    main()
