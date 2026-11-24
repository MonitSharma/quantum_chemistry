"""AS RUN on 24 Nov 2026 (2-core VM, WORKDIR layout with data/ copies). Superseded by overnight.py,
which reads the repo directly; kept unchanged otherwise as the provenance of results/fe2_results.json and
results/fe4_results.json.

2Fe-2S matched-subspace comparison on the ibm_fez 500k pool (BS-UHF basis), fast solver.
Arms: S (top-K sampled per spin by hardware count), R (random + reference), H (PT2 growth from the
BS-UHF reference, no samples), SH (PT2 growth from the top-64 sampled strings). K = 64..512.
usage: python -I fe2_runs2.py WORKDIR"""
import json, sys, time
import numpy as np
from pyscf import tools
from pyscf.fci import cistring, selected_ci, spin_op
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from uhf_sci import from_rhf_integrals
from uhf_small import SmallUHF
import fe_select as fs

W = sys.argv[1]
EXACT = -116.60560912042881
c = tools.fcidump.read(f"{W}/data/2fe_2s_30e_20o.fcidump")
n, ne = 20, (15, 15)
mo = np.load(f"{W}/fe2s2_bsuhf.npz")
H = from_rhf_integrals(c["H1"], c["H2"], mo["mo_a"], mo["mo_b"], n, ne, c["ECORE"])
S = SmallUHF(H)
REF = (1 << 15) - 1
ALL = cistring.make_strings(range(n), 15)
KS = [64, 128, 256, 512]

def load(p):
    b = np.frombuffer(open(p, "rb").read(), dtype=np.uint8).reshape(-1, 4)
    return (b[:, 0].astype(np.int64) << 16) | (b[:, 1].astype(np.int64) << 8) | b[:, 2].astype(np.int64), b[:, 3]
SA, CA = load(f"{W}/fe2_A.bin"); SB, CB = load(f"{W}/fe2_B.bin")

def s2(civ, strs):
    sv = selected_ci._as_SCIvector(civ / np.linalg.norm(civ), strs)
    d1a, d1b = selected_ci.make_rdm1s(sv, n, ne); d2aa, d2ab, d2bb = selected_ci.make_rdm2s(sv, n, ne)
    return float(spin_op.spin_square_general(d1a, d1b, d2aa, d2ab, d2bb, (mo["mo_a"], mo["mo_b"]), np.eye(n))[0])

def rec(arm, e, civ, strs, r, t, extra=None):
    d = dict(arm=arm, Ka=len(strs[0]), Kb=len(strs[1]), d=len(strs[0]) * len(strs[1]), E=float(e),
             err_mEh=(e - EXACT) * 1e3, resid=r, t=round(t, 1), M=list(S.Msize))
    if len(strs[0]) in KS and len(strs[0]) <= 128:
        d["S2"] = s2(civ, (np.asarray(strs[0]), np.asarray(strs[1])))
    if extra: d.update(extra)
    print(json.dumps(d), flush=True); return d

def ladder(A, B, label, out):
    while True:
        t = time.time()
        try:
            e, civ, strs, r = S.solve(A, B)
        except MemoryError as exc:
            print(json.dumps(dict(arm=label, capacity_stop=str(exc), K=len(A))), flush=True); return
        out.append(rec(label, e, civ, strs, r, time.time() - t))
        K = len(strs[0])
        if K >= KS[-1]: return
        add = min(K, KS[-1] - K)
        t = time.time()
        pa, _ = fs.pt2_select(S, civ, e, "a", ALL, add)
        pb, _ = fs.pt2_select(S, civ, e, "b", ALL, add)
        print(" grow", K, "->", K + add, round(time.time() - t, 1), "s", flush=True)
        A = np.concatenate([strs[0], pa]); B = np.concatenate([strs[1], pb])

out = []
eref = S.solve([REF], [REF])[0]
print("reference", repr(eref)); out.append(dict(arm="ref", E=float(eref)))
rng = np.random.default_rng(7)
for K in KS:
    for arm, (A, B) in {"S": (SA[:K], SB[:K]),
                         "R": (np.unique(np.r_[REF, rng.choice(ALL, K - 1, replace=False)]),
                               np.unique(np.r_[REF, rng.choice(ALL, K - 1, replace=False)]))}.items():
        t = time.time()
        try:
            e, civ, strs, r = S.solve(A, B)
        except MemoryError as exc:
            print(json.dumps(dict(arm=arm, capacity_stop=str(exc), K=K)), flush=True); continue
        out.append(rec(arm, e, civ, strs, r, time.time() - t))
ladder(np.array([REF]), np.array([REF]), "H", out)
ladder(SA[:64], SB[:64], "SH", out)
json.dump(out, open(f"{W}/fe2_results.json", "w"), indent=1)
