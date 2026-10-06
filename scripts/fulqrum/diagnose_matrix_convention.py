#!/usr/bin/env python3
"""Cross-check Fulqrum projected matrix elements against the repository Slater-Condon builder."""
from __future__ import annotations
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
from pyscf.tools import fcidump
from pyscf import ao2mo
import fulqrum as fq

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples

FCI = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
SAMPLES = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.npz"
OUT = ROOT / "results/fulqrum_sqd_2fe2s/matrix_convention_diagnostic.json"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(det, mode, norb=20):
    bits = det.to_bool_array(norb)
    alpha, beta = bits[:norb], bits[norb:]
    a = "".join(str(int(x)) for x in alpha[::-1])
    b = "".join(str(int(x)) for x in beta[::-1])
    if mode == "beta_alpha":
        return b + a
    if mode == "alpha_beta":
        return a + b
    if mode == "interleaved_ab":
        return "".join(str(int(x)) for i in range(norb - 1, -1, -1) for x in (alpha[i], beta[i]))
    if mode == "interleaved_ba":
        return "".join(str(int(x)) for i in range(norb - 1, -1, -1) for x in (beta[i], alpha[i]))
    raise ValueError(mode)


def main():
    if sha256(FCI) != "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7":
        raise ValueError("Hamiltonian hash changed")
    with np.load(SAMPLES, allow_pickle=False) as z:
        rows = z[z.files[0]]
    ordering, _ = rank_quantum_samples(np.asarray(rows, dtype=bool), nelec=(15, 15))
    hf = Determinant((1 << 15) - 1, (1 << 15) - 1)
    dets = [hf] + [d for d in ordering if d != hf][:49]
    data = fcidump.read(str(FCI), verbose=0)
    h1, h2, ecore = np.asarray(data["H1"]), np.asarray(ao2mo.restore(1, data["H2"], 20)), float(data["ECORE"])
    op = fq.FermionicOperator.from_fcidump(str(FCI)).extended_jw_transformation()
    results = []
    for mode in ("beta_alpha", "alpha_beta", "interleaved_ab", "interleaved_ba"):
        det_for_string = {encode(d, mode): d for d in dets}
        strings = sorted(det_for_string)
        sub = fq.Subspace([strings.copy()])
        hsub = fq.SubspaceHamiltonian(op, sub)
        csr = hsub.to_csr_linearoperator_fast()
        fq_matrix = csr.matrix.toarray()
        py_dets = [det_for_string[s] for s in strings]
        py_matrix = build_hamiltonian_matrix(py_dets, 20, h1, h2, ecore, nelec=(15, 15))
        delta = fq_matrix - py_matrix
        results.append({
            "encoding": mode,
            "dimension": len(strings),
            "fulqrum_nnz": int(csr.matrix.nnz),
            "max_abs_matrix_difference_eh": float(np.max(np.abs(delta))),
            "rms_matrix_difference_eh": float(np.sqrt(np.mean(delta * delta))),
            "fulqrum_min_eigenvalue_eh": float(np.linalg.eigvalsh(fq_matrix)[0]),
            "slater_condon_min_eigenvalue_eh": float(np.linalg.eigvalsh(py_matrix)[0]),
            "hf_fulqrum_row_max_offdiag_eh": float(np.max(np.abs(fq_matrix[strings.index(encode(hf, mode)), :] - np.eye(len(strings))[strings.index(encode(hf, mode))] * fq_matrix[strings.index(encode(hf, mode)), strings.index(encode(hf, mode))]))),
        })
    output = {
        "status": "completed",
        "hamiltonian_sha256": sha256(FCI),
        "sample_sha256": sha256(SAMPLES),
        "sample_source": str(SAMPLES.relative_to(ROOT)),
        "source_shots": int(len(rows)),
        "sampled_unique_count": int(len(ordering)),
        "determinants_cross_checked": len(dets),
        "fulqrum_operator_width": int(op.width),
        "fulqrum_fermionic_terms": int(fq.FermionicOperator.from_fcidump(str(FCI)).size()),
        "encodings": results,
        "created_unix": time.time(),
    }
    OUT.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2), flush=True)


if __name__ == "__main__":
    main()
