"""Shared helpers for the 4Fe-4S pre-run experiments (CAS(54e,36o), MS=0).

The FCIDUMP path comes from FE4S4_FCIDUMP. Every experiment records the file
hash so results can be matched to the Hamiltonian they were computed with.
"""
import hashlib
import json
import os
import platform
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
NORB, NELEC = 36, 54
HISTORICAL_SHA = "4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53"
LIVE_QAT_SHA = "6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af"
TRIMCI_REF = -327.175  # accepted QAT TrimCI entry (issue 58)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_hamiltonian():
    """Return (h1, eri[4-index], ecore, provenance)."""
    from pyscf import ao2mo
    from pyscf.tools import fcidump

    path = os.environ.get("FE4S4_FCIDUMP")
    if not path or not Path(path).is_file():
        raise SystemExit("set FE4S4_FCIDUMP to the 4Fe-4S CAS(54e,36o) FCIDUMP")
    data = fcidump.read(path, verbose=False)
    assert data["NORB"] == NORB and data["NELEC"] == NELEC and data["MS2"] == 0
    h1 = np.asarray(data["H1"])
    eri = ao2mo.restore(1, data["H2"], NORB)
    digest = sha256(path)
    prov = {
        "fcidump": str(path),
        "sha256": digest,
        "matches_historical_frozen_hash": digest == HISTORICAL_SHA,
        "matches_live_qat_hash": digest == LIVE_QAT_SHA,
        "ecore": float(data["ECORE"]),
    }
    return h1, eri, float(data["ECORE"]), prov


def rotate(h1, eri, u):
    """Rotate integrals into the basis whose orbitals are the columns of u."""
    h = u.T @ h1 @ u
    g = np.einsum("pqrs,pi->iqrs", eri, u, optimize=True)
    g = np.einsum("iqrs,qj->ijrs", g, u, optimize=True)
    g = np.einsum("ijrs,rk->ijks", g, u, optimize=True)
    g = np.einsum("ijks,sl->ijkl", g, u, optimize=True)
    return h, g


def scf_energy(h1, eri, ecore, dma, dmb):
    """Unrestricted mean-field energy for orthonormal-basis densities."""
    ja = np.einsum("pqrs,rs->pq", eri, dma)
    jb = np.einsum("pqrs,rs->pq", eri, dmb)
    ka = np.einsum("prqs,rs->pq", eri, dma)
    kb = np.einsum("prqs,rs->pq", eri, dmb)
    e1 = np.sum(h1 * (dma + dmb))
    e2 = 0.5 * np.sum((ja + jb) * (dma + dmb)) - 0.5 * (np.sum(ka * dma) + np.sum(kb * dmb))
    return ecore + e1 + e2


def fake_mol(nelec=NELEC, spin=0):
    from pyscf import gto

    mol = gto.M(verbose=0)
    mol.nelectron = nelec
    mol.spin = spin
    mol.incore_anyway = True
    mol.nao_nr = lambda *a, **k: NORB
    return mol


def attach_hamiltonian(mf, h1, eri, ecore):
    from pyscf import ao2mo

    mf.get_hcore = lambda *a: h1
    mf.get_ovlp = lambda *a: np.eye(NORB)
    mf.energy_nuc = lambda *a: ecore
    mf._eri = ao2mo.restore(8, eri, NORB)
    return mf


def environment():
    import psutil

    info = {
        "host": platform.node(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpus": os.cpu_count(),
        "mem_total_gib": round(psutil.virtual_memory().total / 2**30, 1),
        "numpy": np.__version__,
    }
    try:
        import pyscf

        info["pyscf"] = pyscf.__version__
    except ImportError:
        pass
    try:
        from importlib.metadata import version

        info["block2"] = version("block2")
    except Exception:
        pass
    return info


def peak_rss_gib():
    import resource

    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 2)


def write_json(name, payload):
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = {"written_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **payload}
    path = RESULTS / name
    path.write_text(json.dumps(payload, indent=2, default=_jsonable) + "\n")
    return path


def _jsonable(x):
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    raise TypeError(type(x))
