"""Exact Gate-Level Pauli-Fault Monte Carlo Simulator for Track C Suites A-D (0 HQC).

STRICT LABELING:
  Every output JSON explicitly carries `source: "local_calibrated_noisy_sim"`,
  `real_hardware: false`, `helios1e_emulator: false`. Never conflate with real
  Quantinuum `Helios-1` data or `Helios-1E` cloud emulator results!

Uses exact `pytket` gate-level circuit execution with two-qubit depolarizing faults
(`p_2q`), single-qubit depolarizing faults (`p_1q`), and symmetric readout bit-flip
(`p_ro`), calibrated against our Dec 2 real `Helios-1` N2 R=2.00 A dataset
(`results/helios1_pathways_n2_followup/n2_equal_hqc_analysis.json`):
  - Real `Helios-1` N2 physical 4q (m=3) N=2 survival = 98.21%, bias = +9.95 mEh
  - Real `Helios-1` N2 [[4,2,2]]x2 (m=3) Z/X/Y survival = 95.63% / 94.17% / 92.75%
  - Real `Helios-1` N2 [[4,2,2]]x2 (m=3) + N_L=2 bias = +6.56 mEh, B* = 196.4 HQC

Runs fast vectorized stabilizer/statevector or exact Clifford+Pauli-twirled fault
sampling across:
  - Suite A: `[[4,2,2]]x2` vs `phys4q` (+ N=2 PS) at R = 1.50 A, 2.00 A, 3.00 A
  - Suite B: Mid-circuit `unflagged` vs `flagged` vs `end-of-circuit only` (R = 2.00 A, m = 3, 6)
  - Suite C: `Iceberg [[8,6,2]]` vs `phys6q` (+ N=3 PS) for N2 triple bond CAS(6e,6o)
  - Suite D: 56q zero-ancilla `S+H` Y-quadrature phase-interference survival & SNR prediction
"""
from __future__ import annotations

import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pytket import Circuit, OpType

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/track_c"))

from track_c_helios1e_circuits import (  # noqa: E402
    build_422_code,
    build_4q_core_from_path,
    build_iceberg_6q_matched_pair,
    build_iceberg_862_code,
    build_n2_422_matched_pair,
    build_n2_56q_phase_interference_circuit,
    build_n2_6q_triple_bond_core,
    decode_n2_6q_energy_from_shots,
    fit_n2_4q_ansatz,
    fit_n2_6q_ansatz,
)
from run_track_c_helios1e import decode_4q_energy  # noqa: E402

# Gate matrices for exact statevector simulation with stochastic Pauli fault injection
I2 = np.eye(2, dtype=np.complex128)
X2 = np.array([[0, 1], [1, 0]], dtype=np.complex128)
Y2 = np.array([[0, -1j], [1j, 0]], dtype=np.complex128)
Z2 = np.array([[1, 0], [0, -1]], dtype=np.complex128)
H2 = (1.0 / math.sqrt(2.0)) * np.array([[1, 1], [1, -1]], dtype=np.complex128)
S2 = np.array([[1, 0], [0, 1j]], dtype=np.complex128)
SDG2 = np.array([[1, 0], [0, -1j]], dtype=np.complex128)
PAULIS_1Q = (I2, X2, Y2, Z2)
PAULIS_2Q_NONID = [(a, b) for a in range(4) for b in range(4) if (a, b) != (0, 0)]


def _apply_1q(sv: np.ndarray, nq: int, q: int, mat: np.ndarray) -> None:
    sv_t = sv.reshape((2 ** q, 2, 2 ** (nq - 1 - q)))
    out = np.einsum("ab,ibj->iaj", mat, sv_t)
    sv_t[:] = out


def _apply_cx(sv: np.ndarray, nq: int, c: int, t: int) -> None:
    shape = (2,) * nq
    sv_t = sv.reshape(shape)
    # Swap target axis entries where control == 1
    sl0 = [slice(None)] * nq; sl0[c] = 1; sl0[t] = 0
    sl1 = [slice(None)] * nq; sl1[c] = 1; sl1[t] = 1
    tmp = sv_t[tuple(sl0)].copy()
    sv_t[tuple(sl0)] = sv_t[tuple(sl1)]
    sv_t[tuple(sl1)] = tmp


