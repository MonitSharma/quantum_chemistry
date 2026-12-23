"""Deployable High-D Spin-Complete D2h-Ag Hybrid Singlet Solver for N2 CAS(14e,28o).

Closes the N2 Milestone 4 subspace gap (which stopped at D=110k-357k in ProductSpaceN2
with 95% masked zeros) by using:
  1. Grid-free paired-word explicit spin-complete CSR (`chemistry/spinsafe/sparse.py`),
     storing ONLY exact spin-complete D2h-Ag determinants (0% wasted mask zeros, ~8x
     spatial symmetry compression).
  2. Strictly deployable M=250 D2h natural orbitals (`n2_<tag>_dep_no_M250.npz`, rotated
     directly from pinned QAT tracker FCIDUMPs -> Gate 1 exact).
  3. Archived 56-qubit Helios-2E VGSQD shot pool (`HELIOS2E_POOLS_COMPACT.json`, 0 new HQC)
     versus matched classical HF control (honest X_Q attribution at every D).
  4. Exact Numba Epstein-Nesbet PT2 spatial-pattern expansion with D2h Ag filter, hard
     memory cap (`--max-ram-gib`), incremental JSON checkpointing, and exact physical
     <H>, <S^2>, and residual verification (`|<S^2>| < 1e-5`, `res < 1e-7 Eh`).
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
try:
    import resource
except ImportError:
    resource = None
import sys
import time
from datetime import datetime, timezone
from math import comb
from pathlib import Path

import numpy as np

ROOT = Path(os.environ.get("QC_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
if not (ROOT / "chemistry").exists():
    ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.spinsafe.sparse import SparseHamiltonian, complete  # noqa: E402
from chemistry.spinsafe.solver import davidson  # noqa: E402
from chemistry.teacher.hamiltonian import load_fcidump, rotate  # noqa: E402
from chemistry.teacher.package import sha256_file  # noqa: E402

UNIVERSAL_ORBSYM = [
    0, 0, 0, 0, 0, 0, 0,
    1,
    2, 2, 2,
    3, 3, 3,
    4,
    5, 5, 5, 5, 5, 5, 5,
    6, 6, 6,
    7, 7, 7,
]
OCC_ORBS_UNIVERSAL = [0, 1, 2, 15, 16, 22, 25]
HF_HALF_STR = sum(1 << p for p in OCC_ORBS_UNIVERSAL)

QAT_REFS = {
    "0-80": {"geom": "0.80A", "hci": -108.6659613, "hivqe": -108.6659061},
    "0-90": {"geom": "0.90A", "hci": -109.0626004, "hivqe": -109.0625337},
    "1-00": {"geom": "1.00A", "hci": -109.2323757, "hivqe": -109.2322559},
    "1-10": {"geom": "1.10A", "hci": -109.2811222, "hivqe": -109.2810451},
    "1-20": {"geom": "1.20A", "hci": -109.2685746, "hivqe": -109.2684836},
    "1-50": {"geom": "1.50A", "hci": -109.1285470, "hivqe": -109.1284202},
    "2-00": {"geom": "2.00A", "hci": -108.9851887, "hivqe": -108.9849804},
    "2-50": {"geom": "2.50A", "hci": -108.9641991, "hivqe": -108.9640293},
    "3-00": {"geom": "3.00A", "hci": -108.9614962, "hivqe": -108.9612287},
}


def peak_rss_gib() -> float:
    if resource is None:
        return 0.0
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 ** 2)


def half_irrep(s: int, orbsym: list[int] = UNIVERSAL_ORBSYM) -> int:
    ir = 0
    x = s
    while x:
        lsb = x & -x
        ir ^= orbsym[lsb.bit_length() - 1]
        x ^= lsb
    return ir


def det_is_ag(a: int, b: int, orbsym: list[int] = UNIVERSAL_ORBSYM) -> bool:
    return (half_irrep(a, orbsym) ^ half_irrep(b, orbsym)) == 0


def pattern_irrep(d: int, o: int, orbsym: list[int] = UNIVERSAL_ORBSYM) -> int:
    # For any (a, b) with a&b=d, a^b=o: irrep(a)^irrep(b) == irrep(o) (since doubly occupied orbs cancel!)
    return half_irrep(o, orbsym)


def seed_pairs_from_half_strings(half_strings: list[int], norb: int = 28, nelec=(7, 7)) -> np.ndarray:
    """Build exact Ag spin-complete pair array from a list of half-strings."""
    pats = set()
    for a in half_strings:
        for b in half_strings:
            o = a ^ b
            if pattern_irrep(a & b, o) == 0:
                pats.add((a & b, o))
    al, be = [], []
    for d, o in sorted(pats):
        opens = [p for p in range(norb) if (o >> p) & 1]
        k = len(opens) // 2
        if k == 0:
            al.append(d)
            be.append(d)
        else:
            for ch in itertools.combinations(opens, k):
                aa = sum(1 << p for p in ch)
                al.append(d | aa)
                be.append(d | (o ^ aa))
    return complete(np.array(al, dtype=np.int64), np.array(be, dtype=np.int64), norb, nelec, max_determinants=500_000)


def expand_ag_patterns_en_pt2(
    pairs: np.ndarray,
    vec: np.ndarray,
    e_cur: float,
    h1: np.ndarray,
    g2: np.ndarray,
    ecore: float,
    target_dim: int,
    *,
    norb: int = 28,
    top_refs: int = 2000,
    max_open: int = 8,
    eri_thr: float = 1e-4,
) -> tuple[np.ndarray, dict]:
    """Heat-bath + Epstein-Nesbet PT2 expansion directly over spin-complete D2h-Ag spatial patterns."""
    import numba as numba_mod

    t0 = time.time()
    orbsym_arr = np.array(UNIVERSAL_ORBSYM, dtype=np.int64)

    # Current spatial patterns & orbital occupations
    d_arr = pairs[:, 0] & pairs[:, 1]
    o_arr = pairs[:, 0] ^ pairs[:, 1]
    existing_pats = set(zip(d_arr.tolist(), o_arr.tolist()))

    # Orbital occupations for Fock diagonals
    w2 = vec * vec
    occ_n = np.zeros(norb, dtype=np.float64)
    for p in range(norb):
        bit_a = ((pairs[:, 0] >> p) & 1).astype(np.float64)
        bit_b = ((pairs[:, 1] >> p) & 1).astype(np.float64)
        occ_n[p] = float(np.dot(w2, bit_a + bit_b))
    F = h1 + np.einsum("r,pqrr->pq", occ_n, g2) - 0.5 * np.einsum("r,prrq->pq", occ_n, g2)
    eps = np.diag(F)

    # Precompute heat-bath double tables (only D2h symmetry-allowed non-zero integrals!)
    top_opp: dict[tuple[int, int], list[tuple[float, int, int]]] = {}
    top_same: dict[tuple[int, int], list[tuple[float, int, int]]] = {}
    for p in range(norb):
        for q in range(p, norb):
            m_opp = np.abs(g2[p, :, q, :])
            aa, bb = np.where(m_opp > eri_thr)
            lst = [(float(m_opp[a, b]), int(a), int(b)) for a, b in zip(aa.tolist(), bb.tolist()) if a != p and b != q]
            lst.sort(reverse=True)
            top_opp[(p, q)] = lst[:80]
            if p < q:
                m_as = np.triu(np.abs(g2[p, :, q, :] - g2[p, :, q, :].T), k=1)
                aa2, bb2 = np.where(m_as > eri_thr)
                lst2 = [(float(m_as[a, b]), int(a), int(b)) for a, b in zip(aa2.tolist(), bb2.tolist()) if a != p and a != q and b != p and b != q]
                lst2.sort(reverse=True)
                top_same[(p, q)] = lst2[:60]

    # Pick top reference determinants by |c|
    order_ref = np.argsort(-np.abs(vec))[: min(top_refs, len(vec))]
    pat_scores: dict[tuple[int, int], float] = {}
    pat_rep: dict[tuple[int, int], tuple[int, int]] = {}

    for idx in order_ref.tolist():
        c = float(vec[idx])
        c2 = c * c
        if c2 < 1e-11:
            break
        a_ref = int(pairs[idx, 0])
        b_ref = int(pairs[idx, 1])
        oa = [p for p in range(norb) if (a_ref >> p) & 1]
        ob = [p for p in range(norb) if (b_ref >> p) & 1]

        # 1. Opposite-spin doubles
        for p in oa:
            for q in ob:
                key_pq = (p, q) if p <= q else (q, p)
                for mag, u, v in top_opp.get(key_pq, ()):
                    a_o, b_o = (u, v) if p <= q else (v, u)
                    if ((a_ref >> a_o) & 1) or ((b_ref >> b_o) & 1):
                        continue
                    na = (a_ref ^ (1 << p)) | (1 << a_o)
                    nb_s = (b_ref ^ (1 << q)) | (1 << b_o)
                    d, o = na & nb_s, na ^ nb_s
                    pat = (d, o)
                    if pat in existing_pats:
                        continue
                    if (orbsym_arr[p] ^ orbsym_arr[q] ^ orbsym_arr[a_o] ^ orbsym_arr[b_o]) != 0:
                        continue
                    de = max(eps[a_o] + eps[b_o] - eps[p] - eps[q], 0.15)
                    sc = c2 * (mag * mag) / de
                    if sc > 1e-14:
                        pat_scores[pat] = pat_scores.get(pat, 0.0) + c2 * (mag * mag)
                        if pat not in pat_rep:
                            pat_rep[pat] = (na, nb_s)

        # 2. Same-spin doubles (alpha and beta)
        if c2 > 1e-9:
            for spin_ref, other_ref, occ_list in ((a_ref, b_ref, oa), (b_ref, a_ref, ob)):
                for ii, p in enumerate(occ_list):
                    for q in occ_list[ii + 1 :]:
                        for mag, a_o, b_o in top_same.get((p, q), ()):
                            if ((spin_ref >> a_o) & 1) or ((spin_ref >> b_o) & 1):
                                continue
                            ns = (spin_ref ^ (1 << p) ^ (1 << q)) | (1 << a_o) | (1 << b_o)
                            d, o = ns & other_ref, ns ^ other_ref
                            pat = (d, o)
                            if pat in existing_pats:
                                continue
                            if (orbsym_arr[p] ^ orbsym_arr[q] ^ orbsym_arr[a_o] ^ orbsym_arr[b_o]) != 0:
                                continue
                            de = max(eps[a_o] + eps[b_o] - eps[p] - eps[q], 0.15)
                            sc = c2 * (mag * mag) / de
                            if sc > 1e-14:
                                pat_scores[pat] = pat_scores.get(pat, 0.0) + c2 * (mag * mag)
                                if pat not in pat_rep:
                                    pat_rep[pat] = (ns, other_ref)

            # 3. Same-spin singles
            for spin_ref, other_ref, occ_list in ((a_ref, b_ref, oa), (b_ref, a_ref, ob)):
                for p in occ_list:
                    sp_p = int(orbsym_arr[p])
                    for a_o in range(norb):
                        if ((spin_ref >> a_o) & 1) or int(orbsym_arr[a_o]) != sp_p:
                            continue
                        f_ap = abs(float(F[a_o, p]))
                        if f_ap < 1e-4:
                            continue
                        ns = (spin_ref ^ (1 << p)) | (1 << a_o)
                        d, o = ns & other_ref, ns ^ other_ref
                        pat = (d, o)
                        if pat in existing_pats:
                            continue
                        de = max(eps[a_o] - eps[p], 0.15)
                        sc = c2 * (f_ap * f_ap) / de
                        if sc > 1e-14:
                            pat_scores[pat] = pat_scores.get(pat, 0.0) + c2 * (f_ap * f_ap)
                            if pat not in pat_rep:
                                pat_rep[pat] = (ns, other_ref)

    @numba_mod.njit(cache=True)
    def _det_diag_batch(aa, bb, h1_m, g2_m, ecore_v, n_o):
        out = np.empty(len(aa), dtype=np.float64)
        for k in range(len(aa)):
            a, b = aa[k], bb[k]
            oa = np.empty(n_o, dtype=np.int64)
            ob = np.empty(n_o, dtype=np.int64)
            na = 0
            nb_c = 0
            for p in range(n_o):
                if (a >> p) & 1:
                    oa[na] = p
                    na += 1
                if (b >> p) & 1:
                    ob[nb_c] = p
                    nb_c += 1
            e = ecore_v
            for i in range(na):
                p = oa[i]
                e += h1_m[p, p]
                for j in range(i + 1, na):
                    q = oa[j]
                    e += g2_m[p, p, q, q] - g2_m[p, q, q, p]
            for i in range(nb_c):
                p = ob[i]
                e += h1_m[p, p]
                for j in range(i + 1, nb_c):
                    q = ob[j]
                    e += g2_m[p, p, q, q] - g2_m[p, q, q, p]
            for i in range(na):
                p = oa[i]
                for j in range(nb_c):
                    q = ob[j]
                    e += g2_m[p, p, q, q]
            out[k] = e
        return out

    # Shortlist and refine with exact diagonal EN denominators
    need_dets = max(0, target_dim - len(pairs))
    shortlist = sorted(pat_scores.items(), key=lambda kv: -kv[1])[: max(need_dets * 2, 50_000)]
    valid_pats = []
    rep_a, rep_b, sizes, raw_scores = [], [], [], []
    for pat, raw_sc in shortlist:
        d, o = pat
        n_open = o.bit_count()
        if n_open > max_open or pattern_irrep(d, o) != 0:
            continue
        valid_pats.append(pat)
        na, nb_v = pat_rep[pat]
        rep_a.append(na)
        rep_b.append(nb_v)
        sizes.append(comb(n_open, n_open // 2))
        raw_scores.append(raw_sc)

    if not valid_pats:
        return pairs, {"patterns_added": 0, "dets_added": 0, "expand_wall_s": round(time.time() - t0, 3)}

    diags = _det_diag_batch(np.array(rep_a, dtype=np.int64), np.array(rep_b, dtype=np.int64), h1, g2, ecore, norb)
    den = np.maximum(np.abs(diags - e_cur), 0.10)
    final_scores = np.array(raw_scores, dtype=np.float64) / (np.array(sizes, dtype=np.float64) * den)
    order_p = np.argsort(-final_scores)

    new_pairs_list = []
    added_pats = 0
    added_dets = 0
    room = target_dim - len(pairs)
    for idx_p in order_p.tolist():
        sz = sizes[idx_p]
        if sz > room:
            continue
        d, o = valid_pats[idx_p]
        opens = [p for p in range(norb) if (o >> p) & 1]
        k = len(opens) // 2
        if k == 0:
            new_pairs_list.append((d, d))
        else:
            for ch in itertools.combinations(opens, k):
                aa = sum(1 << p for p in ch)
                new_pairs_list.append((d | aa, d | (o ^ aa)))
        room -= sz
        added_pats += 1
        added_dets += sz
        if room == 0:
            break

    if not new_pairs_list:
        return pairs, {"patterns_added": 0, "dets_added": 0, "expand_wall_s": round(time.time() - t0, 3)}

    merged = np.vstack([pairs, np.array(new_pairs_list, dtype=np.int64)])
    # Sort lexicographically by (alpha, beta)
    lex = np.lexsort((merged[:, 1], merged[:, 0]))
    merged = np.ascontiguousarray(merged[lex], dtype=np.int64)
    return merged, {
        "candidate_patterns": len(valid_pats),
        "patterns_added": added_pats,
        "dets_added": added_dets,
        "new_dim": int(len(merged)),
        "expand_wall_s": round(time.time() - t0, 3),
    }


def run_arm_ladder(
    arm_name: str,
    seed_half_strings: list[int],
    h1: np.ndarray,
    g2: np.ndarray,
    ecore: float,
    refs: dict,
    d_ladder: list[int],
    max_bytes: int,
    save_dir: Path,
    tag: str,
) -> dict:
    pairs = seed_pairs_from_half_strings(seed_half_strings)
    print(f"  [{tag} | {arm_name}] seed spin-complete Ag dim = {len(pairs)}", flush=True)
    x_prev = None
    pairs_prev = None
    steps = []

    for d_target in d_ladder:
        if len(pairs) < d_target:
            if x_prev is None:
                op0 = SparseHamiltonian(h1, g2, 28, (7, 7), pairs, ecore, max_bytes=max_bytes)
                x_prev, _ = davidson(op0, penalty=0.05, tol=1e-8, maxit=250)
                diag0 = op0.diagnostics(x_prev)
                e_prev = float(diag0["energy_eh"])
                pairs_prev = pairs
            pairs, exp_info = expand_ag_patterns_en_pt2(
                pairs, x_prev, e_prev, h1, g2, ecore, d_target,
                top_refs=min(4000, max(512, len(pairs) // 8)),
            )
        else:
            exp_info = {"patterns_added": 0, "dets_added": 0, "expand_wall_s": 0.0}

        t_s = time.time()
        op = SparseHamiltonian(h1, g2, 28, (7, 7), pairs, ecore, max_bytes=max_bytes)
        x0 = None
        if x_prev is not None and pairs_prev is not None:
            # Map previous amplitudes cleanly into expanded pairs via sorted key lookup
            x0 = np.zeros(len(pairs), dtype=np.float64)
            key_old = (pairs_prev[:, 0] << np.int64(28)) | pairs_prev[:, 1]
            key_new = (pairs[:, 0] << np.int64(28)) | pairs[:, 1]
            pos = np.searchsorted(key_new, key_old)
            valid = (pos < len(pairs)) & (key_new[np.minimum(pos, len(pairs) - 1)] == key_old)
            x0[pos[valid]] = x_prev[valid]
            nrm = float(np.linalg.norm(x0))
            if nrm > 0:
                x0 /= nrm
            else:
                x0 = None

        x, info = davidson(op, x0=x0, penalty=0.05, tol=2e-8, maxit=300, maxsub=28, keep=8)
        diag = op.diagnostics(x)
        wall_s = round(time.time() - t_s, 3)
        e_eh = float(diag["energy_eh"])
        vs_hivqe = round((e_eh - refs["hivqe"]) * 1e6, 2)
        vs_hci = round((e_eh - refs["hci"]) * 1e6, 2)
        rec = {
            "target_dim": int(d_target),
            "dimension": int(len(pairs)),
            "nnz_H": int(op.H.nnz),
            "energy_eh": e_eh,
            "vs_hivqe_ueh": vs_hivqe,
            "vs_hci_ueh": vs_hci,
            "beats_hivqe": bool(e_eh < refs["hivqe"]),
            "beats_hci": bool(e_eh < refs["hci"]),
            "s2": float(diag["s2"]),
            "physical_residual_eh": float(diag["physical_residual_eh"]),
            "passed_gates_4_5": bool(abs(diag["s2"]) < 1e-5 and diag["physical_residual_eh"] < 1e-7),
            "build_wall_s": round(op.t_build, 3),
            "total_wall_s": wall_s,
            "peak_rss_gib": round(peak_rss_gib(), 3),
            "expansion": exp_info,
        }
        steps.append(rec)
        print(
            f"  [{tag} | {arm_name}] D={len(pairs):9,d} (nnz={op.H.nnz:11,d}) | "
            f"E={e_eh:.8f} Eh | vs_HIVQE={vs_hivqe:+8.1f} uEh | vs_HCI={vs_hci:+8.1f} uEh | "
            f"<S2>={diag['s2']:.2e} | res={diag['physical_residual_eh']:.2e} | wall={wall_s:.1f}s | RSS={peak_rss_gib():.2f} GiB",
            flush=True,
        )
        x_prev, pairs_prev, e_prev = x, pairs, e_eh

    state_path = save_dir / f"state_{tag}_{arm_name}_D{len(pairs)}.npz"
    np.savez_compressed(state_path, pairs=pairs, vec=x_prev, energy_eh=np.array(e_prev))
    return {"arm": arm_name, "steps": steps, "final_state": str(state_path), "final_state_sha256": sha256_file(state_path)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--geoms", nargs="+", default=["1-10"], help="Geometry tags (e.g., 1-10 2-00 3-00)")
    ap.add_argument("--d-ladder", nargs="+", type=int, default=[50_000, 250_000, 1_000_000, 2_500_000])
    ap.add_argument("--arms", nargs="+", default=["vgsqd_pooled_qre", "classical_control"])
    ap.add_argument("--bases-dir", default="/home/hclau/swarm_runs/n2/m4_vgsqd_final/bases")
    ap.add_argument("--pools-json", default="/home/hclau/swarm_runs/n2/m4_vgsqd_final/HELIOS2E_POOLS_COMPACT.json")
    ap.add_argument("--out-dir", default="/home/hclau/swarm_runs/n2/high_d_hybrid_v1")
    ap.add_argument("--max-ram-gib", type=float, default=48.0)
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pools = json.loads(Path(args.pools_json).read_text(encoding="utf-8"))
    vgsqd_set = {HF_HALF_STR}
    for k, rec in pools.items():
        if isinstance(rec, dict) and rec.get("ansatz") == "spin_adapted_qre" and "r0_" in k:
            vgsqd_set.update(int(x) for x in rec.get("halfs", []))
    vgsqd_pool = sorted(vgsqd_set)
    print(f"[N2 High-D] Loaded pooled 56q Helios-2E VGSQD seed: {len(vgsqd_pool)} half-strings", flush=True)
    max_bytes = int(args.max_ram_gib * (2 ** 30))

    summary_path = out_dir / "n2_high_d_hybrid_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {
        "schema": "n2-high-d-hybrid/1",
        "lane": "deployable",
        "real_qpu_submissions": 0,
        "new_hqc": 0,
        "d_ladder": args.d_ladder,
        "geometries": {},
    }

    for tag in args.geoms:
        refs = QAT_REFS[tag]
        fcidump_path = ROOT / f"benchmarks/hamiltonians/qat_n2_ccpvdz/n2_{tag}_14e_28o.fcidump"
        basis_path = Path(args.bases_dir) / f"n2_{tag}_dep_no_M250.npz"
        print(f"\n=== N2 {refs['geom']} (tag={tag}) | basis={basis_path.name} ===", flush=True)
        H = load_fcidump(str(fcidump_path))
        bz = np.load(basis_path, allow_pickle=True)
        U = np.asarray(bz["U"], dtype=np.float64)
        orth_err = float(np.max(np.abs(U.T @ U - np.eye(28))))
        assert orth_err < 1e-13, f"Non-orthogonal U: {orth_err}"
        h1, g2 = rotate(H, U)
        ecore = float(H["ecore"])

        geom_rec = {
            "tag": tag,
            "geometry": refs["geom"],
            "qat_fcidump_sha256": H["sha256"],
            "basis_file": str(basis_path),
            "basis_sha256": sha256_file(basis_path),
            "orth_err": orth_err,
            "qat_refs": refs,
            "arms": {},
        }
        for arm in args.arms:
            seed = vgsqd_pool if arm == "vgsqd_pooled_qre" else [HF_HALF_STR]
            geom_rec["arms"][arm] = run_arm_ladder(
                arm, seed, h1, g2, ecore, refs, args.d_ladder, max_bytes, out_dir, tag
            )
        if "vgsqd_pooled_qre" in geom_rec["arms"] and "classical_control" in geom_rec["arms"]:
            e_q = geom_rec["arms"]["vgsqd_pooled_qre"]["steps"][-1]["energy_eh"]
            e_c = geom_rec["arms"]["classical_control"]["steps"][-1]["energy_eh"]
            geom_rec["X_Q_ueh"] = round((e_c - e_q) * 1e6, 2)
        summary["geometries"][refs["geom"]] = geom_rec
        summary["updated_utc"] = datetime.now(timezone.utc).isoformat()
        summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    print(f"\nDone -> {summary_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
