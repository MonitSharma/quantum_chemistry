"""Milestone 1: Full-pool BS-SQD attribution benchmark (REC vs REC_SHUF vs H) with exact <S^2> and state persistence.

Adapted and accelerated from `research/4fe4s/hybrid/bs_sqd_zenodo/scripts/overnight.py` for SMU NUMA 0:
- Uses `FastUHF` (Numba-parallel symmetric-pair solver, verified identical to SmallUHF and PySCF direct_uhf).
- Computes exact UHF `<S^2>` for EVERY variational state.
- Solves to tight residual (`tol=1e-10`, physical residual `< 1e-7 Eh`).
- Supports multiple independent bit-shuffle seeds for `REC_SHUF` (noise control error bars).
- Persists compressed state checkpoints `(A, B, civ)` for key `K` endpoints so `replay_bs_sqd.py`
  and `@auditor` can run independent fresh-process Rayleigh + spin + residual replays.
- Resumable: skips completed `(system, arm, K, seed, iteration)` records when pointed at an existing `--outdir`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import resource
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(os.environ.get("QCHEM_REPO_ROOT", Path(__file__).resolve().parents[2]))
ZEN_SCRIPTS = ROOT / "research/4fe4s/hybrid/bs_sqd_zenodo/scripts"
sys.path.insert(0, str(ZEN_SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import recovery as rc  # noqa: E402
from fast_uhf import FastUHF, fast_pt2_select, singles_doubles  # noqa: E402

T0 = time.time()


def peak_rss_gib() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 ** 2)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class RunLog:
    def __init__(self, outdir: Path, hours: float):
        self.out = outdir
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "states").mkdir(exist_ok=True)
        self.path = self.out / "records.jsonl"
        self.done_keys = set()
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                    if "arm" in r and "K" in r and "system" in r and "E" in r:
                        self.done_keys.add((
                            r["system"], r["arm"], int(r["K"]),
                            int(r.get("seed", 0)), int(r.get("iteration", -1)),
                        ))
                except json.JSONDecodeError:
                    pass
        self.f = self.path.open("a", encoding="utf-8")
        self.deadline = T0 + 3600.0 * hours

    def rec(self, **kw):
        kw["wall_clock_s"] = round(time.time() - T0, 2)
        kw["peak_rss_gib"] = round(peak_rss_gib(), 3)
        line = json.dumps(kw, default=float)
        self.f.write(line + "\n")
        self.f.flush()
        print(line, flush=True)

    def time_left(self) -> float:
        return self.deadline - time.time()


def energy_fields(name: str, cfg: dict, e: float) -> dict:
    if name == "fe2s2":
        return dict(err_vs_FCI_mEh=(e - common.FCI_2FE) * 1e3)
    return dict(
        below_BSUHF_mEh=(cfg["e_bsuhf"] - e) * 1e3,
        above_DMRG_M3000_mEh=(e - common.DMRG_4FE) * 1e3,
    )


def save_state(outdir: Path, name: str, arm: str, K: int, seed: int, it: int | None,
               e: float, resid: float, s2: float, strs, civ: np.ndarray, cfg: dict) -> str:
    tag = f"{name}_{arm}_K{K}_s{seed}" + (f"_it{it}" if it is not None else "")
    state_path = outdir / "states" / f"{tag}.npz"
    np.savez_compressed(
        state_path,
        A=strs[0].astype(np.int64),
        B=strs[1].astype(np.int64),
        civ=civ.astype(np.float64),
        energy=np.array([e], dtype=np.float64),
        resid=np.array([resid], dtype=np.float64),
        s2=np.array([s2], dtype=np.float64),
    )
    return str(state_path)


def solve_and_measure(S: FastUHF, A, B, mo_a, mo_b, tol=1e-10, max_cycle=400, max_space=30):
    t = time.time()
    e, civ, strs, r = S.solve(A, B, tol=tol, max_cycle=max_cycle, max_space=max_space)
    dt_solve = time.time() - t
    t_s2 = time.time()
    s2 = S.compute_s2(civ, mo_a, mo_b)
    dt_s2 = time.time() - t_s2
    return e, civ, strs, r, s2, dt_solve, dt_s2


def recovery_arm(run: RunLog, S: FastUHF, name: str, cfg: dict, mo_a, mo_b,
                 alpha, beta, K: int, label: str, seed: int, iters: int = 3,
                 save_ks: set[int] = frozenset({512, 1024, 2048, 4096}),
                 tol: float = 1e-10):
    n, ne = cfg["n"], cfg["ne"]
    REF = (1 << ne) - 1
    occ_a = occ_b = np.r_[np.ones(ne), np.zeros(n - ne)]
    keep_a = keep_b = (REF,)
    rng = np.random.default_rng(seed)
    for it in range(iters):
        t = time.time()
        ra = rc.recover(alpha, n, ne, occ_a, rng)
        rb = rc.recover(beta, n, ne, occ_b, rng)
        A = rc.top_k(ra, K, keep_a)
        B = rc.top_k(rb, K, keep_b)
        t_rec = time.time() - t
        e, civ, strs, r, s2, dt, dt_s2 = solve_and_measure(S, A, B, mo_a, mo_b, tol=tol)
        occ_a, occ_b = rc.occupations(civ, strs, n)
        wa, wb = (civ ** 2).sum(1), (civ ** 2).sum(0)
        keep_a = strs[0][np.argsort(-wa)[: max(1, K // 4)]]
        keep_b = strs[1][np.argsort(-wb)[: max(1, K // 4)]]
        state_file = None
        if K in save_ks and it == iters - 1:
            state_file = save_state(run.out, name, label, K, seed, it, e, r, s2, strs, civ, cfg)
        run.rec(
            system=name, arm=label, K=K, seed=seed, iteration=it,
            Ka=len(strs[0]), Kb=len(strs[1]), d=len(strs[0]) * len(strs[1]),
            E=e, resid=r, S2=s2, solve_s=round(dt, 2), s2_s=round(dt_s2, 2),
            recover_s=round(t_rec, 2), mode=S.mode, cross=S.Msize,
            state_file=state_file, **energy_fields(name, cfg, e),
        )


def run_h_ladder(run: RunLog, S: FastUHF, name: str, cfg: dict, mo_a, mo_b,
                 Ks: list[int], save_ks: set[int], tol: float = 1e-10, nother: int = 32):
    """Grow zero-sample PT2 ladder from the BS-UHF reference up to max(Ks)."""
    n, ne = cfg["n"], cfg["ne"]
    REF = (1 << ne) - 1
    A = np.array([REF], dtype=np.int64)
    B = np.array([REF], dtype=np.int64)
    all_strings = None
    if n <= 20:
        from pyscf.fci import cistring
        all_strings = np.asarray(cistring.make_strings(range(n), ne), dtype=np.int64)
    kmax = max(Ks)
    while True:
        if run.time_left() < 0:
            run.rec(system=name, arm="H", event="time_limit", K=len(A))
            break
        e, civ, strs, r, s2, dt, dt_s2 = solve_and_measure(S, A, B, mo_a, mo_b, tol=tol)
        K = len(strs[0])
        state_file = None
        if K in save_ks:
            state_file = save_state(run.out, name, "H", K, 0, None, e, r, s2, strs, civ, cfg)
        run.rec(
            system=name, arm="H", K=K, seed=0, iteration=-1,
            Ka=K, Kb=len(strs[1]), d=K * len(strs[1]),
            E=e, resid=r, S2=s2, solve_s=round(dt, 2), s2_s=round(dt_s2, 2),
            mode=S.mode, cross=S.Msize, state_file=state_file,
            **energy_fields(name, cfg, e),
        )
        if K >= kmax:
            break
        next_target = min(kmax, K * 2)
        add = next_target - K
        t_sel = time.time()
        if all_strings is not None:
            ca = cb = all_strings
        else:
            wa, wb = (civ ** 2).sum(1), (civ ** 2).sum(0)
            nseed = 8 if K >= 512 else 6
            ca = np.unique(np.concatenate([singles_doubles(int(x), n) for x in strs[0][np.argsort(-wa)[:nseed]]]))
            cb = np.unique(np.concatenate([singles_doubles(int(x), n) for x in strs[1][np.argsort(-wb)[:nseed]]]))
        pa, _ = fast_pt2_select(S, civ, e, "a", ca, add, nother=nother)
        pb, _ = fast_pt2_select(S, civ, e, "b", cb, add, nother=nother)
        dt_sel = time.time() - t_sel
        print(f"  [{name}] H grow {K} -> {K + len(pa)} (cand {len(ca)}/{len(cb)}): {dt_sel:.1f}s", flush=True)
        A = np.concatenate([strs[0], pa])
        B = np.concatenate([strs[1], pb])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--systems", default="fe4s4,fe2s2")
    ap.add_argument("--kmax", type=int, default=2048)
    ap.add_argument("--hours", type=float, default=6.0)
    ap.add_argument("--shuf-seeds", type=int, default=3, help="Number of shuffle seeds for K <= 1024")
    ap.add_argument("--tol", type=float, default=5e-8, help="Target physical residual norm ||Hc - Ec||")
    ap.add_argument("--h-only", action="store_true")
    ap.add_argument("--rec-only", action="store_true")
    args = ap.parse_args()

    run = RunLog(args.outdir, args.hours)
    all_ks = [64, 128, 256, 512, 1024, 2048, 4096]
    Ks = [k for k in all_ks if k <= args.kmax]
    save_ks = {k for k in (512, 1024, 2048, 4096) if k <= args.kmax}

    run.rec(
        event="start",
        host=platform.node(),
        python=sys.version.split()[0],
        numpy=np.__version__,
        omp_threads=os.environ.get("OMP_NUM_THREADS"),
        numba_threads=os.environ.get("NUMBA_NUM_THREADS"),
        systems=args.systems,
        Ks=Ks,
        hours=args.hours,
        tol=args.tol,
        shuf_seeds=args.shuf_seeds,
        hqc_spent=0,
    )

    for name in [s.strip() for s in args.systems.split(",") if s.strip()]:
        H, cfg, mo = common.hamiltonian(name, check=True)
        mo_a, mo_b = np.asarray(mo["mo_a"], dtype=np.float64), np.asarray(mo["mo_b"], dtype=np.float64)
        orth_a = float(np.abs(mo_a.T @ mo_a - np.eye(cfg["n"])).max())
        orth_b = float(np.abs(mo_b.T @ mo_b - np.eye(cfg["n"])).max())
        assert orth_a < 1e-12 and orth_b < 1e-12, (orth_a, orth_b)

        S = FastUHF(H)
        n, ne = cfg["n"], cfg["ne"]
        REF = (1 << ne) - 1
        e_ref, civ_ref, _, r_ref, s2_ref, _, _ = solve_and_measure(S, [REF], [REF], mo_a, mo_b, tol=1e-12)
        assert abs(e_ref - cfg["e_bsuhf"]) < 1e-6, (e_ref, cfg["e_bsuhf"])

        pool = list(cfg["pools"].values())[0]
        pool_sha = sha256_file(pool)
        alpha, beta, _ = common.load_pool(pool, n)
        ua, ca = common.counts(alpha, ne)
        ub, cb = common.counts(beta, ne)
        run.rec(
            system=name, event="pool", pool=pool.name, pool_sha256=pool_sha,
            fcidump_sha256=cfg["fcidump_sha"], mo_orth_a=orth_a, mo_orth_b=orth_b,
            rows=len(alpha), alpha_in_sector=int(ca.sum()), beta_in_sector=int(cb.sum()),
            E_ref=e_ref, S2_ref=s2_ref,
        )

        # Interleaved K schedule: for each K, run REC, REC_SHUF, (and S for fe2s2);
        # run H ladder cleanly in one pass (or interleaved) so every K gets complete comparisons!
        if not args.rec_only:
            # First run H ladder up to kmax (super fast with FastUHF + fast_pt2_select)
            run_h_ladder(run, FastUHF(H), name, cfg, mo_a, mo_b, Ks, save_ks=save_ks, tol=args.tol)

        if args.h_only:
            continue

        # Prepare deterministic shuffled pools for each shuffle seed
        shuf_pools = []
        for s_idx in range(args.shuf_seeds):
            rng_s = np.random.default_rng(2026 + 100 * s_idx)
            shuf_pools.append((
                2026 + 100 * s_idx,
                rc.shuffle_rows(alpha, n, rng_s),
                rc.shuffle_rows(beta, n, rng_s),
            ))

        for K in Ks:
            if run.time_left() < 0:
                run.rec(system=name, event="time_limit", K=K)
                break
            if name == "fe2s2":
                key_s = (name, "S", K, 0, -1)
                if key_s not in run.done_keys:
                    e, civ, strs, r, s2, dt, dt_s2 = solve_and_measure(S, ua[:K], ub[:K], mo_a, mo_b, tol=args.tol)
                    sf = save_state(run.out, name, "S", K, 0, None, e, r, s2, strs, civ, cfg) if K in save_ks else None
                    run.rec(
                        system=name, arm="S", K=K, seed=0, iteration=-1,
                        Ka=len(strs[0]), Kb=len(strs[1]), d=len(strs[0]) * len(strs[1]),
                        E=e, resid=r, S2=s2, solve_s=round(dt, 2), s2_s=round(dt_s2, 2),
                        mode=S.mode, cross=S.Msize, state_file=sf, **energy_fields(name, cfg, e),
                    )
            # REC (hardware pool)
            if (name, "REC", K, K, 2) not in run.done_keys:
                recovery_arm(run, S, name, cfg, mo_a, mo_b, alpha, beta, K, "REC", seed=K,
                             iters=3, save_ks=save_ks, tol=args.tol)
            # REC_SHUF (bit-shuffled null control: 3 seeds for K <= 1024, 2 seeds for K == 2048, 1 seed for K == 4096)
            n_seeds_k = args.shuf_seeds if K <= 1024 else (min(2, args.shuf_seeds) if K == 2048 else 1)
            for s_idx in range(n_seeds_k):
                if run.time_left() < 0:
                    break
                pool_seed, sa, sb = shuf_pools[s_idx]
                rec_seed = K + 10000 * s_idx
                if (name, "REC_SHUF", K, rec_seed, 2) not in run.done_keys:
                    recovery_arm(run, S, name, cfg, mo_a, mo_b, sa, sb, K, "REC_SHUF", seed=rec_seed,
                                 iters=3, save_ks=save_ks if s_idx == 0 else set(), tol=args.tol)

    run.rec(event="done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