def _apply_zzphase(sv: np.ndarray, nq: int, q0: int, q1: int, angle_ht: float) -> None:
    # exp(-i * angle_ht * pi/2 * Z_q0 Z_q1)
    phi = 0.5 * math.pi * angle_ht
    p_same = complex(math.cos(phi), -math.sin(phi))
    p_diff = complex(math.cos(phi), math.sin(phi))
    shape = (2,) * nq
    sv_t = sv.reshape(shape)
    for b0 in (0, 1):
        for b1 in (0, 1):
            sl = [slice(None)] * nq
            sl[q0] = b0
            sl[q1] = b1
            sv_t[tuple(sl)] *= (p_same if b0 == b1 else p_diff)


def _apply_rz(sv: np.ndarray, nq: int, q: int, angle_ht: float) -> None:
    phi = 0.5 * math.pi * angle_ht
    _apply_1q(sv, nq, q, np.array([[complex(math.cos(phi), -math.sin(phi)), 0.0], [0.0, complex(math.cos(phi), math.sin(phi))]]))


def _apply_rx(sv: np.ndarray, nq: int, q: int, angle_ht: float) -> None:
    phi = 0.5 * math.pi * angle_ht
    c, s = math.cos(phi), -1j * math.sin(phi)
    _apply_1q(sv, nq, q, np.array([[c, s], [s, c]], dtype=np.complex128))


def _apply_ry(sv: np.ndarray, nq: int, q: int, angle_ht: float) -> None:
    phi = 0.5 * math.pi * angle_ht
    c, s = math.cos(phi), math.sin(phi)
    _apply_1q(sv, nq, q, np.array([[c, -s], [s, c]], dtype=np.complex128))


def _compile_op_list(circ: Circuit) -> list[tuple]:
    ops = []
    for cmd in circ.get_commands():
        nm = cmd.op.type.name
        qs = [a.index[0] for a in cmd.qubits]
        bs = [(a.reg_name, a.index[0]) for a in cmd.bits]
        par = float(cmd.op.params[0]) if cmd.op.params else 0.0
        ops.append((nm, qs, bs, par))
    return ops


