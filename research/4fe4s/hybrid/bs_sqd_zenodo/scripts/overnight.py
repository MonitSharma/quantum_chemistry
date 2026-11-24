"""Matched-subspace comparison on the full BS-SQD hardware pools (designed for one overnight laptop run).

Arms, all on product spaces A x B with |A| = |B| = K strings per spin, BS-UHF basis:
  REC      SQD-style configuration recovery of every hardware row, 3 self-consistent iterations,
           top-K recovered strings per spin (with carry-over of the previous solution's top K/4)
  REC_SHUF the same recovery applied to rows whose bits were shuffled inside each half (noise control)
  H        no samples: second-order (PT2) string selection grown from the BS-UHF reference
Order: for each K (64 -> kmax) every arm runs before K doubles, so a time-limited run still ends with
complete comparisons at every finished K. Default order is 4Fe-4S first.
  S        2Fe-2S only: top-K in-sector hardware strings by count, no recovery
Every energy is a variational upper bound for its subspace. Records are appended to a JSONL file as
they finish, so an interrupted run keeps everything already computed.

usage: python overnight.py OUTDIR [--systems fe2s2,fe4s4] [--kmax 1024] [--hours 10] [--quick]
"""
import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import fe_select as fs  # noqa: E402
import recovery as rc  # noqa: E402
from uhf_small import SmallUHF  # noqa: E402

T0 = time.time()


class Run:
    def __init__(self, out, hours):
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.f = open(self.out / "records.jsonl", "a")
        self.deadline = T0 + 3600 * hours

    def rec(self, **kw):
        kw["wall_clock_s"] = round(time.time() - T0, 1)
        self.f.write(json.dumps(kw, default=float) + "\n")
        self.f.flush()
        print(json.dumps(kw, default=float), flush=True)

    def time_left(self):
        return self.deadline - time.time()


def energy_fields(name, cfg, e):
    if name == "fe2s2":
        return dict(err_vs_FCI_mEh=(e - common.FCI_2FE) * 1e3)
    return dict(below_BSUHF_mEh=(cfg["e_bsuhf"] - e) * 1e3, above_DMRG_M3000_mEh=(e - common.DMRG_4FE) * 1e3)


def solve(S, A, B):
    t = time.time()
    e, civ, strs, r = S.solve(A, B, tol=1e-8, max_cycle=300)
    return e, civ, strs, r, time.time() - t


