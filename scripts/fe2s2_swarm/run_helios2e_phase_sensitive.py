r"""40-Qubit Zero-Ancilla Phase-Sensitive Overlap Interference Experiment on Quantinuum Helios-2E
(Escape Hatch for arXiv:2610.26689 Mixed Estimator).

Given the 40-qubit spin-free circuit |Psi_Q> = U_Q |HF> (ucj_L2_gentle in dmrg_no_M500),
to measure the phase-sensitive cross term 2 Re(<HF|Psi_Q>* <D_k|Psi_Q>) for a dominant
double excitation D_k = a^+_{a alpha} a^+_{b beta} a_{j beta} a_{i alpha} |HF> WITHOUT
any ancilla qubit or controlled-U_Q:

Append the 4-qubit GHZ disentangler V_k^\dagger acting on (q_i_a, q_j_b, q_a_a, q_b_b):
  1. Starting from |1, 1, 0, 0> (|HF>) and |0, 0, 1, 1> (|D_k>), apply:
       CX(q_i_a -> q_j_b), CX(q_i_a -> q_a_a), CX(q_i_a -> q_b_b), X(q_a_a), X(q_b_b)
     Wait: let's verify!
       |HF>  = |1, 1, 0, 0> -> CX(0->1,2,3) -> |1, 0, 1, 1>
       |D_k> = |0, 0, 1, 1> -> CX(0->1,2,3) -> |0, 0, 1, 1>
     They now differ ONLY on qubit q_i_a (|1> vs |0>) with identical spectators |0, 1, 1>!
  2. Apply Hadamard H(q_i_a):
       |1, 0, 1, 1> -> (|0,0,1,1> - |1,0,1,1>) / sqrt(2)
       |0, 0, 1, 1> -> (|0,0,1,1> + |1,0,1,1>) / sqrt(2)
  3. Measuring computational basis probabilities of bitstrings b_plus (q_i_a=0, spectators=0,1,1)
     and b_minus (q_i_a=1, spectators=0,1,1) directly yields:
       P(b_plus)  = 0.5 * |c_HF + c_Dk|^2
       P(b_minus) = 0.5 * |c_HF - c_Dk|^2
       => P(b_plus) - P(b_minus) = 2 Re(c_HF^* c_Dk) !!

Total overhead over U_Q: ONLY 3 CNOTs + 1 Hadamard gate on 40 qubits, ZERO ancillas!
Strictly Helios-2SC + Helios-2E ONLY (zero real QPU submissions).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(Path(__file__).resolve().parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np
from pytket import Circuit
from pytket.qasm import circuit_from_qasm_str

from helios2e_runner import (
    pytket_to_clean_qir_bitcode,
    run_helios2e_job,
    run_helios2sc_syntax_check,
)

DEFAULT_PROJECT = "fe2s2-swarm-helios2e-calib"


def append_zero_ancilla_pair_interference(circ: Circuit, i_orb: int, j_orb: int, a_orb: int, b_orb: int, norb: int = 20) -> tuple[Circuit, dict]:
    """Append V_k^dagger on (q_ia, q_jb, q_aa, q_bb) to measure 2 Re(c_HF^* c_Dk)."""
    q_ia = i_orb
    q_jb = norb + j_orb
    q_aa = a_orb
    q_bb = norb + b_orb
    c = Circuit(circ.n_qubits, circ.n_bits)
    # Copy all non-measure commands from base circuit
    for cmd in circ.get_commands():
        op_name = cmd.op.type.name
        if op_name == "Measure":
            continue
        c.add_gate(cmd.op, cmd.args)
    # 3 CNOTs + 1 H disentangler
    c.CX(q_ia, q_jb)
    c.CX(q_ia, q_aa)
    c.CX(q_ia, q_bb)
    c.H(q_ia)
    c.measure_all()
    meta = {
        "i_alpha_orb": i_orb,
        "j_beta_orb": j_orb,
        "a_alpha_orb": a_orb,
        "b_beta_orb": b_orb,
        "qubits": [q_ia, q_jb, q_aa, q_bb],
    }
    return c, meta


def verify_zero_ancilla_unitary_identity() -> float:
    """Exact 4-qubit unit test confirming P(0,0,1,1) - P(1,0,1,1) == 2 Re(c_HF^* c_Dk)."""
    c_hf = 0.61 + 0.12j
    c_dk = -0.37 + 0.25j
    c_other = np.sqrt(1.0 - abs(c_hf) ** 2 - abs(c_dk) ** 2)
    # 4 qubits: q0=ia, q1=jb, q2=aa, q3=bb (MSB-first indexing: |q0 q1 q2 q3>)
    psi = np.zeros(16, dtype=np.complex128)
    psi[0b1100] = c_hf
    psi[0b0011] = c_dk
    psi[0b1010] = c_other  # spectator outside {HF, Dk}
    # Apply CX(0->1), CX(0->2), CX(0->3)
    psi1 = np.zeros_like(psi)
    for idx in range(16):
        q0 = (idx >> 3) & 1
        q1 = ((idx >> 2) & 1) ^ q0
        q2 = ((idx >> 1) & 1) ^ q0
        q3 = (idx & 1) ^ q0
        psi1[(q0 << 3) | (q1 << 2) | (q2 << 1) | q3] = psi[idx]
    # Apply H(q0)
    psi2 = np.zeros_like(psi)
    inv_s2 = 1.0 / np.sqrt(2.0)
    for low in range(8):
        a0 = psi1[low]
        a1 = psi1[8 | low]
        psi2[low] = inv_s2 * (a0 + a1)
        psi2[8 | low] = inv_s2 * (a0 - a1)
    p_plus = float(abs(psi2[0b0011]) ** 2)
    p_minus = float(abs(psi2[0b1011]) ** 2)
    exact_cross = float(2.0 * (np.conj(c_hf) * c_dk).real)
    err = abs((p_plus - p_minus) - exact_cross)
    assert err < 1e-14, f"Zero-ancilla interference identity failed: err={err}"
    return err


def extract_interference_from_shots(shots: np.ndarray, i_orb: int, j_orb: int, a_orb: int, b_orb: int, norb: int = 20, n_occ: int = 15) -> dict:
    """Extract P(b_plus), P(b_minus), and 2 Re(c_HF^* c_Dk) from 40-qubit bitstrings."""
    # Expected HF bitstring: orbitals 0..n_occ-1 are 1 for both alpha and beta
    hf = np.zeros(2 * norb, dtype=np.uint8)
    hf[:n_occ] = 1
    hf[norb : norb + n_occ] = 1
    b_plus = hf.copy()
    # After CX(q_ia -> q_jb, q_aa, q_bb) on |D_k> (q_ia=0): (q_ia, q_jb, q_aa, q_bb) = (0, 0, 1, 1)
    b_plus[i_orb] = 0
    b_plus[norb + j_orb] = 0
    b_plus[a_orb] = 1
    b_plus[norb + b_orb] = 1
    b_minus = b_plus.copy()
    b_minus[i_orb] = 1

    n = len(shots)
    n_plus = int(np.sum(np.all(shots == b_plus, axis=1)))
    n_minus = int(np.sum(np.all(shots == b_minus, axis=1)))
    p_plus = n_plus / n
    p_minus = n_minus / n
    cross = p_plus - p_minus
    se = float(np.sqrt(max(p_plus + p_minus - cross ** 2, 0.0) / n))
    return {
        "n_shots": n,
        "n_plus": n_plus,
        "n_minus": n_minus,
        "p_plus": p_plus,
        "p_minus": p_minus,
        "two_re_cross_est": cross,
        "two_re_cross_se": se,
    }


def main():
    err = verify_zero_ancilla_unitary_identity()
    print(f"[Self-test] Zero-ancilla interference identity PASS (err={err:.2e})")

    ap = argparse.ArgumentParser()
    ap.add_argument("--qasm", default="results/fe2s2_swarm/m2_calib_40q_spinfree/circuit_40q_rzz.qasm")
    ap.add_argument("--pair", default="14,14,15,15", help="i_alpha,j_beta,a_alpha,b_beta orbital indices")
    ap.add_argument("--chi", type=int, default=128)
    ap.add_argument("--shots", type=int, default=100)
    ap.add_argument("--submit-helios2e", action="store_true")
    ap.add_argument("--out-json", default="results/fe2s2_swarm/m4_helios2e_phase_sensitive.json")
    args = ap.parse_args()

    i_o, j_o, a_o, b_o = [int(x) for x in args.pair.split(",")]
    base_circ = circuit_from_qasm_str(Path(args.qasm).read_text(encoding="utf-8"), maxwidth=128)
    int_circ, pair_meta = append_zero_ancilla_pair_interference(base_circ, i_o, j_o, a_o, b_o)

    import qnexus as qnx

    qir_bc, _, qstats = pytket_to_clean_qir_bitcode(int_circ, name="fe2s2_phase_interference")
    project = qnx.projects.get_or_create(name=DEFAULT_PROJECT)
    qnx.context.set_active_project(project)
    qir_ref = qnx.qir.upload(qir=qir_bc, name=f"fe2s2_phase_int_{i_o}_{j_o}_{a_o}_{b_o}", project=project)
    sc = run_helios2sc_syntax_check(qir_ref, n_qubits=qstats["n_qubits"], project=project, name="m4_phase_int_sc")
    print(f"[Helios-2SC] status={sc['status']} 2q={qstats['n_2qb_gates']} (rzz={qstats['n_rzz']}, cx={qstats['n_cx']}) cost10={sc['cost_10_shots']}", flush=True)

    out = {
        "schema": "fe2s2-helios2e-phase-sensitive-interference/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "unitary_identity_self_check_err": err,
        "pair": pair_meta,
        "qir_stats": qstats,
        "helios2sc": sc,
        "helios2e_runs": {},
        "resource_ledger": {"real_qpu_submissions": 0, "emulator_system": "Helios-2E"},
    }
    if args.submit_helios2e:
        for mode, noisy in [("noiseless", False), ("qsystem_noisy", True)]:
            shots, meta = run_helios2e_job(
                qir_ref,
                n_qubits=qstats["n_qubits"],
                n_shots=args.shots,
                max_cost=150.0,
                project=project,
                name=f"m4_phase_int_{mode}_chi{args.chi}",
                chi=args.chi,
                precision=64,
                noisy=noisy,
            )
            est = extract_interference_from_shots(shots, i_o, j_o, a_o, b_o)
            out["helios2e_runs"][mode] = {
                "job_id": meta["job_id"],
                "status": meta["status"],
                "cost_hqc": meta["cost_hqc"],
                "wall_s": meta["wall_s"],
                "config_dump": meta["config_dump"],
                "interference": est,
            }
            print(f"  [Helios-2E {mode}] 2*Re(c_HF* c_Dk) = {est['two_re_cross_est']:+.4f} +/- {est['two_re_cross_se']:.4f} (n+={est['n_plus']}, n-={est['n_minus']})", flush=True)

    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print("Wrote", args.out_json)


if __name__ == "__main__":
    main()
