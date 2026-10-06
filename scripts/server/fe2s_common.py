"""Shared helpers for the 2Fe-2S product-space server campaign."""
import hashlib, json, os, resource, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "scripts", "product_space_sci"))
from psci import ProductSpace, rdm1  # noqa: E402

FCIDUMP = os.path.join(REPO, "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump")
FCIDUMP_SHA = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
E_PHASE_B = -116.60560912042881
E_HIVQE = -116.6046821
E_HCI = -116.605425


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def peak_rss_gib():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 ** 2


def log(*x):
    print(time.strftime("%Y-%m-%dT%H:%M:%S"), *x, flush=True)


def load_hamiltonian(path=FCIDUMP, expect_sha=FCIDUMP_SHA):
    from pyscf import ao2mo
    from pyscf.tools import fcidump
    digest = sha256(path)
    if expect_sha and digest != expect_sha:
        raise SystemExit(f"FCIDUMP hash mismatch: {digest}")
    d = fcidump.read(path, verbose=0)
    n = d["NORB"]
    ne = int(d["NELEC"])
    return dict(n=n, nelec=(ne // 2, ne // 2), h1=d["H1"], eri=ao2mo.restore(1, d["H2"], n),
                ecore=d["ECORE"], sha256=digest, path=os.path.abspath(path))


def rotate(H, U):
    h = U.T @ H["h1"] @ U
    g = np.einsum("pqrs,pa,qb,rc,sd->abcd", H["eri"], U, U, U, U, optimize=True)
    return h, g


def maxsub_for(n_strings, budget_gib, lo=6, hi=30):
    vec = 8.0 * n_strings ** 2
    return int(max(lo, min(hi, budget_gib * 1024 ** 3 / (2 * vec))))


def gaps(E):
    return dict(gap_to_phase_b_meh=1e3 * (E - E_PHASE_B), gap_to_hivqe_meh=1e3 * (E - E_HIVQE),
                gap_to_hci_meh=1e3 * (E - E_HCI))


def coverage(p, ranks=(50, 100, 250, 500, 1000, 2000, 3000, 5000, 7000, 10000),
             shots=(100, 500, 1500, 10000, 100000, 1000000)):
    """Ideal-sampling coverage of a half-string marginal p (two half-strings per shot)."""
    q = np.sort(np.asarray(p) / np.sum(p))[::-1]
    cum = np.cumsum(q)
    per_rank = {str(k): dict(cumulative_weight=float(cum[k - 1]), p_k=float(q[k - 1]),
                             shots_95pct=float(np.log(20) / (2 * q[k - 1])) if q[k - 1] > 0 else None)
                for k in ranks if k <= len(q)}
    distinct = {str(s): float((1 - (1 - q) ** (2 * s)).sum()) for s in shots}
    return dict(per_rank=per_rank, expected_distinct_vs_shots=distinct)


class Progress:
    def __init__(self, run):
        os.makedirs(run, exist_ok=True)
        self.path = os.path.join(run, "progress.json")
        self.d = json.load(open(self.path)) if os.path.exists(self.path) else {"steps": {}}

    def save(self):
        tmp = self.path + ".tmp"
        json.dump(self.d, open(tmp, "w"), indent=1)
        os.replace(tmp, self.path)


def solve_product(h, g, H, S, C0=None, budget_gib=40.0, tol=1e-5, s2shift=0.05):
    t = time.time()
    P = ProductSpace(h, g, H["n"], H["nelec"], S, S, ecore=H["ecore"])
    setup = time.time() - t
    if C0 is not None:
        C0 = np.ascontiguousarray(C0)
    e0 = None
    if C0 is not None and np.linalg.norm(C0) > 0:
        x = C0 / np.linalg.norm(C0)
        e0 = float(np.vdot(x, P.sigma(x)) + H["ecore"])
    t = time.time()
    E, c, res = P.davidson(C0=C0, tol=tol, s2shift=s2shift, maxit=500,
                           maxsub=maxsub_for(len(S), budget_gib))
    rec = dict(n_strings=int(len(S)), dimension=int(len(S)) ** 2, energy_eh=float(E), s2=float(P.s2(c)),
               penalized_residual=float(res), s2_penalty=s2shift, projected_guess_energy_eh=e0,
               setup_s=setup, davidson_s=time.time() - t, peak_rss_gib=peak_rss_gib(), **gaps(E))
    return P, c, rec
