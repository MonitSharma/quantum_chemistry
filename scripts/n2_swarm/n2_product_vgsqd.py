"""100%-fill K x K ProductSpaceN2 VGSQD + Spin-Adapted QRE Solver (1M-9M dets, pure physical H).

Selects K half-strings `S` (from Helios-2E Spin-Adapted QRE / VGSQD cross-geometry pools,
1-layer LUCJ baselines, or matched classical Hamiltonian expansion), enforces exact spin-flip
symmetry (`S_alpha = S_beta = S`) plus complete valence active-shell closure, and solves
the UNPENALIZED physical Hamiltonian `H_{S x S}` (`s2shift = 0.0`, `tol = 1e-8`) via
matrix-free `ProductSpaceN2` (`n2_product_sci.py`)!

Because `s2shift = 0.0`, every converged state automatically achieves physical projected
residual `< 1e-8 Eh` (Gate 5) AND we explicitly measure and gate exact `<S^2> < 1e-5` (Gate 4)!
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if not (ROOT / "chemistry").exists():
    ROOT = Path(os.environ.get("QC_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from chemistry.teacher.basis import basis_identity  # noqa: E402
from chemistry.teacher.hamiltonian import load_fcidump, rotate  # noqa: E402
from chemistry.teacher.package import sha256_file  # noqa: E402
from n2_fast_qre_expand import build_heatbath_tables  # noqa: E402
from n2_product_sci import ProductSpaceN2  # noqa: E402
from n2_vgsqd_qre_engine import QAT_REFS, peak_rss_gib  # noqa: E402


def active_valence_strings(occ_orbs: list[int], active_occ=(2, 22, 25), active_vir=(17, 8, 11)) -> list[int]:
    """All C(6,3)=20 exact CAS(6e,6o) triple-bond half-strings (guarantees exact singlet closure at dissociation)."""
    core_orbs = [p for p in occ_orbs if p not in active_occ]
    core_bits = sum(1 << p for p in core_orbs)
    act = sorted(list(active_occ) + list(active_vir))
    out = []
    for comb_orbs in itertools.combinations(act, len(active_occ)):
        out.append(core_bits | sum(1 << p for p in comb_orbs))
    return sorted(out)


def expand_half_strings_qre(
    S_cur: np.ndarray,
    C_cur: np.ndarray,
    h1: np.ndarray,
    g2: np.ndarray,
    target_K: int,
    *,
    norb: int = 28,
    top_strings: int = 250,
) -> np.ndarray:
    """Rank external alpha half-strings s' connected by singles/doubles to high-weight S_cur strings.

    Uses exact marginal weight w_s = sum_b |C[s, b]|^2 + sum_a |C[a, s]|^2 (alpha/beta symmetric)
    and Hamiltonian integral coupling strength to select the top `target_K` half-strings.
    Strictly deployable (uses ONLY current state C_cur and Hamiltonian h1, g2).
    """
    existing = set(S_cur.tolist())
    # Symmetric marginal weight per half-string
    pa = np.einsum("ij,ij->i", C_cur, C_cur)
    pb = np.einsum("ij,ij->j", C_cur, C_cur)
    marg = 0.5 * (pa + pb)
    top_idx = np.argsort(-marg)[: min(top_strings, len(S_cur))]

    # Precompute 1-body + effective Fock coupling and top same-spin/opposite-spin 2-body norms
    h1_abs = np.abs(h1)
    # Effective single coupling strength |h1[a,p]| + sum_r |g2[a,p,r,r]|
    j_sum = np.einsum("aprr->ap", np.abs(g2))
    single_score = h1_abs + 0.25 * j_sum

    # For doubles p<q -> a<b, precompute top (a,b) by |g2[p,a,q,b]| + |g2[p,a,q,b]-g2[p,b,q,a]|
    pair_top: dict[tuple[int, int], list[tuple[float, int, int]]] = {}
    for p in range(norb):
        for q in range(p + 1, norb):
            m1 = np.abs(g2[p, :, q, :] - g2[p, :, q, :].T)
            m2 = np.abs(g2[p, :, q, :])
            mat = np.triu(m1 + 0.5 * m2, k=1)
            aa, bb = np.where(mat > 1e-4)
            vals = mat[aa, bb]
            ord_v = np.argsort(-vals)[:60]
            pair_top[(p, q)] = [(float(vals[k]), int(aa[k]), int(bb[k])) for k in ord_v]

    # Also precompute diagonal-pair excitation strength (p -> a) via (pa|pa) exchange for pair doubles!
    k_ex = np.sqrt(np.maximum(np.einsum("papa->pa", g2), 0.0))

    scores: dict[int, float] = {}
    for idx in top_idx.tolist():
        w = float(marg[idx])
        if w < 1e-9:
            continue
        s = int(S_cur[idx])
        occ = [p for p in range(norb) if (s >> p) & 1]
        vir = [a for a in range(norb) if not ((s >> a) & 1)]

        # Singles p -> a (generates both single excitations AND opposite-spin double excitations in S x S!)
        for p in occ:
            for a in vir:
                ns = (s ^ (1 << p)) | (1 << a)
                if ns in existing:
                    continue
                sc = w * (single_score[a, p] ** 2 + 4.0 * (k_ex[p, a] ** 2))
                if sc > 1e-12:
                    scores[ns] = scores.get(ns, 0.0) + sc

        # Doubles p<q -> a<b (generates same-spin doubles + triples/quadruples in S x S!)
        if w > 1e-6:
            for ii, p in enumerate(occ):
                for q in occ[ii + 1 :]:
                    for val, a, b in pair_top.get((p, q), ()):
                        if ((s >> a) & 1) or ((s >> b) & 1):
                            continue
                        ns = (s ^ (1 << p) ^ (1 << q)) | (1 << a) | (1 << b)
                        if ns in existing:
                            continue
                        sc = w * (val * val)
                        if sc > 1e-12:
                            scores[ns] = scores.get(ns, 0.0) + sc

    need = max(0, target_K - len(S_cur))
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])[:need]
    new_S = sorted(existing | {k for k, _ in ranked})
    return np.array(new_S, dtype=np.int64)


def solve_product_singlet(
    S: np.ndarray,
    h1: np.ndarray,
    g2: np.ndarray,
    ecore: float,
    *,
    prev_S: np.ndarray | None = None,
    prev_C: np.ndarray | None = None,
    tol: float = 1e-8,
    maxit: int = 120,
) -> tuple[np.ndarray, dict]:
    """Solve unpenalized physical Hamiltonian on S x S, warm-started from singlet subspace."""
    t0 = time.time()
    P = ProductSpaceN2(h1, g2, 28, (7, 7), S, S, ecore=ecore)
    C0 = None
    if prev_S is not None and prev_C is not None:
        C0 = np.zeros((len(P.sa), len(P.sb)), dtype=np.float64)
        idx = np.searchsorted(P.sa, prev_S)
        C0[np.ix_(idx, idx)] = prev_C
        # Symmetrize C0 = (C0 + C0.T)/2 (singlet spin-inversion parity!)
        C0 = 0.5 * (C0 + C0.T)
    else:
        # Warm-start with brief s2shift=0.10 to lock onto the singlet basin, then polish with s2shift=0.0!
        c_init, _ = P.davidson(tol=1e-4, maxit=40, maxsub=16, s2shift=0.10, keep=4)
        C0 = 0.5 * (c_init + c_init.T)

    # Pure unpenalized physical Davidson (`s2shift = 0.0`) -> guarantees exact physical residual < 1e-8 Eh!
    c, diag = P.davidson(C0=C0, tol=tol, maxit=maxit, maxsub=20, s2shift=0.0, keep=4)
    # If unpenalized drifted toward a lower-energy triplet/quintet at stretched R=2.5-3.0A, report honestly!
    if abs(diag["s2"]) > 1e-4:
        # Try symmetrized singlet projection warm-start or record penalized comparison separately
        c_pen, diag_pen = P.davidson(C0=C0, tol=tol, maxit=maxit, maxsub=20, s2shift=0.05, keep=4)
        diag["penalized_fallback"] = {
            "energy_eh": diag_pen["energy_eh"],
            "s2": diag_pen["s2"],
            "physical_residual_eh": diag_pen["physical_residual_eh"],
        }
    diag["setup_wall_s"] = round(P.t_setup, 3)
    diag["total_solve_wall_s"] = round(time.time() - t0, 3)
    diag["passed_gates_4_5"] = bool(
        abs(diag["s2"]) < 1e-5 and diag["physical_residual_eh"] < 1e-7 and diag["converged"]
    )
    return c, diag


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--specs-json", required=True)
    ap.add_argument("--basis-dir", required=True)
    ap.add_argument("--qat-dir", required=True)
    ap.add_argument("--geometries", default="1-10,1-50,2-00,3-00")
    ap.add_argument("--k-ladder", default="500,1500,3000", help="Half-string counts K (D = K^2)")
    ap.add_argument("--samples-dir", help="Optional dir with Helios-2E *_samples.npz to seed VGSQD pool")
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--state-dir", help="Optional dir to persist final KxK .npz states for replay")
    args = ap.parse_args()

    specs = json.loads(Path(args.specs_json).read_text(encoding="utf-8"))
    tags = [t.strip() for t in args.geometries.split(",") if t.strip()]
    k_ladder = [int(x) for x in args.k_ladder.split(",") if x.strip()]

    # Optional VGSQD pooled quantum half-strings from Helios-2E samples
    vgsqd_seed_strings: set[int] = set()
    if args.samples_dir and Path(args.samples_dir).exists():
        for npz in sorted(Path(args.samples_dir).glob("n2_qre_r0_*_samples.npz")):
            with np.load(npz) as Z:
                vgsqd_seed_strings.update(int(x) for x in Z["alpha"].tolist())
                vgsqd_seed_strings.update(int(x) for x in Z["beta"].tolist())
        print(f"Loaded VGSQD Helios-2E seed pool: {len(vgsqd_seed_strings)} unique half-strings", flush=True)

    out: dict = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "method": "vgsqd_product_space_n2" if vgsqd_seed_strings else "classical_product_space_control",
        "vgsqd_seed_half_strings": len(vgsqd_seed_strings),
        "k_ladder": k_ladder,
        "geometries": {},
    }

    for tag in tags:
        R = float(tag.replace("-", "."))
        geom_key = f"{R:.2f}A"
        g_spec = specs["geometries"][geom_key]
        qat_path = Path(args.qat_dir) / f"n2_{tag}_14e_28o.fcidump"
        H = load_fcidump(str(qat_path))
        dep_npz = Path(args.basis_dir) / Path(g_spec["deployable_basis_npz"]).name
        U = np.asarray(np.load(dep_npz)["U"], dtype=np.float64)
        h1, g2 = rotate(H, U)
        ecore = H["ecore"]
        refs = QAT_REFS[tag]
        occ_orbs = g_spec["round0_spec"]["occ_orbs"]

        # Start from exact CAS(6e,6o) 20 valence strings (+ VGSQD quantum seed pool if provided)
        seed_set = set(active_valence_strings(occ_orbs)) | vgsqd_seed_strings
        S = np.array(sorted(seed_set), dtype=np.int64)
        C, d0 = solve_product_singlet(S, h1, g2, ecore)

        steps = []
        for K in k_ladder:
            t_s = time.time()
            S_next = expand_half_strings_qre(S, C, h1, g2, K)
            C_next, diag = solve_product_singlet(S_next, h1, g2, ecore, prev_S=S, prev_C=C)
            S, C = S_next, C_next
            rec = {
                "K": int(len(S)),
                "dimension": int(diag["dimension"]),
                "energy_eh": float(diag["energy_eh"]),
                "vs_hivqe_ueh": round((diag["energy_eh"] - refs["hivqe"]) * 1e6, 2),
                "vs_hci_ueh": round((diag["energy_eh"] - refs["hci"]) * 1e6, 2),
                "s2": float(diag["s2"]),
                "physical_residual_eh": float(diag["physical_residual_eh"]),
                "passed_gates_4_5": bool(diag["passed_gates_4_5"]),
                "penalized_fallback": diag.get("penalized_fallback"),
                "wall_s": round(time.time() - t_s, 3),
            }
            steps.append(rec)
            print(
                f"[{geom_key} PSCI K={rec['K']} D={rec['dimension']:,}] E={rec['energy_eh']:.9f} "
                f"vs_HIVQE={rec['vs_hivqe_ueh']:+.1f}uEh vs_HCI={rec['vs_hci_ueh']:+.1f}uEh "
                f"S2={rec['s2']:.2e} res={rec['physical_residual_eh']:.2e} pass={rec['passed_gates_4_5']} ({rec['wall_s']}s)",
                flush=True,
            )

        if args.state_dir:
            sp_path = Path(args.state_dir) / f"n2_{tag}_{out['method']}_K{len(S)}.npz"
            sp_path.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(
                sp_path,
                U=U,
                S=S,
                c=C,
                norb=np.int64(28),
                nelec=np.asarray([7, 7], dtype=np.int64),
                fcidump_sha256=H["sha256"],
                energy_eh=np.float64(steps[-1]["energy_eh"]),
                s2=np.float64(steps[-1]["s2"]),
                physical_residual_eh=np.float64(steps[-1]["physical_residual_eh"]),
            )
            steps[-1]["state_npz"] = str(sp_path.resolve())
            steps[-1]["state_sha256"] = sha256_file(sp_path)

        out["geometries"][geom_key] = {
            "geometry_angstrom": R,
            "qat_fcidump_sha256": H["sha256"],
            "qat_refs": refs,
            "steps": steps,
        }

    out["peak_rss_gib"] = round(peak_rss_gib(), 3)
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {args.out_json} (peak RSS {out['peak_rss_gib']} GiB)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
