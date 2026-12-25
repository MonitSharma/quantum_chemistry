"""N2 High-D Deployable Hybrid Solver v3: Exact Spin-Complete Pattern Pruning + `max_open=12` EN-PT2.

Root-cause fix discovered from v2 D=8.0M open-shell diagnostics:
  - In v2 (`max_open=8`), the `n_open=8` boundary weight grew 10.2x from 1.10A (0.057%)
    to 3.00A (0.583%), showing that `max_open=8` truncated critical `n_open=10` (252 dets/pat)
    and `n_open=12` (924 dets/pat) multi-reference correlation at stretched bond lengths!
  - Meanwhile, the bottom tail of `n_open=6/8` patterns carries negligible weight.

v3 warm-starts from the exact v2 `D=8.0M` checkpoints, performs **exact spin-complete spatial
pattern pruning** (keeping whole patterns only -> `<S^2> < 1e-14` preserved identically!),
expands with **`max_open=12`**, `top_refs=25,000`, `eri_thr=3e-5`, and `top_opp[:250]` /
`top_same[:200]`, and solves with `FastSymSparseHamiltonian` strictly inside SMU NUMA Node 1's
44 GiB RSS budget! Runs BOTH `vgsqd_pooled_qre` AND matched `classical_control`.
"""
from __future__ import annotations

import argparse
import gc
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
from numba import njit

