"""Explicit orbital identity and provenance, independent of wavefunction storage."""
from __future__ import annotations

import hashlib
import json
import numpy as np

ENCODING = "pyscf-alpha-first/lsb-orbital/1"


def basis_identity(source_sha256, U, norb, nelec):
    U = np.asarray(U, dtype="<f8")
    if U.shape != (norb, norb) or not np.isfinite(U).all():
        raise ValueError("invalid orbital transformation")
    if not np.allclose(U.T @ U, np.eye(norb), atol=1e-10, rtol=0):
        raise ValueError("orbital transformation is not orthogonal")
    # Columns include orbital ordering and phases; do not identify merely equivalent spans.
    U = U.copy()
    U[U == 0] = 0.0  # canonicalize signed zero
    record = dict(schema="orbital-basis/1", source_fcidump_sha256=str(source_sha256),
                  transformation_sha256=hashlib.sha256(U.tobytes(order="C")).hexdigest(),
                  norb=int(norb), nelec=list(map(int, nelec)), encoding=ENCODING)
    record["id"] = hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()
    return record


def read_metadata(path):
    """Read Hamiltonian metadata without opening a teacher's wavefunction."""
    with open(path) as stream:
        m = json.load(stream)
    for key in ("fcidump", "fcidump_sha256", "norb", "nelec"):
        if key not in m:
            raise ValueError(f"missing Hamiltonian metadata: {key}")
    return m


def provenance(method, source_sha256, seed):
    return dict(schema="classical-provenance/1", lane="deployable", method=method,
                inputs=[dict(kind="hamiltonian", sha256=source_sha256)],
                oracle_used=False, random_generator="block2.Random", seed=int(seed))


def verified_lane(record, source_sha256):
    """Conservative label: absent/unrecognized provenance never implies deployable."""
    if not isinstance(record, dict):
        return "unverified"
    if record.get("oracle_used") or record.get("lane") == "oracle":
        return "oracle"
    if (record.get("schema") == "classical-provenance/1"
            and record.get("method") in ("su2-dmrg-natural-orbitals", "su2-dmrg-core")
            and record.get("oracle_used") is False
            and record.get("inputs") == [dict(kind="hamiltonian", sha256=source_sha256)]):
        return "deployable"
    return "unverified"


def npz_provenance(z):
    return json.loads(str(z["provenance_json"])) if "provenance_json" in z.files else None
