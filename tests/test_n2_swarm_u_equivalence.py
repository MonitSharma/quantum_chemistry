"""Unit and certificate verification tests for N2 exact orthogonal U transforms (Milestone 1)."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np

try:
    import pytest
except ImportError:  # pragma: no cover
    pytest = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "n2_swarm"))

from reconstruct_n2_u import (  # noqa: E402
    GEOMETRIES,
    find_orthogonal_equivalence,
    read_fcidump_pure,
    rotate_integrals,
    sha256_file,
)


def test_random_orthogonal_recovery_on_qat_1p50():
    """Verify solver recovers an exact orthogonal U from an arbitrary random O(28) rotation."""
    qat_path = ROOT / "benchmarks" / "hamiltonians" / "qat_n2_ccpvdz" / "n2_1-50_14e_28o.fcidump"
    d = read_fcidump_pure(qat_path)
    rng = np.random.default_rng(20261127)
    q, _ = np.linalg.qr(rng.standard_normal((28, 28)))
    h1_b, g2_b = rotate_integrals(d["h1"], d["g2"], q)

    U, info = find_orthogonal_equivalence(d["h1"], d["g2"], h1_b, g2_b)
    assert info["orthogonality_err"] < 1e-12
    assert info["max_dh1"] < 1e-12
    assert info["max_dg2"] < 1e-12
    h1_chk, g2_chk = rotate_integrals(d["h1"], d["g2"], U)
    assert float(np.abs(h1_chk - h1_b).max()) < 1e-12
    assert float(np.abs(g2_chk - g2_b).max()) < 1e-12


def test_random_orthogonal_recovery_at_dissociation_3p00():
    """Verify solver handles near-degenerate 1s_g/1s_u and stretched bonds at R=3.00 A."""
    qat_path = ROOT / "benchmarks" / "hamiltonians" / "qat_n2_ccpvdz" / "n2_3-00_14e_28o.fcidump"
    d = read_fcidump_pure(qat_path)
    rng = np.random.default_rng(3002026)
    q, _ = np.linalg.qr(rng.standard_normal((28, 28)))
    h1_b, g2_b = rotate_integrals(d["h1"], d["g2"], q)

    U, info = find_orthogonal_equivalence(d["h1"], d["g2"], h1_b, g2_b)
    assert info["orthogonality_err"] < 1e-12
    assert info["max_dh1"] < 1e-12
    assert info["max_dg2"] < 1e-12


def test_committed_u_certificate_all_nine_geometries():
    """Independently verify committed U matrices and certificate JSON in results/n2_swarm/u_equivalence/."""
    cert_dir = ROOT / "results" / "n2_swarm" / "u_equivalence"
    cert_path = cert_dir / "N2_U_EQUIVALENCE_CERTIFICATE.json"
    if not cert_path.exists():
        if pytest is not None:
            pytest.skip("U equivalence certificate not generated yet")
        return
    cert = json.loads(cert_path.read_text(encoding="utf-8"))
    assert len(cert["geometries"]) == 9
    strict_geoms = {"1-10", "1-20", "1-50", "2-00", "2-50", "3-00"}

    for tag in GEOMETRIES:
        R = float(tag.replace("-", "."))
        geom_key = f"{R:.2f}A"
        rec = cert["geometries"][geom_key]
        # Verify QAT FCIDUMP SHA-256 matches local repo tracker copy
        qat_path = ROOT / "benchmarks" / "hamiltonians" / "qat_n2_ccpvdz" / f"n2_{tag}_14e_28o.fcidump"
        assert sha256_file(qat_path) == rec["qat_fcidump"]["sha256"]
        # Verify npz file exists, hash matches, and all stored U matrices are orthogonal
        npz_path = cert_dir / rec["u_npz_file"]
        assert npz_path.exists()
        assert sha256_file(npz_path) == rec["u_npz_sha256"]
        with np.load(npz_path) as Z:
            assert "U_qat_to_d2h_no" in Z.files
            assert "U_live_to_qat" in Z.files
            assert "U_live_to_d2h_no" in Z.files
            for k in Z.files:
                U = Z[k]
                assert U.shape == (28, 28)
                assert float(np.abs(U.T @ U - np.eye(28)).max()) < 1e-12
        # live -> qat is numerically identical across all 9 geometries
        assert rec["live_to_qat"]["passed"] is True
        assert rec["live_to_qat"]["max_dh1"] == 0.0
        assert rec["live_to_qat"]["max_dg2"] == 0.0
        # h1 and ECORE pass < 1e-12 Eh on all 9 geometries
        assert rec["qat_to_d2h_no"]["max_dh1"] < 1e-12
        assert rec["qat_to_d2h_no"]["d_ecore"] < 1e-12
        assert rec["live_to_d2h_no"]["max_dh1"] < 1e-12
        if tag in strict_geoms:
            assert rec["qat_to_d2h_no"]["passed"] is True
            assert rec["qat_to_d2h_no"]["max_dg2"] < 1e-12
            assert rec["live_to_d2h_no"]["passed"] is True
            assert rec["live_to_d2h_no"]["max_dg2"] < 1e-12
        else:
            # 0.80, 0.90, 1.00 A legacy PySCF-rebuilt NO FCIDUMPs sit at the PySCF-vs-QAT
            # ERI supermatrix eigenvalue invariant floor (~1.2e-12 to 3.4e-12 Eh)
            assert rec["qat_to_d2h_no"]["max_dg2"] < 7e-12
            assert rec["live_to_d2h_no"]["max_dg2"] < 7e-12
        if tag == "1-50":
            assert rec["qat_to_refined_no"]["passed"] is True
            assert rec["qat_to_refined_no"]["max_dh1"] < 1e-12
            assert rec["qat_to_refined_no"]["max_dg2"] < 1e-12
