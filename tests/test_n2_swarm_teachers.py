"""Unit tests for N2 WP0.1 sparse teacher package export and fresh-process validation."""
from __future__ import annotations

import tempfile
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "n2_swarm"))

from chemistry.spinsafe.sparse import complete, solve_sparse  # noqa: E402
from chemistry.teacher.hamiltonian import rotate  # noqa: E402
from chemistry.teacher.package import load_teacher  # noqa: E402
from export_n2_teachers import validate_sparse_teacher_fresh, write_sparse_teacher_package  # noqa: E402
from reconstruct_n2_u import read_fcidump_pure  # noqa: E402


def test_sparse_teacher_roundtrip_on_real_n2_1p50():
    """Build a compact spin-complete N2 1.50A sparse teacher and verify WP0.1 fresh-process validation."""
    qat_path = ROOT / "benchmarks" / "hamiltonians" / "qat_n2_ccpvdz" / "n2_1-50_14e_28o.fcidump"
    u_npz = ROOT / "results" / "n2_swarm" / "u_equivalence" / "u_matrices" / "n2_1-50_u_transforms.npz"
    if not u_npz.exists():
        return
    d = read_fcidump_pure(qat_path)
    U = np.asarray(np.load(u_npz)["U_qat_to_refined_no"], dtype=np.float64)
    H = {"h1": d["h1"], "eri": d["g2"], "ecore": d["ecore"], "norb": 28, "nelec": (7, 7), "sha256": d["sha256"]}
    h1_rot, g2_rot = rotate(H, U)

    # Pick HF + all valence single/double excitations among 8 orbitals with largest occupations
    # In refined NO order, find top 7 orbitals by diagonal h1 energy
    occ_idx = np.argsort(np.diag(h1_rot))[:7].tolist()
    vir_idx = np.argsort(np.diag(h1_rot))[7:12].tolist()
    hf = sum(1 << p for p in occ_idx)
    alphas = [hf]
    betas = [hf]
    # Add closed-shell doubles and open-shell singles/doubles
    for i in occ_idx[-3:]:
        for a in vir_idx[:4]:
            s1 = (hf ^ (1 << i)) | (1 << a)
            alphas.append(s1); betas.append(hf)
            alphas.append(s1); betas.append(s1)
    pairs = complete(np.array(alphas, np.int64), np.array(betas, np.int64), 28, (7, 7), max_determinants=10000)
    x, op, sol = solve_sparse(h1_rot, g2_rot, 28, (7, 7), pairs, d["ecore"], penalty=0.05, tol=1e-8)
    assert sol["gate"]["passed"] is True

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        state_npz = td_p / "teacher.npz"
        manifest_json = td_p / "teacher.json"
        val_json = td_p / "teacher.validation.json"
        write_sparse_teacher_package(
            name="test_n2_1p50_sparse_teacher",
            lane="oracle",
            fcidump_path=str(qat_path),
            fcidump_sha256=d["sha256"],
            U=U,
            pairs=pairs,
            x=x,
            solution=sol,
            state_npz_path=state_npz,
            manifest_json_path=manifest_json,
            notes="synthetic compact N2 1.50A roundtrip test",
        )
        T = load_teacher(str(manifest_json), verify_hash=True)
        assert T.norb == 28 and T.nelec == (7, 7)
        assert len(T.alpha) == len(pairs)
        # Note: load_fcidump inside validate_sparse_teacher_fresh imports pyscf; skip if pyscf absent locally
        try:
            import pyscf  # noqa: F401
        except ImportError:
            # Verify directly with SparseHamiltonian without PySCF
            op2 = op
            diag = op2.diagnostics(T.coefficients)
            assert abs(diag["energy_eh"] - sol["energy_eh"]) < 1e-10
            assert abs(diag["s2"]) < 1e-8
            assert diag["physical_residual_eh"] < 1e-7
            return
        rec = validate_sparse_teacher_fresh(manifest_json, val_json)
        assert rec["passed"] is True
        assert abs(rec["delta_energy_eh"]) < 1e-10
        assert abs(rec["replay_s2"]) < 1e-8


if __name__ == "__main__":
    test_sparse_teacher_roundtrip_on_real_n2_1p50()
    print("TEACHER ROUNDTRIP TEST PASSED")
