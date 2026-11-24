"""AS RUN on 24 Nov 2026 (2-core VM, WORKDIR layout with data/ copies). Superseded by overnight.py,
which reads the repo directly; kept unchanged otherwise as the provenance of results/fe2_results.json and
results/fe4_results.json.

4Fe-4S tests on the ibm_kingston pool (BS-UHF basis), fast solver.
1. diagonal energies of the 166 fully in-sector configurations vs rank-matched and uniform random.
2. arms at K = 32..256 per spin (reference always included):
   S (sampled, lowest rank first), Rm (random strings with the same rank multiset), H (PT2 growth).
usage: python -I fe4_runs2.py WORKDIR"""
import json, sys, time
import numpy as np
from pyscf import tools
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from uhf_sci import from_rhf_integrals
from uhf_small import SmallUHF
import fe_select as fs

W = sys.argv[1]
n, NE = 36, 27
c = tools.fcidump.read(f"{W}/data/fe4s4_zhendongli.fcidump")
mo = np.load(f"{W}/fe4s4_bsuhf.npz")
H = from_rhf_integrals(c["H1"], c["H2"], mo["mo_a"], mo["mo_b"], n, (NE, NE), c["ECORE"])
S = SmallUHF(H)
REF = (1 << NE) - 1
OCC, VIR = list(range(NE)), list(range(NE, n))
DMRG = -327.2395754389692
rng = np.random.default_rng(11)
KS = [32, 64, 128, 256]

def ints(path):
    b = np.frombuffer(open(path, "rb").read(), dtype=np.uint8).reshape(-1, 5)
    return np.array([int.from_bytes(bytes(r), "big") for r in b], dtype=np.int64)
def rank(s): return bin(int(s) & ~REF).count("1")
def rand_string(r):
    s = REF
    for h in rng.choice(OCC, r, replace=False): s &= ~(1 << int(h))
    for p in rng.choice(VIR, r, replace=False): s |= 1 << int(p)
    return s
def diag(a, b):
    S.build([a], [b]); return float(S.sys["hd"][0, 0] + H.ecore)

out = {}
eref = diag(REF, REF); print("reference", repr(eref), flush=True); out["E_ref"] = eref
jb = np.frombuffer(open(f"{W}/fe4_J.bin", "rb").read(), dtype=np.uint8).reshape(-1, 10)
Ja = [int.from_bytes(bytes(r[:5]), "big") for r in jb]; Jb = [int.from_bytes(bytes(r[5:]), "big") for r in jb]
SA, SB = ints(f"{W}/fe4_A.bin"), ints(f"{W}/fe4_B.bin")
assert all(bin(int(s)).count("1") == NE for s in list(Ja) + list(Jb) + list(SA) + list(SB))
ej = np.array([diag(a, b) for a, b in zip(Ja, Jb)])
er = np.array([diag(rand_string(rank(a)), rand_string(rank(b))) for a, b in zip(Ja, Jb)])
eu = []
for _ in range(1000):
    a = int(sum(1 << int(i) for i in rng.choice(n, NE, replace=False))); b = int(sum(1 << int(i) for i in rng.choice(n, NE, replace=False)))
    eu.append(diag(a, b))
eu = np.array(eu)
out["joint_diag"] = dict(n=len(ej), mean=ej.mean(), min=ej.min(), sd=ej.std(), rank_matched_mean=er.mean(), rank_matched_min=er.min(),
                         rank_matched_sd=er.std(), uniform_mean=eu.mean(), uniform_min=eu.min(), best_minus_ref_Eh=ej.min() - eref,
                         total_rank_mean=float(np.mean([rank(a) + rank(b) for a, b in zip(Ja, Jb)])))
print(json.dumps(out["joint_diag"]), flush=True)
oa = sorted(range(len(SA)), key=lambda i: (rank(SA[i]), i)); ob = sorted(range(len(SB)), key=lambda i: (rank(SB[i]), i))
rows = []
def rec(arm, K, e, strs, r, t):
    d = dict(arm=arm, K=K, Ka=len(strs[0]), Kb=len(strs[1]), d=len(strs[0]) * len(strs[1]), E=float(e), below_ref_mEh=(eref - e) * 1e3,
             above_DMRG_mEh=(e - DMRG) * 1e3, resid=r, t=round(t, 1), mean_rank_a=float(np.mean([rank(s) for s in strs[0]])),
             mean_rank_b=float(np.mean([rank(s) for s in strs[1]])))
    print(json.dumps(d), flush=True); rows.append(d)
for K in KS:
    Sa = [REF] + [int(SA[i]) for i in oa[:K - 1]]; Sb = [REF] + [int(SB[i]) for i in ob[:K - 1]]
    for arm, (A, B) in (("S", (Sa, Sb)), ("Rm", ([REF] + [rand_string(rank(s)) for s in Sa[1:]], [REF] + [rand_string(rank(s)) for s in Sb[1:]]))):
        t = time.time(); e, civ, strs, r = S.solve(A, B); rec(arm, K, e, strs, r, time.time() - t)
A, B = np.array([REF]), np.array([REF])
while True:
    t = time.time(); e, civ, strs, r = S.solve(A, B); K = len(strs[0]); rec("H", K, e, strs, r, time.time() - t)
    if K >= KS[-1]: break
    add = min(K, KS[-1] - K)
    wa = (civ ** 2).sum(1); wb = (civ ** 2).sum(0)
    ca = np.unique(np.concatenate([fs.singles_doubles(int(x), n) for x in strs[0][np.argsort(-wa)[:6]]]))
    cb = np.unique(np.concatenate([fs.singles_doubles(int(x), n) for x in strs[1][np.argsort(-wb)[:6]]]))
    t = time.time()
    pa, _ = fs.pt2_select(S, civ, e, "a", ca, add, nother=32); pb, _ = fs.pt2_select(S, civ, e, "b", cb, add, nother=32)
    print(" grow", K, "->", K + add, round(time.time() - t, 1), "s", flush=True)
    A = np.concatenate([strs[0], pa]); B = np.concatenate([strs[1], pb])
out["subspaces"] = rows
json.dump(out, open(f"{W}/fe4_results.json", "w"), indent=1, default=float)