def recovery_arm(run, S, name, cfg, alpha, beta, K, label, rng, iters=3):
    n, ne = cfg["n"], cfg["ne"]
    REF = (1 << ne) - 1
    occ_a = occ_b = np.r_[np.ones(ne), np.zeros(n - ne)]
    keep_a = keep_b = (REF,)
    for it in range(iters):
        t = time.time()
        ra = rc.recover(alpha, n, ne, occ_a, rng)
        rb = rc.recover(beta, n, ne, occ_b, rng)
        A = rc.top_k(ra, K, keep_a)
        B = rc.top_k(rb, K, keep_b)
        t_rec = time.time() - t
        e, civ, strs, r, dt = solve(S, A, B)
        occ_a, occ_b = rc.occupations(civ, strs, n)
        wa, wb = (civ ** 2).sum(1), (civ ** 2).sum(0)
        keep_a = strs[0][np.argsort(-wa)[:K // 4]]
        keep_b = strs[1][np.argsort(-wb)[:K // 4]]
        run.rec(system=name, arm=label, K=K, iteration=it, Ka=len(strs[0]), Kb=len(strs[1]),
                d=len(strs[0]) * len(strs[1]), E=e, resid=r, solve_s=round(dt, 1), recover_s=round(t_rec, 1),
                mode=S.mode, cross=S.Msize, **energy_fields(name, cfg, e))


def h_ladder(run, S, name, cfg, seed=None):
    """Generator: yields after each solve; send(K) to grow the space to K strings per spin."""
    n, ne = cfg["n"], cfg["ne"]
    REF = (1 << ne) - 1
    A = np.array([REF]) if seed is None else seed[0]
    B = np.array([REF]) if seed is None else seed[1]
    all_strings = None
    if n <= 24:
        from pyscf.fci import cistring
        all_strings = cistring.make_strings(range(n), ne)
    target = yield
    while True:
        e, civ, strs, r, dt = solve(S, A, B)
        K = len(strs[0])
        run.rec(system=name, arm="H", K=K, Ka=K, Kb=len(strs[1]), d=K * len(strs[1]), E=e,
                resid=r, solve_s=round(dt, 1), mode=S.mode, cross=S.Msize, **energy_fields(name, cfg, e))
        while K >= target:
            target = yield K
        add = min(K, target - K)
        t = time.time()
        if all_strings is not None:
            ca = cb = all_strings
        else:
            wa, wb = (civ ** 2).sum(1), (civ ** 2).sum(0)
            ca = np.unique(np.concatenate([fs.singles_doubles(int(x), n) for x in strs[0][np.argsort(-wa)[:6]]]))
            cb = np.unique(np.concatenate([fs.singles_doubles(int(x), n) for x in strs[1][np.argsort(-wb)[:6]]]))
        pa, _ = fs.pt2_select(S, civ, e, "a", ca, add, nother=32)
        pb, _ = fs.pt2_select(S, civ, e, "b", cb, add, nother=32)
        print(f"  H grow {K} -> {K + add}: {time.time() - t:.0f} s", flush=True)
        A = np.concatenate([strs[0], pa])
        B = np.concatenate([strs[1], pb])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("outdir")
    ap.add_argument("--systems", default="fe4s4,fe2s2")
    ap.add_argument("--kmax", type=int, default=2048)
    ap.add_argument("--hours", type=float, default=10.0)
    ap.add_argument("--quick", action="store_true", help="K <= 64 smoke test")
    a = ap.parse_args()
    run = Run(a.outdir, a.hours)
    kmax = 64 if a.quick else a.kmax
    Ks = [k for k in (64, 128, 256, 512, 1024, 2048) if k <= kmax]
    run.rec(event="start", host=platform.node(), python=sys.version.split()[0], numpy=np.__version__,
            threads=os.environ.get("OMP_NUM_THREADS"), systems=a.systems, Ks=Ks, hours=a.hours)
    for name in a.systems.split(","):
        H, cfg, _ = common.hamiltonian(name)
        S = SmallUHF(H)
        n, ne = cfg["n"], cfg["ne"]
        REF = (1 << ne) - 1
        e_ref = S.solve([REF], [REF])[0]
        assert abs(e_ref - cfg["e_bsuhf"]) < 1e-6, (e_ref, cfg["e_bsuhf"])
        pool = list(cfg["pools"].values())[0]
        alpha, beta, _ = common.load_pool(pool, n)
        ua, ca = common.counts(alpha, ne)
        ub, cb = common.counts(beta, ne)
        run.rec(system=name, event="pool", pool=pool.name, rows=len(alpha), alpha_in_sector=int(ca.sum()),
                beta_in_sector=int(cb.sum()), top_alpha_is_reference=bool(ua[0] == REF), E_ref=e_ref)
        rng = np.random.default_rng(2026)
        sa, sb = rc.shuffle_rows(alpha, n, rng), rc.shuffle_rows(beta, n, rng)
        hl = h_ladder(run, SmallUHF(H), name, cfg)  # own solver: its state must survive the other arms
        next(hl)
        for K in Ks:
            if run.time_left() < 0:
                run.rec(system=name, event="time_limit", K=K)
                break
            if hl is not None:
                try:
                    hl.send(K)
                except MemoryError as exc:
                    run.rec(system=name, arm="H", K=K, capacity_stop=str(exc))
                    hl = None  # The exception closed the generator; continue with the other arms.
            if name == "fe2s2":
                e, civ, strs, r, dt = solve(S, ua[:K], ub[:K])
                run.rec(system=name, arm="S", K=K, d=len(strs[0]) * len(strs[1]), E=e, resid=r, solve_s=round(dt, 1),
                        mode=S.mode, cross=S.Msize, **energy_fields(name, cfg, e))
            for label, (xa, xb) in (("REC", (alpha, beta)), ("REC_SHUF", (sa, sb))):
                if run.time_left() < 0:
                    break
                try:
                    recovery_arm(run, S, name, cfg, xa, xb, K, label, np.random.default_rng(K))
                except MemoryError as exc:
                    run.rec(system=name, arm=label, K=K, capacity_stop=str(exc))
    run.rec(event="done")


if __name__ == "__main__":
    main()