ROOT = Path(os.environ.get("QC_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
if not (ROOT / "chemistry").exists():
    ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.teacher.hamiltonian import load_fcidump, rotate  # noqa: E402
from chemistry.teacher.package import sha256_file  # noqa: E402
from scripts.n2_swarm.fast_sym_csr import FastSymSparseHamiltonian, fast_davidson  # noqa: E402
from scripts.n2_swarm.run_n2_high_d_hybrid import (  # noqa: E402
    QAT_REFS,
    UNIVERSAL_ORBSYM,
    pattern_irrep,
)


def peak_rss_gib() -> float:
    if resource is None:
        return 0.0
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 ** 2)


@njit(cache=True)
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


def prune_spin_complete_patterns(
    pairs: np.ndarray, vec: np.ndarray, keep_dim: int, *, norb: int = 28
) -> tuple[np.ndarray, np.ndarray, dict]:
    """Prune strictly whole spatial patterns by weight-per-determinant, preserving exact spin completeness."""
    t0 = time.time()
    if len(pairs) <= keep_dim:
        return pairs, vec, {"pruned": False, "kept_dim": int(len(pairs)), "dropped_weight": 0.0}

    shift = np.int64(norb)
    d_arr = pairs[:, 0] & pairs[:, 1]
    o_arr = pairs[:, 0] ^ pairs[:, 1]
    pkeys = (d_arr << shift) | o_arr
    del d_arr, o_arr

    order = np.argsort(pkeys)
    pk_s = pkeys[order]
    # Find boundaries of unique spatial patterns
    change = np.empty(len(pk_s), dtype=bool)
    change[0] = True
    change[1:] = pk_s[1:] != pk_s[:-1]
    starts = np.nonzero(change)[0]
    ends = np.append(starts[1:], len(pk_s))
    sizes = ends - starts

    w2_s = (vec[order]) ** 2
    # Sum weight per pattern using reduceat
    pat_w = np.add.reduceat(w2_s, starts)
    pat_density = pat_w / sizes.astype(np.float64)

    # Always keep the top patterns by weight per determinant up to `keep_dim`
    rank = np.argsort(-pat_density)
    keep_pat_mask = np.zeros(len(starts), dtype=bool)
    cur = 0
    for r_i in rank.tolist():
        sz = int(sizes[r_i])
        if cur + sz > keep_dim:
            continue
        keep_pat_mask[r_i] = True
        cur += sz
        if cur == keep_dim:
            break

    # Expand pattern mask back to determinant indices
    keep_det_s = np.repeat(keep_pat_mask, sizes)
    keep_idx = np.sort(order[keep_det_s])
    dropped_w = float(1.0 - np.sum(vec[keep_idx] ** 2))
    pairs_k = np.ascontiguousarray(pairs[keep_idx], dtype=np.int64)
    vec_k = np.ascontiguousarray(vec[keep_idx], dtype=np.float64)
    vec_k /= np.linalg.norm(vec_k)
    info = {
        "pruned": True,
        "orig_dim": int(len(pairs)),
        "kept_dim": int(len(pairs_k)),
        "orig_patterns": int(len(starts)),
        "kept_patterns": int(keep_pat_mask.sum()),
        "dropped_weight": dropped_w,
        "prune_wall_s": round(time.time() - t0, 2),
    }
    return pairs_k, vec_k, info


def expand_open12_en_pt2(
    pairs: np.ndarray,
    vec: np.ndarray,
    e_cur: float,
    h1: np.ndarray,
    g2: np.ndarray,
    ecore: float,
    target_dim: int,
    *,
    norb: int = 28,
    top_refs: int = 25_000,
    max_open: int = 12,
    eri_thr: float = 3e-5,
) -> tuple[np.ndarray, dict]:
    """EN-PT2 spatial-pattern expansion supporting `max_open=12` (captures full stretched-N2 MR correlation!)."""
    t0 = time.time()
    orbsym_arr = np.array(UNIVERSAL_ORBSYM, dtype=np.int64)
    shift = np.int64(norb)

    d_arr = pairs[:, 0] & pairs[:, 1]
    o_arr = pairs[:, 0] ^ pairs[:, 1]
    existing_keys = np.unique((d_arr << shift) | o_arr)
    del d_arr, o_arr

    w2 = vec * vec
    occ_n = np.zeros(norb, dtype=np.float64)
    a_col = pairs[:, 0]
    b_col = pairs[:, 1]
    for p in range(norb):
        occ_n[p] = float(np.dot(w2, ((a_col >> p) & 1) + ((b_col >> p) & 1)))
    F = h1 + np.einsum("r,pqrr->pq", occ_n, g2) - 0.5 * np.einsum("r,prrq->pq", occ_n, g2)
    eps = np.diag(F)

    top_opp: dict[tuple[int, int], list[tuple[float, int, int]]] = {}
    top_same: dict[tuple[int, int], list[tuple[float, int, int]]] = {}
    for p in range(norb):
        for q in range(p, norb):
            m_opp = np.abs(g2[p, :, q, :])
            aa, bb = np.where(m_opp > eri_thr)
            lst = [(float(m_opp[a, b]), int(a), int(b)) for a, b in zip(aa.tolist(), bb.tolist()) if a != p and b != q]
            lst.sort(reverse=True)
            top_opp[(p, q)] = lst[:250]
            if p < q:
                m_as = np.triu(np.abs(g2[p, :, q, :] - g2[p, :, q, :].T), k=1)
                aa2, bb2 = np.where(m_as > eri_thr)
                lst2 = [(float(m_as[a, b]), int(a), int(b)) for a, b in zip(aa2.tolist(), bb2.tolist()) if a != p and a != q and b != p and b != q]
                lst2.sort(reverse=True)
                top_same[(p, q)] = lst2[:200]

    k_ref = min(top_refs, len(vec))
    abs_v = np.abs(vec)
    top_idx = np.argpartition(-abs_v, k_ref - 1)[:k_ref]
    top_idx = top_idx[np.argsort(-abs_v[top_idx])]

    def is_existing(pk: int) -> bool:
        pos = int(np.searchsorted(existing_keys, pk))
        return pos < len(existing_keys) and int(existing_keys[pos]) == pk

    need_dets = max(0, target_dim - len(pairs))
    max_raw_pats = max(need_dets, 250_000)
    pat_scores: dict[int, float] = {}
    pat_rep: dict[int, tuple[int, int]] = {}

    for idx in top_idx.tolist():
        c = float(vec[idx])
        c2 = c * c
        if c2 < 1e-13:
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
                    if c2 * mag * mag < 1e-15:
                        break
                    a_o, b_o = (u, v) if p <= q else (v, u)
                    if ((a_ref >> a_o) & 1) or ((b_ref >> b_o) & 1):
                        continue
                    if (orbsym_arr[p] ^ orbsym_arr[q] ^ orbsym_arr[a_o] ^ orbsym_arr[b_o]) != 0:
                        continue
                    na = (a_ref ^ (1 << p)) | (1 << a_o)
                    nb_s = (b_ref ^ (1 << q)) | (1 << b_o)
                    d, o = na & nb_s, na ^ nb_s
                    if o.bit_count() > max_open:
                        continue
                    pk = (d << norb) | o
                    if pk not in pat_scores and is_existing(pk):
                        continue
                    pat_scores[pk] = pat_scores.get(pk, 0.0) + c2 * (mag * mag)
                    if pk not in pat_rep:
                        pat_rep[pk] = (na, nb_s)

        # 2. Same-spin doubles
        if c2 > 1e-11:
            for spin_ref, other_ref, occ_list in ((a_ref, b_ref, oa), (b_ref, a_ref, ob)):
                for ii, p in enumerate(occ_list):
                    for q in occ_list[ii + 1 :]:
                        for mag, a_o, b_o in top_same.get((p, q), ()):
                            if c2 * mag * mag < 1e-15:
                                break
                            if ((spin_ref >> a_o) & 1) or ((spin_ref >> b_o) & 1):
                                continue
                            if (orbsym_arr[p] ^ orbsym_arr[q] ^ orbsym_arr[a_o] ^ orbsym_arr[b_o]) != 0:
                                continue
                            ns = (spin_ref ^ (1 << p) ^ (1 << q)) | (1 << a_o) | (1 << b_o)
                            d, o = ns & other_ref, ns ^ other_ref
                            if o.bit_count() > max_open:
                                continue
                            pk = (d << norb) | o
                            if pk not in pat_scores and is_existing(pk):
                                continue
                            pat_scores[pk] = pat_scores.get(pk, 0.0) + c2 * (mag * mag)
                            if pk not in pat_rep:
                                pat_rep[pk] = (ns, other_ref)

            # 3. Same-spin singles
            for spin_ref, other_ref, occ_list in ((a_ref, b_ref, oa), (b_ref, a_ref, ob)):
                for p in occ_list:
                    sp_p = int(orbsym_arr[p])
                    for a_o in range(norb):
                        if ((spin_ref >> a_o) & 1) or int(orbsym_arr[a_o]) != sp_p:
                            continue
                        f_ap = abs(float(F[a_o, p]))
                        if f_ap < 1e-4 or c2 * f_ap * f_ap < 1e-15:
                            continue
                        ns = (spin_ref ^ (1 << p)) | (1 << a_o)
                        d, o = ns & other_ref, ns ^ other_ref
                        if o.bit_count() > max_open:
                            continue
                        pk = (d << norb) | o
                        if pk not in pat_scores and is_existing(pk):
                            continue
                        pat_scores[pk] = pat_scores.get(pk, 0.0) + c2 * (f_ap * f_ap)
                        if pk not in pat_rep:
                            pat_rep[pk] = (ns, other_ref)

        if len(pat_scores) > max_raw_pats * 2:
            keep_items = sorted(pat_scores.items(), key=lambda kv: -kv[1])[:max_raw_pats]
            pat_scores = dict(keep_items)
            pat_rep = {pk: pat_rep[pk] for pk in pat_scores}

    mask_o = (1 << norb) - 1
    shortlist = sorted(pat_scores.items(), key=lambda kv: -kv[1])[:max_raw_pats]
    valid_pks, rep_a, rep_b, sizes, raw_scores, n_opens = [], [], [], [], [], []
    for pk, raw_sc in shortlist:
        d = pk >> norb
        o = pk & mask_o
        n_open = o.bit_count()
        if n_open > max_open or pattern_irrep(d, o) != 0:
            continue
        valid_pks.append(pk)
        na, nb_v = pat_rep[pk]
        rep_a.append(na)
        rep_b.append(nb_v)
        sizes.append(comb(n_open, n_open // 2))
        raw_scores.append(raw_sc)
        n_opens.append(n_open)

    del pat_scores, pat_rep, existing_keys
    if not valid_pks:
        return pairs, {"patterns_added": 0, "dets_added": 0, "expand_wall_s": round(time.time() - t0, 3)}

    diags = _det_diag_batch(np.array(rep_a, dtype=np.int64), np.array(rep_b, dtype=np.int64), h1, g2, ecore, norb)
    den = np.maximum(np.abs(diags - e_cur), 0.10)
    # Score by EN-PT2 energy contribution per determinant!
    final_scores = np.array(raw_scores, dtype=np.float64) / (np.array(sizes, dtype=np.float64) * den)
    order_p = np.argsort(-final_scores)

    new_a_list, new_b_list = [], []
    added_by_open: dict[int, int] = {}
    added_pats = 0
    added_dets = 0
    room = target_dim - len(pairs)
    for idx_p in order_p.tolist():
        sz = sizes[idx_p]
        if sz > room:
            continue
        pk = valid_pks[idx_p]
        d = pk >> norb
        o = pk & mask_o
        nop = n_opens[idx_p]
        opens = [p for p in range(norb) if (o >> p) & 1]
        k = len(opens) // 2
        if k == 0:
            new_a_list.append(d)
            new_b_list.append(d)
        else:
            for ch in itertools.combinations(opens, k):
                aa = sum(1 << p for p in ch)
                new_a_list.append(d | aa)
                new_b_list.append(d | (o ^ aa))
        room -= sz
        added_pats += 1
        added_dets += sz
        added_by_open[nop] = added_by_open.get(nop, 0) + sz
        if room == 0:
            break

    new_pairs = np.column_stack([np.array(new_a_list, dtype=np.int64), np.array(new_b_list, dtype=np.int64)])
    del new_a_list, new_b_list
    merged = np.vstack([pairs, new_pairs])
    del new_pairs
    lex = np.lexsort((merged[:, 1], merged[:, 0]))
    merged = np.ascontiguousarray(merged[lex], dtype=np.int64)
    return merged, {
        "candidate_patterns": len(valid_pks),
        "patterns_added": added_pats,
        "dets_added": added_dets,
        "added_dets_by_n_open": {str(k): int(v) for k, v in sorted(added_by_open.items())},
        "new_dim": int(len(merged)),
        "max_open": int(max_open),
        "top_refs": int(k_ref),
        "expand_wall_s": round(time.time() - t0, 3),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--geoms", nargs="+", default=["1-10", "1-50", "2-00", "3-00"])
    ap.add_argument("--arms", nargs="+", default=["vgsqd_pooled_qre", "classical_control"])
    ap.add_argument("--prune-dim", type=int, default=4_500_000)
    ap.add_argument("--target-dim", type=int, default=9_500_000)
    ap.add_argument("--max-open", type=int, default=12)
    ap.add_argument("--top-refs", type=int, default=25_000)
    ap.add_argument("--n-cycles", type=int, default=1)
    ap.add_argument("--warm-dir", default="/home/hclau/swarm_runs/n2/high_d_hybrid_v2")
    ap.add_argument("--bases-dir", default="/home/hclau/swarm_runs/n2/m4_vgsqd_final/bases")
    ap.add_argument("--out-dir", default="/home/hclau/swarm_runs/n2/high_d_hybrid_v3")
    ap.add_argument("--max-ram-gib", type=float, default=44.0)
    ap.add_argument("--n-threads", type=int, default=12)
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    warm_dir = Path(args.warm_dir)
    max_bytes = int(args.max_ram_gib * (2 ** 30))

    summary_path = out_dir / "n2_high_d_hybrid_v3_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {
        "schema": "n2-high-d-hybrid/3",
        "backend": "fast-sym-upper-csr",
        "method": f"spin-complete pattern prune({args.prune_dim}) + max_open={args.max_open} EN-PT2 -> D={args.target_dim}",
        "lane": "deployable",
        "real_qpu_submissions": 0,
        "new_hqc": 0,
        "geometries": {},
    }

    for tag in args.geoms:
        refs = QAT_REFS[tag]
        fcidump_path = ROOT / f"benchmarks/hamiltonians/qat_n2_ccpvdz/n2_{tag}_14e_28o.fcidump"
        basis_path = Path(args.bases_dir) / f"n2_{tag}_dep_no_M250.npz"
        print(f"\n=== N2 v3 {refs['geom']} (tag={tag}) | prune->{args.prune_dim:,d} expand->{args.target_dim:,d} max_open={args.max_open} ===", flush=True)
        H = load_fcidump(str(fcidump_path))
        U = np.asarray(np.load(basis_path, allow_pickle=True)["U"], dtype=np.float64)
        orth_err = float(np.max(np.abs(U.T @ U - np.eye(28))))
        assert orth_err < 1e-13
        h1, g2 = rotate(H, U)
        ecore = float(H["ecore"])

        geom_rec = summary["geometries"].get(refs["geom"], {
            "tag": tag, "geometry": refs["geom"], "qat_fcidump_sha256": H["sha256"],
            "basis_file": str(basis_path), "basis_sha256": sha256_file(basis_path),
            "orth_err": orth_err, "qat_refs": refs, "arms": {},
        })

        for arm in args.arms:
            cands = sorted(warm_dir.glob(f"state_{tag}_{arm}_D*.npz"))
            if not cands:
                raise FileNotFoundError(f"No warm checkpoint for {tag} {arm} in {warm_dir}")
            wp = cands[-1]
            wz = np.load(wp)
            pairs = np.ascontiguousarray(wz["pairs"], dtype=np.int64)
            vec = np.ascontiguousarray(wz["vec"], dtype=np.float64)
            e_cur = float(wz["energy_eh"])
            warm_sha = sha256_file(wp)
            print(f"  [{tag} | {arm}] warm={wp.name} D={len(pairs):,d} E={e_cur:.8f} sha={warm_sha[:12]}", flush=True)

            cycles = []
            for cyc in range(1, args.n_cycles + 1):
                pairs_p, vec_p, pinfo = prune_spin_complete_patterns(pairs, vec, args.prune_dim)
                print(f"  [{tag} | {arm} c{cyc}] pruned {len(pairs):,d} -> {len(pairs_p):,d} (dropped_w={pinfo['dropped_weight']:.3e}, {pinfo.get('prune_wall_s',0)}s)", flush=True)
                del pairs, vec
                gc.collect()

                pairs_n, einfo = expand_open12_en_pt2(
                    pairs_p, vec_p, e_cur, h1, g2, ecore, args.target_dim,
                    top_refs=args.top_refs, max_open=args.max_open, eri_thr=3e-5,
                )
                print(f"  [{tag} | {arm} c{cyc}] expanded -> {len(pairs_n):,d} by_open={einfo['added_dets_by_n_open']} ({einfo['expand_wall_s']:.1f}s)", flush=True)

                x0 = np.zeros(len(pairs_n), dtype=np.float64)
                k_old = (pairs_p[:, 0] << np.int64(28)) | pairs_p[:, 1]
                k_new = (pairs_n[:, 0] << np.int64(28)) | pairs_n[:, 1]
                pos = np.searchsorted(k_new, k_old)
                valid = (pos < len(pairs_n)) & (k_new[np.minimum(pos, len(pairs_n) - 1)] == k_old)
                x0[pos[valid]] = vec_p[valid]
                x0 /= np.linalg.norm(x0)
                del k_old, k_new, pos, valid, pairs_p, vec_p
                gc.collect()

                t_s = time.time()
                op = FastSymSparseHamiltonian(h1, g2, 28, (7, 7), pairs_n, UNIVERSAL_ORBSYM, ecore, max_bytes=max_bytes, n_threads=args.n_threads)
                x, sinfo = fast_davidson(op, x0=x0, penalty=0.05, tol=2e-8, maxit=250, maxsub=12, keep=4)
                del x0
                diag = op.diagnostics(x)
                wall_s = round(time.time() - t_s, 2)
                e_cur = float(diag["energy_eh"])
                vs_hivqe = round((e_cur - refs["hivqe"]) * 1e6, 2)
                vs_hci = round((e_cur - refs["hci"]) * 1e6, 2)
                crec = {
                    "cycle": cyc, "dimension": int(len(pairs_n)),
                    "nnz_H_full": int(op.H.nnz_full), "nnz_H_upper": int(op.H.nnz_upper),
                    "energy_eh": e_cur, "vs_hivqe_ueh": vs_hivqe, "vs_hci_ueh": vs_hci,
                    "beats_hivqe": bool(e_cur < refs["hivqe"]), "beats_hci": bool(e_cur < refs["hci"]),
                    "s2": float(diag["s2"]), "physical_residual_eh": float(diag["physical_residual_eh"]),
                    "passed_gates_4_5": bool(abs(diag["s2"]) < 1e-14 and diag["physical_residual_eh"] < 1e-7),
                    "solver_iterations": int(sinfo["iterations"]), "solver_converged": bool(sinfo["converged"]),
                    "build_wall_s": round(op.t_build, 2), "total_wall_s": wall_s,
                    "est_csr_gib": round(op.est_bytes / 2**30, 3), "peak_rss_gib": round(peak_rss_gib(), 3),
                    "prune": pinfo, "expansion": einfo,
                }
                cycles.append(crec)
                print(
                    f"  [{tag} | {arm} c{cyc}] D={len(pairs_n):9,d} | E={e_cur:.8f} Eh | "
                    f"vs_HIVQE={vs_hivqe:+7.1f} uEh | vs_HCI={vs_hci:+7.1f} uEh | "
                    f"<S2>={diag['s2']:.2e} | res={diag['physical_residual_eh']:.2e} | "
                    f"CSR={op.est_bytes/2**30:.2f}GiB RSS={peak_rss_gib():.2f}GiB | wall={wall_s:.1f}s",
                    flush=True,
                )
                op.release_buffers()
                del op
                pairs, vec = pairs_n, x
                gc.collect()

            sp_out = out_dir / f"state_{tag}_{arm}_v3_D{len(pairs)}.npz"
            np.savez_compressed(sp_out, pairs=pairs, vec=vec, energy_eh=np.array(e_cur))
            geom_rec["arms"][arm] = {
                "arm": arm, "warm_start": str(wp), "warm_start_sha256": warm_sha,
                "cycles": cycles, "final_state": str(sp_out), "final_state_sha256": sha256_file(sp_out),
            }
            del pairs, vec
            gc.collect()

        if "vgsqd_pooled_qre" in geom_rec["arms"] and "classical_control" in geom_rec["arms"]:
            eq = geom_rec["arms"]["vgsqd_pooled_qre"]["cycles"][-1]["energy_eh"]
            ec = geom_rec["arms"]["classical_control"]["cycles"][-1]["energy_eh"]
            geom_rec["X_Q_ueh"] = round((ec - eq) * 1e6, 2)
        summary["geometries"][refs["geom"]] = geom_rec
        summary["updated_utc"] = datetime.now(timezone.utc).isoformat()
        summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    print(f"\nDone -> {summary_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
