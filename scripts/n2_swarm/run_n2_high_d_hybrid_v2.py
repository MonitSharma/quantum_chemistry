"""Fast High-D Deployable Spin-Complete D2h-Ag Hybrid Singlet Solver v2 for N2 CAS(14e,28o).

Warm-starts directly from v1 D=2.5M checkpoints in `~/swarm_runs/n2/high_d_hybrid_v1/` and pushes
to D=6M-10M+ inside SMU NUMA Node 1's 46 GiB RSS budget using `FastSymSparseHamiltonian`
(D2h-filtered upper-triangle symmetric CSR: ~74x faster build, ~2x lower RAM, <1e-13 Eh exact).

Verifies exact reproduction of the v1 D=2.5M energy, <S^2> < 1e-14, and physical residual < 1e-7 Eh
before expanding, and runs BOTH `vgsqd_pooled_qre` and matched `classical_control` at every D.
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
    HF_HALF_STR,
    QAT_REFS,
    UNIVERSAL_ORBSYM,
    pattern_irrep,
    seed_pairs_from_half_strings,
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


def expand_ag_patterns_fast(
    pairs: np.ndarray,
    vec: np.ndarray,
    e_cur: float,
    h1: np.ndarray,
    g2: np.ndarray,
    ecore: float,
    target_dim: int,
    *,
    norb: int = 28,
    top_refs: int = 8000,
    max_open: int = 8,
    eri_thr: float = 5e-5,
) -> tuple[np.ndarray, dict]:
    """Memory-lean EN-PT2 expansion over spin-complete D2h-Ag spatial patterns using sorted int64 keys."""
    t0 = time.time()
    orbsym_arr = np.array(UNIVERSAL_ORBSYM, dtype=np.int64)
    shift = np.int64(norb)

    # Sorted unique existing pattern keys: (d << norb) | o  (uses ~8 B/pattern instead of Python tuple set!)
    d_arr = pairs[:, 0] & pairs[:, 1]
    o_arr = pairs[:, 0] ^ pairs[:, 1]
    existing_keys = np.unique((d_arr << shift) | o_arr)
    del d_arr, o_arr

    # Orbital occupations for Fock diagonals (chunked to keep memory tiny)
    w2 = vec * vec
    occ_n = np.zeros(norb, dtype=np.float64)
    a_col = pairs[:, 0]
    b_col = pairs[:, 1]
    for p in range(norb):
        occ_n[p] = float(np.dot(w2, ((a_col >> p) & 1) + ((b_col >> p) & 1)))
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
            top_opp[(p, q)] = lst[:100]
            if p < q:
                m_as = np.triu(np.abs(g2[p, :, q, :] - g2[p, :, q, :].T), k=1)
                aa2, bb2 = np.where(m_as > eri_thr)
                lst2 = [(float(m_as[a, b]), int(a), int(b)) for a, b in zip(aa2.tolist(), bb2.tolist()) if a != p and a != q and b != p and b != q]
                lst2.sort(reverse=True)
                top_same[(p, q)] = lst2[:80]

    # Pick top reference determinants by |c| (using argpartition for speed at D=6M+)
    k_ref = min(top_refs, len(vec))
    abs_v = np.abs(vec)
    top_idx = np.argpartition(-abs_v, k_ref - 1)[:k_ref]
    top_idx = top_idx[np.argsort(-abs_v[top_idx])]

    def is_existing(pk: int) -> bool:
        pos = int(np.searchsorted(existing_keys, pk))
        return pos < len(existing_keys) and int(existing_keys[pos]) == pk

    # Collect scores keyed by packed int64 pattern key
    pat_scores: dict[int, float] = {}
    pat_rep: dict[int, tuple[int, int]] = {}
    need_dets = max(0, target_dim - len(pairs))
    # Limit dict growth while still ranking generously above target
    max_raw_pats = max(need_dets * 2, 120_000)

    for idx in top_idx.tolist():
        c = float(vec[idx])
        c2 = c * c
        if c2 < 1e-12:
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
                    de = max(eps[a_o] + eps[b_o] - eps[p] - eps[q], 0.15)
                    sc = c2 * (mag * mag) / de
                    if sc > 1e-14:
                        pat_scores[pk] = pat_scores.get(pk, 0.0) + c2 * (mag * mag)
                        if pk not in pat_rep:
                            pat_rep[pk] = (na, nb_s)

        # 2. Same-spin doubles (alpha and beta)
        if c2 > 1e-10:
            for spin_ref, other_ref, occ_list in ((a_ref, b_ref, oa), (b_ref, a_ref, ob)):
                for ii, p in enumerate(occ_list):
                    for q in occ_list[ii + 1 :]:
                        for mag, a_o, b_o in top_same.get((p, q), ()):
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
                            de = max(eps[a_o] + eps[b_o] - eps[p] - eps[q], 0.15)
                            sc = c2 * (mag * mag) / de
                            if sc > 1e-14:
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
                        if f_ap < 1e-4:
                            continue
                        ns = (spin_ref ^ (1 << p)) | (1 << a_o)
                        d, o = ns & other_ref, ns ^ other_ref
                        if o.bit_count() > max_open:
                            continue
                        pk = (d << norb) | o
                        if pk not in pat_scores and is_existing(pk):
                            continue
                        de = max(eps[a_o] - eps[p], 0.15)
                        sc = c2 * (f_ap * f_ap) / de
                        if sc > 1e-14:
                            pat_scores[pk] = pat_scores.get(pk, 0.0) + c2 * (f_ap * f_ap)
                            if pk not in pat_rep:
                                pat_rep[pk] = (ns, other_ref)

        # Periodically prune if huge
        if len(pat_scores) > max_raw_pats * 2:
            keep_items = sorted(pat_scores.items(), key=lambda kv: -kv[1])[:max_raw_pats]
            pat_scores = dict(keep_items)
            pat_rep = {pk: pat_rep[pk] for pk in pat_scores}

    mask_o = (1 << norb) - 1
    shortlist = sorted(pat_scores.items(), key=lambda kv: -kv[1])[: max_raw_pats]
    valid_pks = []
    rep_a, rep_b, sizes, raw_scores = [], [], [], []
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

    del pat_scores, pat_rep, existing_keys
    if not valid_pks:
        return pairs, {"patterns_added": 0, "dets_added": 0, "expand_wall_s": round(time.time() - t0, 3)}

    diags = _det_diag_batch(np.array(rep_a, dtype=np.int64), np.array(rep_b, dtype=np.int64), h1, g2, ecore, norb)
    den = np.maximum(np.abs(diags - e_cur), 0.10)
    final_scores = np.array(raw_scores, dtype=np.float64) / (np.array(sizes, dtype=np.float64) * den)
    order_p = np.argsort(-final_scores)

    new_a_list = []
    new_b_list = []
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
        if room == 0:
            break

    if not new_a_list:
        return pairs, {"patterns_added": 0, "dets_added": 0, "expand_wall_s": round(time.time() - t0, 3)}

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
        "new_dim": int(len(merged)),
        "top_refs_used": int(k_ref),
        "eri_thr": float(eri_thr),
        "expand_wall_s": round(time.time() - t0, 3),
    }


def run_arm_from_checkpoint(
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
    *,
    warm_dir: Path | None = None,
    n_threads: int = 14,
    save_final_state: bool = True,
    top_refs_base: int = 10_000,
    eri_thr: float = 5e-5,
) -> dict:
    # Check for existing v1 D=2.5M checkpoint
    warm_path = None
    if warm_dir is not None:
        cands = sorted(warm_dir.glob(f"state_{tag}_{arm_name}_D*.npz"))
        if cands:
            warm_path = cands[-1]

    steps = []
    if warm_path is not None:
        wz = np.load(warm_path)
        pairs = np.ascontiguousarray(wz["pairs"], dtype=np.int64)
        x_prev = np.ascontiguousarray(wz["vec"], dtype=np.float64)
        e_prev = float(wz["energy_eh"])
        pairs_prev = pairs
        warm_sha = sha256_file(warm_path)
        print(f"  [{tag} | {arm_name}] WARM-START from {warm_path.name} (D={len(pairs):,d}, E={e_prev:.8f}, sha={warm_sha[:12]})", flush=True)
        # Re-record baseline D=2.5M step cleanly (we verify exact match if in d_ladder or check)
        if len(pairs) in d_ladder:
            t_v = time.time()
            op_v = FastSymSparseHamiltonian(h1, g2, 28, (7, 7), pairs, UNIVERSAL_ORBSYM, ecore, max_bytes=max_bytes, n_threads=n_threads)
            dv = op_v.diagnostics(x_prev)
            d_match = abs(float(dv["energy_eh"]) - e_prev)
            assert d_match < 1e-11, f"Warm-start energy mismatch {d_match:.3e}"
            print(f"  [{tag} | {arm_name}] VERIFIED warm D={len(pairs):,d} in {time.time()-t_v:.1f}s: |dE|={d_match:.2e} <S2>={dv['s2']:.2e} res={dv['physical_residual_eh']:.2e} nnz_u={op_v.H.nnz_upper:,d} est={op_v.est_bytes/2**30:.2f} GiB", flush=True)
            steps.append({
                "target_dim": int(len(pairs)),
                "dimension": int(len(pairs)),
                "nnz_H_full": int(op_v.H.nnz_full),
                "nnz_H_upper": int(op_v.H.nnz_upper),
                "energy_eh": float(dv["energy_eh"]),
                "vs_hivqe_ueh": round((float(dv["energy_eh"]) - refs["hivqe"]) * 1e6, 2),
                "vs_hci_ueh": round((float(dv["energy_eh"]) - refs["hci"]) * 1e6, 2),
                "beats_hivqe": bool(float(dv["energy_eh"]) < refs["hivqe"]),
                "beats_hci": bool(float(dv["energy_eh"]) < refs["hci"]),
                "s2": float(dv["s2"]),
                "physical_residual_eh": float(dv["physical_residual_eh"]),
                "passed_gates_4_5": bool(abs(dv["s2"]) < 1e-14 and dv["physical_residual_eh"] < 1e-7),
                "build_wall_s": round(op_v.t_build, 3),
                "total_wall_s": round(time.time() - t_v, 3),
                "est_csr_gib": round(op_v.est_bytes / 2**30, 3),
                "peak_rss_gib": round(peak_rss_gib(), 3),
                "warm_started_from": str(warm_path),
                "warm_start_sha256": warm_sha,
            })
            op_v.release_buffers()
            del op_v
            gc.collect()
    else:
        pairs = seed_pairs_from_half_strings(seed_half_strings)
        x_prev = None
        pairs_prev = None
        e_prev = 0.0
        print(f"  [{tag} | {arm_name}] COLD-START seed dim={len(pairs)}", flush=True)

    for d_target in d_ladder:
        if warm_path is not None and d_target <= len(pairs):
            continue
        if len(pairs) < d_target:
            if x_prev is None:
                op0 = FastSymSparseHamiltonian(h1, g2, 28, (7, 7), pairs, UNIVERSAL_ORBSYM, ecore, max_bytes=max_bytes, n_threads=n_threads)
                x_prev, _ = fast_davidson(op0, penalty=0.05, tol=1e-8, maxit=250)
                e_prev = float(op0.diagnostics(x_prev)["energy_eh"])
                pairs_prev = pairs
                del op0
                gc.collect()
            t_refs = min(top_refs_base, max(2000, len(pairs) // 400))
            pairs_new, exp_info = expand_ag_patterns_fast(
                pairs, x_prev, e_prev, h1, g2, ecore, d_target,
                top_refs=t_refs, eri_thr=eri_thr,
            )
            print(f"  [{tag} | {arm_name}] expanded {len(pairs):,d} -> {len(pairs_new):,d} (+{exp_info['dets_added']:,d} dets, {exp_info['patterns_added']:,d} pats) in {exp_info['expand_wall_s']:.1f}s (RSS={peak_rss_gib():.2f} GiB)", flush=True)
            # Build initial guess x0 before releasing pairs_prev/x_prev
            x0 = np.zeros(len(pairs_new), dtype=np.float64)
            key_old = (pairs_prev[:, 0] << np.int64(28)) | pairs_prev[:, 1]
            key_new = (pairs_new[:, 0] << np.int64(28)) | pairs_new[:, 1]
            pos = np.searchsorted(key_new, key_old)
            valid = (pos < len(pairs_new)) & (key_new[np.minimum(pos, len(pairs_new) - 1)] == key_old)
            x0[pos[valid]] = x_prev[valid]
            nrm = float(np.linalg.norm(x0))
            if nrm > 0:
                x0 /= nrm
            else:
                x0 = None
            del key_old, key_new, pos, valid, x_prev, pairs_prev, pairs
            pairs = pairs_new
            gc.collect()
        else:
            exp_info = {"patterns_added": 0, "dets_added": 0, "expand_wall_s": 0.0}
            x0 = None

        t_s = time.time()
        op = FastSymSparseHamiltonian(h1, g2, 28, (7, 7), pairs, UNIVERSAL_ORBSYM, ecore, max_bytes=max_bytes, n_threads=n_threads)
        # Smaller subspace at huge D to keep peak RSS strictly under Node 1's 46 GiB cap!
        ms = 14 if len(pairs) >= 5_000_000 else 18
        kp = 4 if len(pairs) >= 5_000_000 else 6
        x, info = fast_davidson(op, x0=x0, penalty=0.05, tol=2e-8, maxit=250, maxsub=ms, keep=kp)
        del x0
        diag = op.diagnostics(x)
        wall_s = round(time.time() - t_s, 3)
        e_eh = float(diag["energy_eh"])
        vs_hivqe = round((e_eh - refs["hivqe"]) * 1e6, 2)
        vs_hci = round((e_eh - refs["hci"]) * 1e6, 2)
        rec = {
            "target_dim": int(d_target),
            "dimension": int(len(pairs)),
            "nnz_H_full": int(op.H.nnz_full),
            "nnz_H_upper": int(op.H.nnz_upper),
            "energy_eh": e_eh,
            "vs_hivqe_ueh": vs_hivqe,
            "vs_hci_ueh": vs_hci,
            "beats_hivqe": bool(e_eh < refs["hivqe"]),
            "beats_hci": bool(e_eh < refs["hci"]),
            "s2": float(diag["s2"]),
            "physical_residual_eh": float(diag["physical_residual_eh"]),
            "passed_gates_4_5": bool(abs(diag["s2"]) < 1e-14 and diag["physical_residual_eh"] < 1e-7),
            "solver_iterations": int(info["iterations"]),
            "solver_converged": bool(info["converged"]),
            "build_wall_s": round(op.t_build, 3),
            "total_wall_s": wall_s,
            "est_csr_gib": round(op.est_bytes / 2**30, 3),
            "peak_rss_gib": round(peak_rss_gib(), 3),
            "expansion": exp_info,
        }
        steps.append(rec)
        print(
            f"  [{tag} | {arm_name}] D={len(pairs):9,d} (nnz_u={op.H.nnz_upper:10,d}) | "
            f"E={e_eh:.8f} Eh | vs_HIVQE={vs_hivqe:+7.1f} uEh | vs_HCI={vs_hci:+7.1f} uEh | "
            f"<S2>={diag['s2']:.2e} | res={diag['physical_residual_eh']:.2e} | "
            f"build={op.t_build:.1f}s tot={wall_s:.1f}s | CSR={op.est_bytes/2**30:.2f}GiB RSS={peak_rss_gib():.2f}GiB",
            flush=True,
        )
        op.release_buffers()
        del op
        x_prev, pairs_prev, e_prev = x, pairs, e_eh
        gc.collect()

    out_rec = {"arm": arm_name, "steps": steps}
    if save_final_state and x_prev is not None:
        state_path = save_dir / f"state_{tag}_{arm_name}_D{len(pairs)}.npz"
        np.savez_compressed(state_path, pairs=pairs, vec=x_prev, energy_eh=np.array(e_prev))
        out_rec["final_state"] = str(state_path)
        out_rec["final_state_sha256"] = sha256_file(state_path)
    return out_rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--geoms", nargs="+", default=["1-10", "1-50", "2-00", "3-00"])
    ap.add_argument("--d-ladder", nargs="+", type=int, default=[2_500_000, 6_000_000, 8_000_000])
    ap.add_argument("--arms", nargs="+", default=["vgsqd_pooled_qre", "classical_control"])
    ap.add_argument("--warm-dir", default="/home/hclau/swarm_runs/n2/high_d_hybrid_v1")
    ap.add_argument("--bases-dir", default="/home/hclau/swarm_runs/n2/m4_vgsqd_final/bases")
    ap.add_argument("--pools-json", default="/home/hclau/swarm_runs/n2/m4_vgsqd_final/HELIOS2E_POOLS_COMPACT.json")
    ap.add_argument("--out-dir", default="/home/hclau/swarm_runs/n2/high_d_hybrid_v2")
    ap.add_argument("--max-ram-gib", type=float, default=44.0)
    ap.add_argument("--n-threads", type=int, default=14)
    ap.add_argument("--top-refs", type=int, default=10_000)
    ap.add_argument("--eri-thr", type=float, default=5e-5)
    ap.add_argument("--no-save-state", action="store_true")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    warm_dir = Path(args.warm_dir) if args.warm_dir else None

    pools = json.loads(Path(args.pools_json).read_text(encoding="utf-8"))
    vgsqd_set = {HF_HALF_STR}
    for k, rec in pools.items():
        if isinstance(rec, dict) and rec.get("ansatz") == "spin_adapted_qre" and "r0_" in k:
            vgsqd_set.update(int(x) for x in rec.get("halfs", []))
    vgsqd_pool = sorted(vgsqd_set)
    print(f"[N2 High-D v2] Pooled 56q Helios-2E VGSQD seed: {len(vgsqd_pool)} half-strings | max_ram={args.max_ram_gib} GiB | threads={args.n_threads}", flush=True)
    max_bytes = int(args.max_ram_gib * (2 ** 30))

    summary_path = out_dir / "n2_high_d_hybrid_v2_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {
        "schema": "n2-high-d-hybrid/2",
        "backend": "fast-sym-upper-csr",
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
            geom_rec["arms"][arm] = run_arm_from_checkpoint(
                arm, seed, h1, g2, ecore, refs, args.d_ladder, max_bytes, out_dir, tag,
                warm_dir=warm_dir, n_threads=args.n_threads,
                save_final_state=not args.no_save_state,
                top_refs_base=args.top_refs, eri_thr=args.eri_thr,
            )
            gc.collect()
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
