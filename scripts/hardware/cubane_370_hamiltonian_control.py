"""Matched 370-configuration control for the archived Helios-1 72-qubit Fe4S4 shots.

Question: do the 370 distinct measured (alpha, beta) determinants beat 370
configurations picked from the Hamiltonian alone, when every arm goes through
the same singlet-projected Rayleigh-Ritz solver and the same expansion rule?

No new shots: this reads the archived job 5f665668-d0e7-480c-a24c-b08e01b357c8.

Arms (each is 370 distinct spatial occupations with 27 alpha + 27 beta electrons):
  A        measured: the 370 particle-valid distinct determinants in the archive.
  B_K{K}   Hamiltonian-picked, zero samples: product-space PT2 ladder (FastUHF and
           fast_pt2_select, the rule of the Kingston "H" control) grown from the
           Helios circuit's own reference determinant up to K strings per spin;
           the 370 spatial occupations with the largest summed CI weight are kept,
           each represented by its largest-|c| determinant.
  C_occ    occupation-preserving shuffles of A: checkerboard swaps on the alpha and
           beta occupation matrices keep every shot's electron counts and every
           orbital's alpha/beta occupation frequency, and break joint patterns.
  C_rand   uniformly random 27/27 determinants.

Solver: Rayleigh-Ritz over the exact singlet projections of the determinants,
the same construction as cubane_hardware_singlet_energy.py (its helpers are
imported, not copied).

Stage 2, one fixed expansion for every arm: seeds are determinants whose |c| in
the arm's 370 Ritz vector is >= 1e-3 (at most 64, largest first). Candidates are
all single and double excitations of the seeds whose spatial occupation is not
already present. Each candidate gets the Epstein-Nesbet PT2 score
(sum_i c_i H_ai)^2 / max(H_aa - E0, 1e-4) with raw determinant matrix elements;
each occupation keeps its best-scoring determinant; the top M occupations are
added and the enlarged set is re-solved with the same singlet solver.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.linalg import eigh

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts/track_c"), str(ROOT / "scripts/hardware"),
                str(ROOT / "scripts/fe4s4_swarm")]
import cubane_hardware_singlet_energy as cs  # noqa: E402
from chemistry.budget_sqd.determinants import Determinant  # noqa: E402
from chemistry.budget_sqd.dynamic_sci import _diagonal, joint_matrix_element  # noqa: E402
from n2_core_logical_422_qpe import read_fcidump_numpy  # noqa: E402

SHOTS = ROOT / "results/hardware_track_a_helios1/track_a1_fe4s4_72q_helios1_500shots_dedup.npz"
FCIDUMP = ROOT / "results/helios1_pathways_n2_followup/fe4s4_p2b.fcidump"
SHOTS_SHA = "2f4f5e8fe2997855745d018e149b01cf310b5e5f56d8bfa9312093d0a344a097"
H_SHA = "ba2838015618fd2fc097f40c84046a7b309e49cd501ee4943334ca75e3e39d6f"
# Circuit reference determinant of frag4_sqdmrg_seed_72q, as recorded in
# results/hardware_track_a_helios1/track_a_helios1_HARVESTED_FINAL.json.
REF_A = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 21, 22, 23, 24, 25, 27, 29, 30, 34]
REF_B = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 18, 19, 20, 24, 26, 28, 31, 32, 33, 34, 35]
E_DMRG_M3000 = -327.24004449465826
E_A_ARCHIVED = -326.8681042798675
N, NE, NORB = 370, 27, 36
SEED_CUT, SEED_MAX, DENOM_FLOOR = 1e-3, 64, 1e-4

HAM = None   # (norb, h, g, e0), inherited by forked workers
DETS = OCCS = NORM = None


def mask(orbs):
    return sum(1 << p for p in orbs)


def occ_key(d):
    return (d.alpha ^ d.beta, d.alpha & d.beta)


def sha_of(dets):
    text = "\n".join(f"{d.alpha:x},{d.beta:x}" for d in sorted(dets, key=lambda d: (d.alpha, d.beta)))
    return hashlib.sha256(text.encode()).hexdigest()


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


# ---------------------------------------------------------------- singlet solver
def _element(i, j):
    norb, h, g, e0 = HAM
    return sum(joint_matrix_element(DETS[i], mid, norb, h, g, e0) * cs.overlap(mid, DETS[j])
               for mid in cs.neighbors(DETS[i], DETS[j])) / (NORM[i] * NORM[j])


def _row(i):
    s1, d1 = OCCS[i]
    out = []
    for j in range(i + 1):
        s2, d2 = OCCS[j]
        if ((s1 | d1) ^ (s2 | d2)).bit_count() + (d1 ^ d2).bit_count() > 4:
            continue
        val = _element(i, j)
        if val != 0.0:
            out.append((j, val))
    return i, out


def singlet_ritz(dets, procs):
    global DETS, OCCS, NORM
    DETS = list(dets)
    OCCS = [occ_key(d) for d in DETS]
    assert len(set(OCCS)) == len(DETS), "spatial occupations must be distinct"
    assert all(d.alpha.bit_count() == d.beta.bit_count() == NE for d in DETS)
    NORM = np.array([math.sqrt(cs.overlap(d, d)) for d in DETS])
    n = len(DETS)
    t = time.time()
    H = np.zeros((n, n))
    with Pool(procs) as pool:
        for i, row in pool.imap_unordered(_row, range(n - 1, -1, -1), chunksize=max(1, n // (procs * 8))):
            for j, v in row:
                H[i, j] = H[j, i] = v
    lower = np.argwhere(np.tril(np.abs(H) > 1e-9, -1))
    rng = np.random.default_rng(0)
    checked = 0
    for i, j in lower[rng.permutation(len(lower))[:45]]:
        assert abs(_element(int(j), int(i)) - H[i, j]) < 2e-10, (i, j)
        checked += 1
    E, C = eigh(H, subset_by_index=[0, 0])
    c = C[:, 0]
    res = float(np.linalg.norm(H @ c - E[0] * c))
    assert res < 1e-9 and (checked > 0 or len(lower) == 0)
    return dict(energy_eh=float(E[0]), gap_to_dmrg_meh=1000 * (float(E[0]) - E_DMRG_M3000),
                residual_eh=res, dimension=n, symmetric_pairs_checked=checked,
                stored_elements=int((np.abs(H) > 0).sum()), seconds=round(time.time() - t, 1),
                occupation_sha256=sha_of(DETS)), c


# ---------------------------------------------------------------- arms
def measured_arm():
    assert hashlib.sha256(SHOTS.read_bytes()).hexdigest() == SHOTS_SHA
    z = np.load(SHOTS)
    dets = [Determinant(int(a), int(b)) for a, b in zip(z["alphas"], z["betas"])
            if int(a).bit_count() == int(b).bit_count() == NE]
    assert len(dets) == len({occ_key(d) for d in dets}) == N
    return dets


def hamiltonian_ladder(kmax, nseed=8, nother=32):
    from fast_uhf import FastUHF, fast_pt2_select, singles_doubles
    norb, h, g, e0 = HAM
    S = FastUHF(SimpleNamespace(norb=norb, h1a=h, h1b=h, eaa=g, ebb=g, eab=g, ecore=e0))
    A = np.array([mask(REF_A)], dtype=np.int64)
    B = np.array([mask(REF_B)], dtype=np.int64)
    states, log = {}, []
    while True:
        t = time.time()
        e, civ, strs, r = S.solve(A, B, tol=1e-10, max_cycle=400, max_space=30)
        K = len(strs[0])
        log.append(dict(Ka=K, Kb=len(strs[1]), d=K * len(strs[1]), energy_eh=float(e),
                        gap_to_dmrg_meh=1000 * (float(e) - E_DMRG_M3000), residual=float(r),
                        seconds=round(time.time() - t, 2)))
        print(f"  H ladder K={K}x{len(strs[1])}: E={e:.8f} res={r:.1e}", flush=True)
        states[K] = (float(e), civ.copy(), (strs[0].copy(), strs[1].copy()))
        if K >= kmax:
            break
        add = min(kmax, 2 * K) - K
        wa, wb = (civ ** 2).sum(1), (civ ** 2).sum(0)
        ca = np.unique(np.concatenate([singles_doubles(int(x), norb) for x in strs[0][np.argsort(-wa)[:nseed]]]))
        cb = np.unique(np.concatenate([singles_doubles(int(x), norb) for x in strs[1][np.argsort(-wb)[:nseed]]]))
        pa, _ = fast_pt2_select(S, civ, e, "a", ca, add, nother=nother)
        pb, _ = fast_pt2_select(S, civ, e, "b", cb, add, nother=nother)
        A = np.concatenate([strs[0], pa])
        B = np.concatenate([strs[1], pb])
    return states, log


def check_ladder(state):
    """Cross-check FastUHF against joint_matrix_element on a small product space."""
    norb, h, g, e0 = HAM
    e, _, (A, B) = state
    dets = [Determinant(int(a), int(b)) for a in A for b in B]
    M = np.array([[joint_matrix_element(x, y, norb, h, g, e0) for y in dets] for x in dets])
    ref = float(eigh(M, eigvals_only=True, subset_by_index=[0, 0])[0])
    assert abs(ref - e) < 1e-8, (ref, e)
    return abs(ref - e)


def top_occupations(state, n=N):
    _, civ, (A, B) = state
    weight, best = {}, {}
    for ia, a in enumerate(A):
        for ib, b in enumerate(B):
            c = float(civ[ia, ib])
            d = Determinant(int(a), int(b))
            k = occ_key(d)
            weight[k] = weight.get(k, 0.0) + c * c
            if k not in best or abs(c) > best[k][0]:
                best[k] = (abs(c), d)
    keys = sorted(weight, key=lambda k: (-weight[k], k))
    if len(keys) < n:
        return None, len(keys)
    chosen = keys[:n]
    return [best[k][1] for k in chosen], float(sum(weight[k] for k in chosen))


def checkerboard(M, rng, sweeps):
    M = M.copy()
    rows, cols = M.shape
    attempts = sweeps * int(M.sum())
    r = rng.integers(0, rows, size=(attempts, 2))
    c = rng.integers(0, cols, size=(attempts, 2))
    for (r1, r2), (c1, c2) in zip(r.tolist(), c.tolist()):
        if M[r1, c1] and M[r2, c2] and not M[r1, c2] and not M[r2, c1]:
            M[r1, c1] = M[r2, c2] = 0
            M[r1, c2] = M[r2, c1] = 1
    return M


def to_matrix(ints):
    return np.array([[(x >> p) & 1 for p in range(NORB)] for x in ints], dtype=np.int8)


def from_matrix(M):
    return [int(sum(1 << p for p in np.flatnonzero(row))) for row in M]


def occupation_shuffle(measured, seed, sweeps=100):
    rng = np.random.default_rng(seed)
    Ma = to_matrix([d.alpha for d in measured])
    Mb = to_matrix([d.beta for d in measured])
    for _ in range(50):
        Ma, Mb = checkerboard(Ma, rng, sweeps), checkerboard(Mb, rng, sweeps)
        dets = [Determinant(a, b) for a, b in zip(from_matrix(Ma), from_matrix(Mb))]
        if len({occ_key(d) for d in dets}) == len(dets):
            break
    else:
        raise RuntimeError("could not reach distinct occupations")
    ref_a, ref_b = to_matrix([d.alpha for d in measured]), to_matrix([d.beta for d in measured])
    assert (Ma.sum(1) == NE).all() and (Mb.sum(1) == NE).all()
    assert (Ma.sum(0) == ref_a.sum(0)).all() and (Mb.sum(0) == ref_b.sum(0)).all()
    return dets


def uniform_random(seed):
    rng = np.random.default_rng(seed)
    dets, seen = [], set()
    while len(dets) < N:
        d = Determinant(mask(rng.choice(NORB, NE, replace=False)), mask(rng.choice(NORB, NE, replace=False)))
        if occ_key(d) not in seen:
            seen.add(occ_key(d))
            dets.append(d)
    return dets


# ---------------------------------------------------------------- expansion
def _excitations(a, b):
    occ_a = [p for p in range(NORB) if a >> p & 1]
    occ_b = [p for p in range(NORB) if b >> p & 1]
    vir_a = [p for p in range(NORB) if not a >> p & 1]
    vir_b = [p for p in range(NORB) if not b >> p & 1]
    sa = [(a ^ (1 << i) ^ (1 << x)) for i in occ_a for x in vir_a]
    sb = [(b ^ (1 << i) ^ (1 << x)) for i in occ_b for x in vir_b]
    for t in sa:
        yield t, b
    for t in sb:
        yield a, t
    for n1, i in enumerate(occ_a):
        for j in occ_a[n1 + 1:]:
            for m1, x in enumerate(vir_a):
                for y in vir_a[m1 + 1:]:
                    yield a ^ (1 << i) ^ (1 << j) ^ (1 << x) ^ (1 << y), b
    for n1, i in enumerate(occ_b):
        for j in occ_b[n1 + 1:]:
            for m1, x in enumerate(vir_b):
                for y in vir_b[m1 + 1:]:
                    yield a, b ^ (1 << i) ^ (1 << j) ^ (1 << x) ^ (1 << y)
    for ta in sa:
        for tb in sb:
            yield ta, tb


def _numerators(task):
    a, b, c = task
    norb, h, g, e0 = HAM
    src = Determinant(a, b)
    out = {}
    for ta, tb in _excitations(a, b):
        v = joint_matrix_element(Determinant(ta, tb), src, norb, h, g, e0)
        if v != 0.0:
            out[(ta, tb)] = c * v
    return out


def diagonals(keys):
    norb, h, g, e0 = HAM
    a = np.array([k[0] for k in keys], dtype=np.int64)
    b = np.array([k[1] for k in keys], dtype=np.int64)
    bits = np.arange(norb, dtype=np.int64)
    J = np.einsum("iijj->ij", g)
    K = np.einsum("ijji->ij", g)
    JK = J - K
    out = np.empty(len(keys))
    for lo in range(0, len(keys), 500_000):
        na = ((a[lo:lo + 500_000, None] >> bits) & 1).astype(np.float64)
        nb = ((b[lo:lo + 500_000, None] >> bits) & 1).astype(np.float64)
        out[lo:lo + len(na)] = (e0 + (na + nb) @ np.diag(h) + 0.5 * ((na @ JK) * na).sum(1)
                                + 0.5 * ((nb @ JK) * nb).sum(1) + ((na @ J) * nb).sum(1))
    return out


def expand(dets, coeffs, energy, n_add, procs):
    order = np.argsort(-np.abs(coeffs))
    seeds = [int(i) for i in order if abs(coeffs[i]) >= SEED_CUT][:SEED_MAX]
    t = time.time()
    num = {}
    with Pool(procs) as pool:
        for part in pool.imap_unordered(_numerators, [(dets[i].alpha, dets[i].beta, float(coeffs[i])) for i in seeds]):
            for k, v in part.items():
                num[k] = num.get(k, 0.0) + v
    present = {occ_key(d) for d in dets}
    keys = [k for k in num if (k[0] ^ k[1], k[0] & k[1]) not in present]
    hd = diagonals(keys)
    norb, h, g, e0 = HAM
    rng = np.random.default_rng(1)
    for idx in rng.choice(len(keys), size=min(20, len(keys)), replace=False):
        k = keys[idx]
        assert abs(hd[idx] - _diagonal(Determinant(*k), norb, h, g, e0)) < 1e-9
    vals = np.array([num[k] for k in keys])
    score = vals ** 2 / np.maximum(hd - energy, DENOM_FLOOR)
    picked, seen = [], set()
    for idx in np.argsort(-score, kind="stable"):
        k = keys[idx]
        ok = (k[0] ^ k[1], k[0] & k[1])
        if ok in seen:
            continue
        seen.add(ok)
        picked.append((Determinant(*k), float(score[idx])))
        if len(picked) == n_add:
            break
    info = dict(n_seeds=len(seeds), n_candidate_dets=len(keys), n_added=len(picked),
                pt2_added_sum_eh=-float(sum(s for _, s in picked)),
                pt2_all_candidates_eh=-float(score.sum()), seconds=round(time.time() - t, 1))
    return [d for d, _ in picked], info


# ---------------------------------------------------------------- driver
def main():
    global HAM
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", type=Path, required=True)
    ap.add_argument("--procs", type=int, default=16)
    ap.add_argument("--kmax", type=int, default=64)
    ap.add_argument("--shuffle-seeds", type=int, default=10)
    ap.add_argument("--random-seeds", type=int, default=5)
    ap.add_argument("--expand-sizes", default="370,1110", help="numbers of occupations added in stage 2")
    ap.add_argument("--expand-arms", default="A,B_K64,C_occ_s0,C_occ_s1,C_occ_s2,C_rand_s0")
    args = ap.parse_args()
    out = args.outdir
    out.mkdir(parents=True, exist_ok=True)
    assert hashlib.sha256(FCIDUMP.read_bytes()).hexdigest() == H_SHA
    norb, nelec, e0, h, g, sha = read_fcidump_numpy(FCIDUMP)
    assert (norb, nelec) == (NORB, 2 * NE) and sha == H_SHA
    HAM = (norb, h, g, e0)
    sizes = [int(x) for x in args.expand_sizes.split(",") if x]
    protocol = dict(
        question="370 measured Helios determinants vs 370 Hamiltonian-picked, same solver and expansion",
        shots=str(SHOTS.relative_to(ROOT)), shots_sha256=SHOTS_SHA, hamiltonian_sha256=H_SHA,
        helios_job="5f665668-d0e7-480c-a24c-b08e01b357c8", new_hqc=0,
        reference_alpha=REF_A, reference_beta=REF_B, dmrg_m3000_reference_eh=E_DMRG_M3000,
        solver="singlet-projected Rayleigh-Ritz (cubane_hardware_singlet_energy helpers)",
        arm_B="FastUHF product-space PT2 ladder from circuit reference, K doubling to kmax, "
              "nseed=8 strings, nother=32; top 370 occupations by summed CI weight",
        arm_C_occ="checkerboard swaps (100 sweeps per round) on alpha and beta occupation matrices; "
                  "row and column sums preserved; repeated until occupations distinct",
        arm_C_rand="uniform random 27/27 determinants, distinct occupations",
        expansion=dict(seed_cut=SEED_CUT, seed_max=SEED_MAX, denominator_floor=DENOM_FLOOR,
                       candidates="all singles and doubles of seeds with new spatial occupation",
                       score="EN-PT2 with raw determinant elements", added=sizes, arms=args.expand_arms),
        kmax=args.kmax, shuffle_seeds=list(range(args.shuffle_seeds)),
        random_seeds=[100 + s for s in range(args.random_seeds)], procs=args.procs,
        host=platform.node(), python=sys.version.split()[0], numpy=np.__version__, pid=os.getpid(),
    )
    write_json(out / "protocol.json", protocol)
    result = dict(arms={}, expansion={}, ladder=None)
    sets, vecs = {}, {}

    def run_arm(name, dets, **extra):
        print(f"[{time.strftime('%H:%M:%S')}] arm {name} ({len(dets)} occupations)", flush=True)
        info, c = singlet_ritz(dets, args.procs)
        info.update(extra)
        result["arms"][name] = info
        sets[name], vecs[name] = dets, c
        np.savez_compressed(out / f"arm_{name}.npz", alphas=np.array([d.alpha for d in dets], dtype=np.int64),
                            betas=np.array([d.beta for d in dets], dtype=np.int64), coefficients=c)
        write_json(out / "result.json", result)
        print(f"    E={info['energy_eh']:.8f}  gap={info['gap_to_dmrg_meh']:.2f} mEh  ({info['seconds']} s)", flush=True)

    measured = measured_arm()
    run_arm("A", measured, source="archived Helios-1 shots")
    assert abs(result["arms"]["A"]["energy_eh"] - E_A_ARCHIVED) < 1e-8, "did not reproduce archived 370 energy"

    ref = Determinant(mask(REF_A), mask(REF_B))
    info, _ = singlet_ritz([ref], 1)
    result["reference_singlet_eh"] = info["energy_eh"]
    result["reference_raw_det_eh"] = float(_diagonal(ref, *HAM))

    states, log = hamiltonian_ladder(args.kmax)
    result["ladder"] = log
    result["ladder_crosscheck_abs_eh"] = check_ladder(states[4])
    measured_keys = {occ_key(d) for d in measured}
    for K in sorted(states):
        if K < 32:
            continue
        dets, w = top_occupations(states[K])
        if dets is None:
            result["arms"][f"B_K{K}"] = dict(skipped=f"only {w} occupations in product space")
            continue
        run_arm(f"B_K{K}", dets, product_space_weight_captured=w,
                shared_occupations_with_A=len(measured_keys & {occ_key(d) for d in dets}))

    for s in range(args.shuffle_seeds):
        run_arm(f"C_occ_s{s}", occupation_shuffle(measured, s), seed=s)
    for s in range(args.random_seeds):
        run_arm(f"C_rand_s{s}", uniform_random(100 + s), seed=100 + s)

    occ = [result["arms"][k]["energy_eh"] for k in result["arms"] if k.startswith("C_occ")]
    rnd = [result["arms"][k]["energy_eh"] for k in result["arms"] if k.startswith("C_rand")]
    result["summary_370"] = dict(
        A=result["arms"]["A"]["energy_eh"],
        B={k: v["energy_eh"] for k, v in result["arms"].items() if k.startswith("B_") and "energy_eh" in v},
        C_occ_mean=float(np.mean(occ)), C_occ_std=float(np.std(occ, ddof=1)) if len(occ) > 1 else None,
        C_occ_min=float(np.min(occ)), C_rand_mean=float(np.mean(rnd)) if rnd else None,
    )
    write_json(out / "result.json", result)

    for name in [x for x in args.expand_arms.split(",") if x in sets]:
        base, c, e = sets[name], vecs[name], result["arms"][name]["energy_eh"]
        added, info = expand(base, c, e, max(sizes), args.procs)
        result["expansion"][name] = dict(selection=info, sizes={})
        for m in sizes:
            print(f"[{time.strftime('%H:%M:%S')}] expand {name} +{m}", flush=True)
            sol, _ = singlet_ritz(base + added[:m], args.procs)
            result["expansion"][name]["sizes"][str(len(base) + m)] = sol
            write_json(out / "result.json", result)
            print(f"    E={sol['energy_eh']:.8f}  gap={sol['gap_to_dmrg_meh']:.2f} mEh  ({sol['seconds']} s)", flush=True)
    result["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    write_json(out / "result.json", result)
    print("done", flush=True)


if __name__ == "__main__":
    main()