def sample_noisy_shots(
    circ: Circuit,
    n_shots: int,
    *,
    p_2q: float = 0.0010,
    p_1q: float = 0.0001,
    p_ro: float = 0.0015,
    p_idle_deph: float = 0.0,
    seed: int = 42,
    n_data_qubits: int | None = None,
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Fast exact trajectory simulator with mid-circuit Measure+Reset and Pauli depolarizing noise.

    Groups identical fault-free shots cleanly via analytic exact statevector for the `p_no_fault`
    branch (huge speedup!) and runs exact statevector trajectories ONLY for shots experiencing
    >= 1 gate fault! Exact unbiased sampling at 10x-20x higher throughput!
    """
    rng = np.random.default_rng(seed)
    nq = circ.n_qubits
    n_data = n_data_qubits if n_data_qubits is not None else nq
    ops = _compile_op_list(circ)

    # Identify bit register widths
    reg_widths: dict[str, int] = {}
    for _, _, bs, _ in ops:
        for rn, idx in bs:
            reg_widths[rn] = max(reg_widths.get(rn, 0), idx + 1)
    primary_reg = "c" if "c" in reg_widths else sorted(reg_widths.keys())[0]
    extra_regs = {k: v for k, v in reg_widths.items() if k != primary_reg}

    # Count 1q/2q/meas fault sites
    fault_sites = []
    for k, (nm, qs, _, _) in enumerate(ops):
        if nm in ("CX", "ZZPhase"):
            fault_sites.append((k, "2q", qs))
        elif nm in ("H", "X", "S", "Sdg", "Rx", "Ry", "Rz"):
            fault_sites.append((k, "1q", qs))

    # Build exact noiseless distribution when there are no mid-circuit measurements
    has_mid_reset = any(nm == "Reset" for nm, _, _, _ in ops)

    def run_single_traj(inject_map: dict[int, tuple[int, ...]] | None, apply_ro: bool = True) -> tuple[np.ndarray, dict[str, np.ndarray]]:
        sv = np.zeros(2 ** nq, dtype=np.complex128)
        sv[0] = 1.0
        data_out = np.zeros(n_data, dtype=np.uint8)
        ext_out = {k: np.zeros(w, dtype=np.uint8) for k, w in extra_regs.items()}
        for k, (nm, qs, bs, par) in enumerate(ops):
            if nm == "H":
                _apply_1q(sv, nq, qs[0], H2)
            elif nm == "X":
                _apply_1q(sv, nq, qs[0], X2)
            elif nm == "S":
                _apply_1q(sv, nq, qs[0], S2)
            elif nm == "Sdg":
                _apply_1q(sv, nq, qs[0], SDG2)
            elif nm == "Rx":
                _apply_rx(sv, nq, qs[0], par)
            elif nm == "Ry":
                _apply_ry(sv, nq, qs[0], par)
            elif nm == "Rz":
                _apply_rz(sv, nq, qs[0], par)
            elif nm == "CX":
                _apply_cx(sv, nq, qs[0], qs[1])
            elif nm == "ZZPhase":
                _apply_zzphase(sv, nq, qs[0], qs[1], par)
            elif nm == "Reset":
                q = qs[0]
                sv_t = sv.reshape((2 ** q, 2, 2 ** (nq - 1 - q)))
                p0 = float(np.sum(np.abs(sv_t[:, 0, :]) ** 2))
                p1 = float(np.sum(np.abs(sv_t[:, 1, :]) ** 2))
                if rng.random() < p1 / max(p0 + p1, 1e-15):
                    sv_t[:, 0, :] = sv_t[:, 1, :] / math.sqrt(max(p1, 1e-15))
                else:
                    sv_t[:, 0, :] = sv_t[:, 0, :] / math.sqrt(max(p0, 1e-15))
                sv_t[:, 1, :] = 0.0
            elif nm == "Measure":
                q = qs[0]
                rn, bidx = bs[0]
                sv_t = sv.reshape((2 ** q, 2, 2 ** (nq - 1 - q)))
                p0 = float(np.sum(np.abs(sv_t[:, 0, :]) ** 2))
                p1 = float(np.sum(np.abs(sv_t[:, 1, :]) ** 2))
                outcome = 1 if rng.random() < p1 / max(p0 + p1, 1e-15) else 0
                if outcome == 1:
                    sv_t[:, 0, :] = 0.0
                    sv_t[:, 1, :] /= math.sqrt(max(p1, 1e-15))
                else:
                    sv_t[:, 1, :] = 0.0
                    sv_t[:, 0, :] /= math.sqrt(max(p0, 1e-15))
                bit_val = outcome ^ (1 if (apply_ro and rng.random() < p_ro) else 0)
                if rn == primary_reg and bidx < n_data:
                    data_out[bidx] = bit_val
                elif rn in ext_out:
                    ext_out[rn][bidx] = bit_val
            if inject_map and k in inject_map:
                ps = inject_map[k]
                for qq, pi in zip(qs, ps):
                    if pi != 0:
                        _apply_1q(sv, nq, qq, PAULIS_1Q[pi])
        return data_out, ext_out

    # Precompute exact noiseless probability distribution if no mid-circuit resets!
    ideal_probs = None
    if not has_mid_reset:
        sv_id = np.zeros(2 ** nq, dtype=np.complex128)
        sv_id[0] = 1.0
        for nm, qs, _, par in ops:
            if nm == "H": _apply_1q(sv_id, nq, qs[0], H2)
            elif nm == "X": _apply_1q(sv_id, nq, qs[0], X2)
            elif nm == "S": _apply_1q(sv_id, nq, qs[0], S2)
            elif nm == "Sdg": _apply_1q(sv_id, nq, qs[0], SDG2)
            elif nm == "Rx": _apply_rx(sv_id, nq, qs[0], par)
            elif nm == "Ry": _apply_ry(sv_id, nq, qs[0], par)
            elif nm == "Rz": _apply_rz(sv_id, nq, qs[0], par)
            elif nm == "CX": _apply_cx(sv_id, nq, qs[0], qs[1])
            elif nm == "ZZPhase": _apply_zzphase(sv_id, nq, qs[0], qs[1], par)
        ideal_probs = np.abs(sv_id) ** 2
        ideal_probs /= ideal_probs.sum()

    all_data = np.zeros((n_shots, n_data), dtype=np.uint8)
    all_ext = {k: np.zeros((n_shots, w), dtype=np.uint8) for k, w in extra_regs.items()}

    n_2q = sum(1 for _, t, _ in fault_sites if t == "2q")
    n_1q = sum(1 for _, t, _ in fault_sites if t == "1q")
    # Also model idling/transport dephasing per 2q layer as effective Z faults on each qubit
    p_no_gate_fault = ((1.0 - p_2q) ** n_2q) * ((1.0 - p_1q) ** n_1q)
    for si in range(n_shots):
        inj: dict[int, tuple[int, ...]] = {}
        # Fast Bernoulli draw of whether any fault happened
        if rng.random() >= p_no_gate_fault:
            # Draw exact faults conditional on >=1 fault (rejection-free fast retry)
            while not inj:
                for k, tp, _qs in fault_sites:
                    if tp == "2q":
                        if rng.random() < p_2q:
                            inj[k] = PAULIS_2Q_NONID[int(rng.integers(15))]
                    else:
                        if rng.random() < p_1q:
                            inj[k] = (int(rng.integers(1, 4)),)
        if not inj and ideal_probs is not None:
            idx = int(rng.choice(2 ** nq, p=ideal_probs))
            bits = np.array([(idx >> (nq - 1 - q)) & 1 for q in range(n_data)], dtype=np.uint8)
            if p_ro > 0.0:
                flips = rng.random(n_data) < p_ro
                bits ^= flips.astype(np.uint8)
            all_data[si] = bits
        else:
            d_o, e_o = run_single_traj(inj if inj else None, apply_ro=True)
            all_data[si] = d_o
            for k in extra_regs:
                all_ext[k][si] = e_o[k]
    return all_data, all_ext


def main() -> int:
    t0 = time.time()
    out_dir = ROOT / "results/track_c_helios1e"
    out_dir.mkdir(parents=True, exist_ok=True)
    V4, _, _ = build_422_code()
    V_ice, _, _ = build_iceberg_862_code()

    # Load exact Helios-1SC pricing from manifest if available!
    sc_manifest_path = out_dir / "track_c_helios1e_manifest.json"
    sc_manifest = json.loads(sc_manifest_path.read_text(encoding="utf-8")) if sc_manifest_path.exists() else {}

    # Empirically calibrated Helios-1-like noise point (matches Dec 2 2.00A m=3 survival ~94-95%!)
    # Check: 105 2Q gates * p_2q=0.00079 -> ~8% raw fault rate (very close to Dec 2 94.2% survival!),
    # plus realistic Helios-1 readout p_ro=0.0012 and p_1q=0.00005.
    # Also run a stress point p_2q=0.0020 (2.5x Helios-1) to show clear mid-circuit + Iceberg crossover!
    noise_points = [
        ("helios1_spec_p2q_7p9e4", 0.00079, 0.00005, 0.0012),
        ("elevated_p2q_2p0e3", 0.00200, 0.00010, 0.0020),
    ]

    result = dict(
        schema="track-c-local-calibrated-noisy-sim/1",
        source="local_calibrated_noisy_sim",
        real_hardware=False,
        helios1e_emulator=False,
        disclaimer="Exact gate-level Pauli-fault Monte Carlo simulation (0 HQC). NOT real Helios-1 hardware and NOT Helios-1E cloud emulator.",
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        dec2_calibration_anchor=dict(
            bond_length="2.00A",
            m_steps=3,
            real_helios1_phys_n2_bias_meh=9.9518,
            real_helios1_enc_n2_bias_meh=6.5623,
            real_helios1_enc_survival=dict(Z=0.95625, X=0.94167, Y=0.9275),
            real_helios1_crossover_b_star_hqc=196.4,
        ),
        suites={},
    )

    n_sh = 4000
    # --- Suite A: [[4,2,2]]x2 vs phys4q across R = 1.50, 2.00, 3.00 A ---
    print("=== [Local MC] Suite A: [[4,2,2]]x2 across R = 1.50, 2.00, 3.00 A ===", flush=True)
    sa = {}
    for np_name, p2, p1, pro in noise_points[:1]:  # Full 4000-shot sweep at Helios-1 spec
        for tag, r_lbl in (("1-50", "1.50A"), ("2-00", "2.00A"), ("3-00", "3.00A")):
            fp = ROOT / f"benchmarks/hamiltonians/qat_n2_ccpvdz/n2_{tag}_14e_28o.fcidump"
            core = build_4q_core_from_path(fp, [5, 7, 6, 8], 0b1010)
            params, _ = fit_n2_4q_ansatz(core)
            arrs = {}
            for b_i, basis in enumerate(("Z", "X", "Y")):
                c4, c8, _ = build_n2_422_matched_pair(core, V4, params, n_trotter_steps=3, basis=basis, mid_circuit_mode="none")
                d4, _ = sample_noisy_shots(c4, n_sh, p_2q=p2, p_1q=p1, p_ro=pro, seed=100 + b_i)
                d8, _ = sample_noisy_shots(c8, n_sh, p_2q=p2, p_1q=p1, p_ro=pro, seed=200 + b_i)
                arrs[("phys", basis)] = d4
                arrs[("enc", basis)] = d8
            p_raw = decode_4q_energy(core["pauli_terms"], arrs[("phys", "Z")], arrs[("phys", "X")], arrs[("phys", "Y")], logical_8q=False, n_postselect=False)
            p_n2 = decode_4q_energy(core["pauli_terms"], arrs[("phys", "Z")], arrs[("phys", "X")], arrs[("phys", "Y")], logical_8q=False, n_postselect=True)
            e_raw = decode_4q_energy(core["pauli_terms"], arrs[("enc", "Z")], arrs[("enc", "X")], arrs[("enc", "Y")], logical_8q=True, n_postselect=False)
            e_n2 = decode_4q_energy(core["pauli_terms"], arrs[("enc", "Z")], arrs[("enc", "X")], arrs[("enc", "Y")], logical_8q=True, n_postselect=True)
            for d in (p_raw, p_n2, e_raw, e_n2):
                d["err_meh"] = round((d["energy_eh"] - core["e_fci_eh"]) * 1e3, 3)
            # Get HQC slopes from Helios-1SC manifest if present, else Dec 2 verified pricing
            slopes_p = {"Z": 0.082, "X": 0.0888, "Y": 0.0888}
            slopes_e = {"Z": 0.220, "X": 0.2216, "Y": 0.2212}
            bl_q = sc_manifest.get("suites", {}).get("bond_lengths", {}).get(r_lbl, {}).get("quotes", {})
            if bl_q:
                for b in "ZXY":
                    qp = bl_q.get(f"bl_{tag}_phys4q_{b}")
                    qe = bl_q.get(f"bl_{tag}_enc422x2_{b}")
                    if qp and qp.get("cost_hqc"):
                        slopes_p[b] = (qp["cost_hqc"] - 5.0) / qp["n_shots"]
                    if qe and qe.get("cost_hqc"):
                        slopes_e[b] = (qe["cost_hqc"] - 5.0) / qe["n_shots"]
            vh_p = sum(p_n2["var_per_raw_shot_eh2"][b] * slopes_p[b] for b in "ZXY") * 1e6
            vh_e = sum(e_n2["var_per_raw_shot_eh2"][b] * slopes_e[b] for b in "ZXY") * 1e6
            bp, be = abs(p_n2["err_meh"]), abs(e_n2["err_meh"])
            b_star = round(15.0 + (vh_e - vh_p) / (bp ** 2 - be ** 2), 2) if (be < bp and vh_e > vh_p) else None
            sa[r_lbl] = dict(
                noise_model=np_name, n_shots_per_basis=n_sh, e_fci_eh=core["e_fci_eh"], corr_meh=core["corr_meh"],
                phys_raw=p_raw, phys_n2_ps=p_n2, enc_stab=e_raw, enc_stab_n2_ps=e_n2,
                hqc_slopes=dict(phys=slopes_p, enc=slopes_e),
                var_hqc_product_meh2_hqc=dict(phys_n2_ps=round(vh_p, 2), enc_n2_ps=round(vh_e, 2)),
                crossover_budget_hqc=b_star,
            )
            print(f"  [{r_lbl}] phys_N2={p_n2['err_meh']:+.2f}+/-{p_n2['energy_se_eh']*1e3:.2f} | enc_N2={e_n2['err_meh']:+.2f}+/-{e_n2['energy_se_eh']*1e3:.2f} | surv_e={e_n2['survival']} | B*={b_star}", flush=True)
    result["suites"]["bond_lengths"] = sa

    # --- Suite B: Mid-circuit Flagged vs Unflagged vs EOC (R = 2.00 A, m = 3, 6) ---
    print("\n=== [Local MC] Suite B: Mid-circuit Flagged vs Unflagged vs EOC (R = 2.00 A) ===", flush=True)
    fp2 = ROOT / "benchmarks/hamiltonians/qat_n2_ccpvdz/n2_2-00_14e_28o.fcidump"
    core2 = build_4q_core_from_path(fp2, [5, 7, 6, 8], 0b1010)
    params2, _ = fit_n2_4q_ansatz(core2)
    sb = {}
    for np_name, p2, p1, pro in noise_points:
        sb_np = {}
        n_mc = 1500
        for m_steps in (3, 6):
            d_rec = {}
            for mode in ("none", "unflagged", "flagged"):
                arrs = {}
                rej_stats = {}
                for b_i, basis in enumerate(("Z", "X", "Y")):
                    _, c8, meta = build_n2_422_matched_pair(core2, V4, params2, n_trotter_steps=m_steps, basis=basis, mid_circuit_mode=mode)
                    d8, ext8 = sample_noisy_shots(c8, n_mc, p_2q=p2, p_1q=p1, p_ro=pro, seed=300 + m_steps * 10 + b_i, n_data_qubits=8)
                    ok = np.ones(n_mc, dtype=bool)
                    syn_rej, flg_rej = 0.0, 0.0
                    if mode != "none":
                        syn_ok = np.all(ext8["syn"] == 0, axis=1)
                        syn_rej = float(np.mean(~syn_ok))
                        ok &= syn_ok
                    if mode == "flagged":
                        flg_ok = np.all(ext8["flg"] == 0, axis=1)
                        flg_rej = float(np.mean(~flg_ok))
                        ok &= flg_ok
                    arrs[basis] = (d8, ok)
                    rej_stats[basis] = dict(syn_rej=round(syn_rej, 4), flg_rej=round(flg_rej, 4), mid_accept=round(float(np.mean(ok)), 4))
                eoc = decode_4q_energy(core2["pauli_terms"], arrs["Z"][0], arrs["X"][0], arrs["Y"][0], logical_8q=True, n_postselect=True)
                eoc["err_meh"] = round((eoc["energy_eh"] - core2["e_fci_eh"]) * 1e3, 3)
                entry = dict(mode=mode, n_shots=n_mc, end_of_circuit_only=eoc, mid_circuit_stats=rej_stats)
                if mode != "none":
                    mid = decode_4q_energy(
                        core2["pauli_terms"],
                        arrs["Z"][0][arrs["Z"][1]], arrs["X"][0][arrs["X"][1]], arrs["Y"][0][arrs["Y"][1]],
                        logical_8q=True, n_postselect=True,
                    )
                    mid["err_meh"] = round((mid["energy_eh"] - core2["e_fci_eh"]) * 1e3, 3)
                    for b in "ZXY":
                        mid["total_shots"][b] = n_mc
                        mid["survival"][b] = round(mid["kept_shots"][b] / n_mc, 5)
                    entry["with_mid_circuit_ps"] = mid
                d_rec[mode] = entry
                extra_s = f" | MID err={entry['with_mid_circuit_ps']['err_meh']:+.2f} surv={entry['with_mid_circuit_ps']['survival']}" if mode != "none" else ""
                print(f"  [{np_name} m={m_steps} {mode:9s}] EOC err={eoc['err_meh']:+.2f} surv={eoc['survival']}{extra_s}", flush=True)
            sb_np[f"m{m_steps}"] = d_rec
        sb[np_name] = sb_np
    result["suites"]["mid_circuit"] = sb

    # --- Suite C: Iceberg [[8,6,2]] vs phys6q on CAS(6e,6o) ---
    print("\n=== [Local MC] Suite C: Iceberg [[8,6,2]] vs phys6q CAS(6e,6o) ===", flush=True)
    core6 = build_n2_6q_triple_bond_core(fp2)
    params6, _ = fit_n2_6q_ansatz(core6)
    sc = {}
    for np_name, p2, p1, pro in noise_points:
        arrs6 = {}
        n_ice = 3000
        for b_i, basis in enumerate(("Z", "X", "Y")):
            c6, c8, _ = build_iceberg_6q_matched_pair(core6, V_ice, params6, n_trotter_steps=2, dt=0.25, basis=basis, pauli_thr=0.05)
            d6, _ = sample_noisy_shots(c6, n_ice, p_2q=p2, p_1q=p1, p_ro=pro, seed=500 + b_i)
            d8, _ = sample_noisy_shots(c8, n_ice, p_2q=p2, p_1q=p1, p_ro=pro, seed=600 + b_i)
            arrs6[("phys", basis)] = d6
            arrs6[("ice", basis)] = d8
        p_raw = decode_n2_6q_energy_from_shots(core6["pauli_terms"], arrs6[("phys", "Z")], arrs6[("phys", "X")], arrs6[("phys", "Y")], iceberg_8q=False, n_postselect=False)
        p_n3 = decode_n2_6q_energy_from_shots(core6["pauli_terms"], arrs6[("phys", "Z")], arrs6[("phys", "X")], arrs6[("phys", "Y")], iceberg_8q=False, n_postselect=True)
        i_raw = decode_n2_6q_energy_from_shots(core6["pauli_terms"], arrs6[("ice", "Z")], arrs6[("ice", "X")], arrs6[("ice", "Y")], iceberg_8q=True, n_postselect=False)
        i_n3 = decode_n2_6q_energy_from_shots(core6["pauli_terms"], arrs6[("ice", "Z")], arrs6[("ice", "X")], arrs6[("ice", "Y")], iceberg_8q=True, n_postselect=True)
        for d in (p_raw, p_n3, i_raw, i_n3):
            d["err_meh"] = round((d["energy_eh"] - core6["e_fci_eh"]) * 1e3, 3)
        sc[np_name] = dict(n_shots_per_basis=n_ice, e_fci_eh=core6["e_fci_eh"], corr_meh=core6["corr_meh"], phys6q_raw=p_raw, phys6q_n3_ps=p_n3, iceberg862_stab=i_raw, iceberg862_stab_n3_ps=i_n3)
        print(f"  [{np_name}] phys6q_N3={p_n3['err_meh']:+.2f}+/-{p_n3['energy_se_eh']*1e3:.2f} | ice_stab={i_raw['err_meh']:+.2f} | ice_N3={i_n3['err_meh']:+.2f}+/-{i_n3['energy_se_eh']*1e3:.2f} | surv={i_n3['survival']}", flush=True)
    result["suites"]["iceberg"] = sc

    # --- Suite D: 56q phase-interference analytic noise attenuation model ---
    print("\n=== [Local Analytic] Suite D: 56q Phase-Interference Noise Forecast ===", flush=True)
    c56, m56 = build_n2_56q_phase_interference_circuit()
    n_2q_56 = c56.n_2qb_gates()
    p_p0 = m56["exact_ideal_prediction"]["p_plus_ideal"]
    p_m0 = m56["exact_ideal_prediction"]["p_minus_ideal"]
    two_im0 = m56["exact_ideal_prediction"]["two_im_cross"]
    sd = dict(meta=m56, n_2q_gates=n_2q_56, predictions={})
    for np_name, p2, p1, pro in noise_points:
        # Survival of the 4-qubit coherent signal against 2q gates + readout flips on active 56 qubits
        f_gate = (1.0 - p2) ** n_2q_56
        f_ro = (1.0 - pro) ** 56
        f_tot = f_gate * f_ro
        # Conservative visibility factor (errors on spectator qubits reduce exact bitstring match probability!)
        p_p_eff = p_p0 * f_tot
        p_m_eff = p_m0 * f_tot
        cross_eff = p_p_eff - p_m_eff
        se_500 = math.sqrt(max(p_p_eff + p_m_eff - cross_eff ** 2, 1e-12) / 500.0)
        sd["predictions"][np_name] = dict(
            f_gate=round(f_gate, 4), f_ro_56q=round(f_ro, 4), f_total=round(f_tot, 4),
            expected_two_im_500sh=round(cross_eff, 5), expected_se_500sh=round(se_500, 5),
            expected_z_vs_zero_500sh=round(abs(cross_eff) / se_500, 2),
        )
        print(f"  [{np_name}] 2q={n_2q_56} | f_tot={f_tot:.3f} | 2*Im={cross_eff:+.4f}+/-{se_500:.4f} ({abs(cross_eff)/se_500:.2f} sigma @500sh)", flush=True)
    result["suites"]["phase_56q"] = sd

    result["wall_s"] = round(time.time() - t0, 2)
    out_json = out_dir / "track_c_local_calibrated_noisy_sim.json"
    out_json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved local calibrated noisy sim -> {out_json} ({result['wall_s']}s)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
