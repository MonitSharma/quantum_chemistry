"""Self-test suite for the independent audit harness (positive & adversarial negative cases)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

AUDIT_DIR = Path(__file__).resolve().parent
if str(AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_DIR))

from audit_hamiltonian import audit_hamiltonian, rotate_integrals, sha256_file
from audit_helios import audit_chi_ladder, audit_helios_config, audit_resource_and_control_ledger
from audit_state_replay import audit_dmrg_mps, audit_selected_ci
from generate_certificate import build_certificate, write_certificate


def write_synthetic_fcidump(path: Path, h1: np.ndarray, eri: np.ndarray, ecore: float, nelec: int, ms2: int = 0, crlf: bool = False) -> None:
    norb = h1.shape[0]
    lines = [
        f" &FCI NORB={norb:3d},NELEC={nelec:3d},MS2={ms2:2d},",
        "  ORBSYM=" + ",".join(["1"] * norb) + ",",
        "  ISYM=1,",
        " &END",
    ]
    for i in range(norb):
        for j in range(i + 1):
            for k in range(norb):
                for l in range(k + 1):
                    if (i * (i + 1) // 2 + j) >= (k * (k + 1) // 2 + l):
                        v = float(eri[i, j, k, l])
                        if abs(v) > 1e-16:
                            lines.append(f" {v:23.16e} {i+1:4d} {j+1:4d} {k+1:4d} {l+1:4d}")
    for i in range(norb):
        for j in range(i + 1):
            v = float(h1[i, j])
            if abs(v) > 1e-16:
                lines.append(f" {v:23.16e} {i+1:4d} {j+1:4d}    0    0")
    lines.append(f" {ecore:23.16e}    0    0    0    0")
    sep = "\r\n" if crlf else "\n"
    path.write_bytes((sep.join(lines) + sep).encode("utf-8"))


def make_h2_like_2orb_hamiltonian():
    """2-orbital, 2-electron (1a, 1b) singlet test Hamiltonian with exact ground state."""
    h1 = np.array([[-1.25, -0.15], [-0.15, -0.45]], dtype=np.float64)
    eri = np.zeros((2, 2, 2, 2), dtype=np.float64)
    eri[0, 0, 0, 0] = 0.67
    eri[1, 1, 1, 1] = 0.70
    for p, q, r, s in ((0, 0, 1, 1), (1, 1, 0, 0)):
        eri[p, q, r, s] = 0.66
    for p, q, r, s in ((0, 1, 0, 1), (1, 0, 0, 1), (0, 1, 1, 0), (1, 0, 1, 0)):
        eri[p, q, r, s] = 0.18
    ecore = 0.715
    return h1, eri, ecore


class AuditHarnessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.h1, self.eri, self.ecore = make_h2_like_2orb_hamiltonian()
        self.fci_lf = self.root / "src_lf.fcidump"
        self.fci_crlf = self.root / "src_crlf.fcidump"
        write_synthetic_fcidump(self.fci_lf, self.h1, self.eri, self.ecore, nelec=2, crlf=False)
        write_synthetic_fcidump(self.fci_crlf, self.h1, self.eri, self.ecore, nelec=2, crlf=True)
        self.sha_lf = sha256_file(self.fci_lf)
        self.sha_crlf = sha256_file(self.fci_crlf)

        theta = 0.42
        self.U = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]], dtype=np.float64)
        self.h1_rot, self.eri_rot = rotate_integrals(self.h1, self.eri, self.U)
        self.fci_rot = self.root / "rot.fcidump"
        write_synthetic_fcidump(self.fci_rot, self.h1_rot, self.eri_rot, self.ecore, nelec=2)

    def tearDown(self):
        self.tmp.cleanup()

    def test_gate1_hamiltonian_pass_and_crlf(self):
        u_path = self.root / "u.npz"
        np.savez(u_path, U=self.U)
        # LF hash passes against CRLF file via line-ending normalization
        rep = audit_hamiltonian(
            self.fci_crlf,
            expected_sha256=[self.sha_lf],
            u_path=u_path,
            rotated_fcidump_path=self.fci_rot,
        )
        self.assertEqual(rep["status"], "PASS", rep["defects"])
        self.assertEqual(rep["hash_match_mode"], "line_ending_normalized")
        self.assertLess(rep["rotated_fcidump_check"]["max_abs_delta_h1_eh"], 1e-12)
        self.assertLess(rep["rotated_fcidump_check"]["max_abs_delta_eri_eh"], 1e-12)

    def test_gate1_rejects_bad_hash_nonorthogonal_u_and_perturbed_eri(self):
        # Bad hash
        rep_bad_hash = audit_hamiltonian(self.fci_lf, expected_sha256=["0" * 64])
        self.assertEqual(rep_bad_hash["status"], "FAIL")

        # Non-orthogonal U
        U_bad = self.U.copy()
        U_bad[0, 0] += 1e-4
        rep_bad_u = audit_hamiltonian(self.fci_lf, expected_sha256=[self.sha_lf], u_matrix=U_bad)
        self.assertEqual(rep_bad_u["status"], "FAIL")
        self.assertFalse(rep_bad_u["checks"]["u_orthogonal"])

        # Perturbed rotated ERI
        eri_bad = self.eri_rot.copy()
        eri_bad[0, 0, 0, 0] += 1e-9
        fci_bad = self.root / "rot_bad.fcidump"
        write_synthetic_fcidump(fci_bad, self.h1_rot, eri_bad, self.ecore, nelec=2)
        rep_bad_eri = audit_hamiltonian(
            self.fci_lf, expected_sha256=[self.sha_lf], u_matrix=self.U, rotated_fcidump_path=fci_bad
        )
        self.assertEqual(rep_bad_eri["status"], "FAIL")
        self.assertFalse(rep_bad_eri["checks"]["eri_tensor_match"])

    def _exact_singlet_and_triplet(self):
        """Solve the 4-det (2o, 1a, 1b) rotated problem directly."""
        from audit_state_replay import _s2_element_ms0, _slater_condon_element

        pairs = np.array([[1, 1], [1, 2], [2, 1], [2, 2]], dtype=np.int64)
        H = np.zeros((4, 4))
        S2 = np.zeros((4, 4))
        for i in range(4):
            for j in range(4):
                H[i, j] = _slater_condon_element(
                    int(pairs[i, 0]), int(pairs[i, 1]), int(pairs[j, 0]), int(pairs[j, 1]),
                    self.h1_rot, self.eri_rot, 2
                )
                S2[i, j] = _s2_element_ms0(
                    int(pairs[i, 0]), int(pairs[i, 1]), int(pairs[j, 0]), int(pairs[j, 1]), 2
                )
        w, v = np.linalg.eigh(H)
        singlet_idx = next(i for i in range(4) if abs(v[:, i] @ S2 @ v[:, i]) < 1e-8)
        triplet_idx = next(i for i in range(4) if abs(v[:, i] @ S2 @ v[:, i] - 2.0) < 1e-8)
        return (
            pairs,
            float(w[singlet_idx] + self.ecore),
            v[:, singlet_idx],
            float(w[triplet_idx] + self.ecore),
            v[:, triplet_idx],
        )

    def test_gates2_to_5_sparse_and_product_pass_and_fail_cases(self):
        pairs, e_s, c_s, e_t, c_t = self._exact_singlet_and_triplet()

        # 1. Valid sparse-ci PASS
        sp_ok = self.root / "sparse_ok.npz"
        np.savez(sp_ok, pairs=pairs, c=c_s, U=self.U, energy_eh=e_s, fcidump_sha256=self.sha_lf)
        r_ok = audit_selected_ci("sparse-ci", sp_ok, self.fci_lf, expected_sha256=[self.sha_lf])
        self.assertEqual(r_ok["status"], "PASS", r_ok["defects"])
        self.assertLess(abs(r_ok["delta_eh"]), 1e-12)
        self.assertLess(abs(r_ok["s2"]), 1e-12)
        self.assertLess(r_ok["physical_residual_eh"], 1e-12)

        # 2. Valid product-space PASS
        ps_ok = self.root / "prod_ok.npz"
        np.savez(ps_ok, S=np.array([1, 2], dtype=np.int64), c=c_s.reshape(2, 2), U=self.U, energy_eh=e_s, fcidump_sha256=self.sha_lf)
        r_ps = audit_selected_ci("product-space", ps_ok, self.fci_lf, expected_sha256=[self.sha_lf])
        self.assertEqual(r_ps["status"], "PASS", r_ps["defects"])

        # 3. Triplet state FAILs singlet gate
        sp_trip = self.root / "sparse_trip.npz"
        np.savez(sp_trip, pairs=pairs, c=c_t, U=self.U, energy_eh=e_t, fcidump_sha256=self.sha_lf)
        r_trip = audit_selected_ci("sparse-ci", sp_trip, self.fci_lf, expected_sha256=[self.sha_lf])
        self.assertEqual(r_trip["status"], "FAIL")
        self.assertFalse(r_trip["checks"]["singlet_spin_purity"])

        # 4. Penalty eigenvalue smuggling FAILs
        mix = (c_s + 0.1 * c_t) / np.linalg.norm(c_s + 0.1 * c_t)
        s2_mix = 2.0 * (0.01 / 1.01)
        e_phys = (e_s + 0.01 * e_t) / 1.01
        lam = 0.05
        e_pen = e_phys + lam * s2_mix
        sp_pen = self.root / "sparse_pen.npz"
        np.savez(sp_pen, pairs=pairs, c=mix, U=self.U, energy_eh=e_pen, penalized_energy_eh=e_pen, s2_penalty=lam, fcidump_sha256=self.sha_lf)
        r_pen = audit_selected_ci("sparse-ci", sp_pen, self.fci_lf, expected_sha256=[self.sha_lf])
        self.assertEqual(r_pen["status"], "FAIL")
        self.assertFalse(r_pen["checks"]["no_penalty_eigenvalue_smuggling"])

        # 5. Spin-incomplete support FAILs (keeps [1,2] without spin partner [2,1])
        sp_incomp = self.root / "sparse_incomp.npz"
        incomp_idx = [0, 1, 3]
        c3 = c_s[incomp_idx] / np.linalg.norm(c_s[incomp_idx])
        np.savez(sp_incomp, pairs=pairs[incomp_idx], c=c3, U=self.U, energy_eh=e_s, fcidump_sha256=self.sha_lf)
        r_inc = audit_selected_ci("sparse-ci", sp_incomp, self.fci_lf, expected_sha256=[self.sha_lf])
        self.assertEqual(r_inc["status"], "FAIL")
        self.assertFalse(r_inc["checks"]["spin_closed_support"])

        # 6. Off-sector determinant FAILs
        bad_pairs = pairs.copy()
        bad_pairs[0, 0] = 3  # 2 alpha electrons instead of 1
        sp_badsec = self.root / "sparse_badsec.npz"
        np.savez(sp_badsec, pairs=bad_pairs, c=c_s, U=self.U, energy_eh=e_s, fcidump_sha256=self.sha_lf)
        r_bs = audit_selected_ci("sparse-ci", sp_badsec, self.fci_lf, expected_sha256=[self.sha_lf])
        self.assertEqual(r_bs["status"], "FAIL")
        self.assertFalse(r_bs["checks"]["sector_purity"])

    def test_dmrg_transition_gate_catches_unverified_twosite_onesite_jump(self):
        mps_dir = self.root / "mps"
        mps_dir.mkdir()
        (mps_dir / "KET.info").write_text("dummy", encoding="utf-8")
        rec_path = self.root / "ref.json"
        rec_path.write_text(
            json.dumps({
                "energy_eh": -1.1,
                "sweep_energy_eh": -1.1004,
                "polish_energy_eh": -1.1000,
                "ground_state_convergence_claim": True,
                "discarded_weight": 1e-5,
            }),
            encoding="utf-8",
        )
        rep = audit_dmrg_mps(mps_dir, self.fci_lf, rec_path, expected_sha256=[self.sha_lf], metadata_only=True)
        self.assertEqual(rep["status"], "FAIL")
        self.assertFalse(rep["checks"]["twosite_onesite_transition_audited"])
        self.assertFalse(rep["checks"]["convergence_claim_justified"])

    def test_gate6_7_8_helios_and_ledger_audits(self):
        # Valid Helios-2E MPS config
        good_cfg = {
            "type": "HeliosConfig",
            "system_name": "Helios-2E",
            "emulator_config": {
                "simulator": {"type": "MatrixProductStateSimulator", "chi": 128, "precision": 64},
                "error_model": {"type": "NoErrorModel"},
                "runtime": {"type": "HeliosRuntime"},
            },
            "shots": 1000,
            "hqc": 12.5,
        }
        self.assertEqual(audit_helios_config(good_cfg)["status"], "PASS")

        # Forbidden real QPU Helios-2 HARD FAIL
        bad_qpu = {"type": "QuantinuumConfig", "device_name": "Helios-2", "shots": 100}
        r_qpu = audit_helios_config(bad_qpu)
        self.assertEqual(r_qpu["status"], "FAIL")
        self.assertFalse(r_qpu["checks"]["zero_real_qpu_submissions"])

        # Missing chi on Helios-2E FAIL
        no_chi = {"type": "QuantinuumConfig", "device_name": "Helios-2E", "simulator": "matrix-product-state", "noisy_simulation": False}
        self.assertEqual(audit_helios_config(no_chi)["status"], "FAIL")

        # Dropped QIR multi-chunk shots FAIL
        dropped_shots = dict(good_cfg, shots=200, parsed_shots=29)
        r_drop = audit_helios_config(dropped_shots)
        self.assertEqual(r_drop["status"], "FAIL")
        self.assertFalse(r_drop["checks"]["qir_shot_recovery_complete"])

        # Chi ladder PASS vs FAIL
        good_ladder = {
            "noisy_simulation": False,
            "ffsim_exact": {"energy_eh": -116.60500},
            "points": [
                {"chi": 32, "energy_eh": -116.60400, "tvd_vs_exact": 0.08},
                {"chi": 64, "energy_eh": -116.60495, "tvd_vs_exact": 0.02},
                {"chi": 128, "energy_eh": -116.60498, "tvd_vs_exact": 0.015},
            ],
        }
        self.assertEqual(audit_chi_ladder(good_ladder)["status"], "PASS")

        bad_ladder = {
            "noisy_simulation": False,
            "ffsim_exact": {"energy_eh": -116.60500},
            "points": [
                {"chi": 16, "energy_eh": -116.59000, "tvd_vs_exact": 0.30},
                {"chi": 32, "energy_eh": -116.60100, "tvd_vs_exact": 0.15},
            ],
        }
        self.assertEqual(audit_chi_ladder(bad_ladder)["status"], "FAIL")

        # Resource ledger + Oracle leakage
        good_ledger = {
            "wall_s": 120.0,
            "cores": 8,
            "peak_rss_gib": 14.2,
            "shots": 10000,
            "helios_2e_hqc": 25.0,
            "real_qpu_submissions": 0,
            "backends_used": ["Helios-2E", "Helios-2SC"],
            "classical_prep": {"orbital_gen_s": 30.0, "circuit_training_s": 45.0, "dmrg_warmup_s": 10.0},
            "lane": "deployable",
            "oracle_used": False,
            "oracle_inputs": [],
            "matched_control": {
                "equal_post_processing": True,
                "candidate_spin_completed_dim": 50000,
                "control_spin_completed_dim": 50000,
                "classical_prep_included_in_comparison": True,
            },
        }
        self.assertEqual(audit_resource_and_control_ledger(good_ledger)["status"], "PASS")

        leaky_ledger = dict(good_ledger, oracle_used=True, oracle_inputs=["phase_b_full_vector.npy"])
        r_leak = audit_resource_and_control_ledger(leaky_ledger)
        self.assertEqual(r_leak["status"], "FAIL")
        self.assertFalse(r_leak["checks"]["zero_oracle_leakage"])

    def test_certificate_generation_fail_closed_and_immutability(self):
        gates_pass = {f"gate_{i}": {"status": "PASS", "summary": "ok"} for i in range(1, 9)}
        cert = build_certificate(
            system="2fe2s",
            milestone="smoke_test",
            author="fe2s2",
            claim_summary="Synthetic PASS test",
            claim_lane="deployable",
            scientific_label="VALIDATED",
            quantum_involved=True,
            gates=gates_pass,
        )
        self.assertEqual(cert["verdict"], "PASS")
        jpath, mpath = write_certificate(cert, out_dir=self.root)
        self.assertTrue(jpath.is_file() and mpath.is_file())
        with self.assertRaises(FileExistsError):
            write_certificate(cert, out_dir=self.root)

        # Missing gate_8 when quantum_involved=True => FAIL
        gates_missing_8 = {f"gate_{i}": {"status": "PASS", "summary": "ok"} for i in range(1, 8)}
        cert_fail = build_certificate(
            system="2fe2s",
            milestone="smoke_fail",
            author="fe2s2",
            claim_summary="Missing Gate 8",
            claim_lane="deployable",
            scientific_label="VALIDATED",
            quantum_involved=True,
            gates=gates_missing_8,
        )
        self.assertEqual(cert_fail["verdict"], "FAIL")
        self.assertEqual(cert_fail["scientific_label"], "INVALID")
        self.assertIn("gate_8", cert_fail["missing_gates"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
