"""Shared paths, Hamiltonians and pool loaders for the BS-SQD sample-reuse study.

All paths are relative to the repository root, so the scripts run unchanged on the SMU server, a
laptop or a VM. Hamiltonians are rebuilt in the BS-UHF basis from committed MO coefficients.
"""
import hashlib
import sys
from pathlib import Path

import numpy as np
from pyscf import tools

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(HERE))
from uhf_sci import from_rhf_integrals  # noqa: E402

ZEN = ROOT / "benchmarks/external/zenodo_23064186"
DATA = HERE.parent / "data"
RESULTS = HERE.parent / "results"
FCI_2FE = -116.60560912042881
DMRG_4FE = -327.2395754389692

SYSTEMS = {
    # the samples live in the BS-UHF basis; the 2Fe-2S basis was rebuilt from the tracker FCIDUMP
    "fe2s2": dict(fcidump=ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump",
                  fcidump_sha="bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
                  mo=DATA / "fe2s2_bsuhf.npz", n=20, ne=15, e_bsuhf=-116.51269170,
                  pools={"500k": ZEN / "fe2s2_ibmfez_uhf_pool_500k.npz", "100k": ZEN / "fe2s2_ibmfez_uhf_pool_100k.npz"}),
    "fe4s4": dict(fcidump=ZEN / "fe4s4_zhendongli.fcidump",
                  fcidump_sha="0b840102a4894fee4648944f2bf3bb5d85828deb4b7e71b964136bbc4c9e01ce",
                  mo=DATA / "fe4s4_bsuhf.npz", n=36, ne=27, e_bsuhf=-327.08091697,
                  pools={"kingston": ZEN / "fe4s4_kingston_uhf_pool.npz"}),
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def hamiltonian(name, check=True):
    cfg = SYSTEMS[name]
    if check:
        got = sha256(cfg["fcidump"])
        if got != cfg["fcidump_sha"]:
            raise SystemExit(f"{cfg['fcidump']}: SHA-256 {got} != expected {cfg['fcidump_sha']}")
    c = tools.fcidump.read(str(cfg["fcidump"]), verbose=False)
    mo = np.load(cfg["mo"])
    H = from_rhf_integrals(c["H1"], c["H2"], mo["mo_a"], mo["mo_b"], cfg["n"], (cfg["ne"], cfg["ne"]), c["ECORE"])
    return H, cfg, mo


def load_pool(path, n):
    """Rows of the Zenodo pool as integer (alpha, beta) strings, bit k = orbital k.

    Row layout: beta half then alpha half, big-endian; within a half the rightmost bit is orbital 0."""
    z = np.load(path)
    nb = int(z["num_bits"][0])
    assert nb == 2 * n
    bits = np.unpackbits(z["packed_bits"], axis=1, bitorder="big")[:, :nb]
    w = (1 << np.arange(n - 1, -1, -1, dtype=np.int64))  # leftmost bit of a half = orbital n-1
    beta = bits[:, :n].astype(np.int64) @ w
    alpha = bits[:, n:].astype(np.int64) @ w
    return alpha, beta, bits


def counts(strings, ne):
    pc = np.bitwise_count(strings.astype(np.uint64))
    s = strings[pc == ne]
    u, c = np.unique(s, return_counts=True)
    order = np.lexsort((u, -c))
    return u[order], c[order]
