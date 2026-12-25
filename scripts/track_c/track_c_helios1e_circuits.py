"""Track C Helios-1E / Helios-1SC Early-FTQC & 56q Phase-Interference Circuit Builder.

NON-NEGOTIABLE GUARDRAIL:
  This module ONLY builds/verifies circuits and QIR bitcode. Any runner script MUST
  hard-assert `device in {"Helios-1E", "Helios-1SC", "Helios-2SC"}` (ZERO real Helios-1 HQC).

Sub-suites implemented:
  A. `[[4,2,2]]x2` Equal-HQC generalization across bond lengths R = 1.50 A and R = 3.00 A
     (building on real Dec 2 Helios-1 R = 2.00 A baseline), matching `prepare_followup_n2.py`.
  B. Mid-circuit Flagged Syndrome Checks vs. End-of-Circuit Post-Selection on `[[4,2,2]]x2`
     (R = 2.00 A, m = 3 and m = 6 Trotter steps). Uses Chao-Reichardt-style 1-syndrome + 1-flag
     ancilla extraction catching weight-2 Z_L / X_L hook errors!
  C. Iceberg `[[8,6,2]]` full triple-bond `CAS(6e,6o)` N2 (R = 2.00 A, [4,9,5,7,6,8]) vs.
     unencoded physical 6q `CAS(6e,6o)` + free N=3 post-selection. Every XX, YY, ZZ term
     compiles to a SINGLE weight-2 native gate!
  D. 56-qubit zero-ancilla `S+H` Y-quadrature phase-interference circuit for full N2 (14e, 28o)
     (scaling up `[2Fe-2S]` Track A2 40q protocol to 56q).
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
from pytket import Circuit
from pytket.passes import AutoRebase
from pytket import OpType
from scipy.linalg import eigh, expm
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/track_c"))
sys.path.insert(0, str(ROOT / "scripts/hardware"))
sys.path.insert(0, str(ROOT / "scripts/n2_swarm"))

from n2_core_logical_422_qpe import (  # noqa: E402
    build_422_code,
    build_n2_4q_core,
    pauli_op,
    read_fcidump_numpy,
)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def add_pauli_exp(circ: Circuit, pauli_str: str, theta: float) -> None:
    """Append exact exp(-i * theta * P) with native ZZPhase for weight-2 and CX ladder for w>=3."""
    if abs(theta) < 1e-12:
        return
    active = [(q, ch) for q, ch in enumerate(pauli_str) if ch != "I"]
    if not active:
        return
    for q, ch in active:
        if ch == "X":
            circ.H(q)
        elif ch == "Y":
            circ.Sdg(q)
            circ.H(q)
    angle_ht = float(2.0 * theta / math.pi)
    if len(active) == 1:
        circ.Rz(angle_ht, active[0][0])
    elif len(active) == 2:
        circ.ZZPhase(angle_ht, active[0][0], active[1][0])
    else:
        for k in range(len(active) - 1):
            circ.CX(active[k][0], active[k + 1][0])
        circ.Rz(angle_ht, active[-1][0])
        for k in range(len(active) - 2, -1, -1):
            circ.CX(active[k][0], active[k + 1][0])
    for q, ch in active:
        if ch == "X":
            circ.H(q)
        elif ch == "Y":
            circ.H(q)
            circ.S(q)


def parity_rotation(circ: Circuit, label: str, theta: float) -> None:
    """Accumulate parity onto two sites, then rotate with a native ZZPhase (matches prepare_followup_n2.py)."""
    active = [i for i, p in enumerate(label) if p != "I"]
    if len(active) < 3:
        add_pauli_exp(circ, label, theta)
        return
    for i in active:
        if label[i] == "X":
            circ.H(i)
        if label[i] == "Y":
            circ.Sdg(i).H(i)
    gates = list(zip(active[:-2], active[1:-1]))
    for i, j in gates:
        circ.CX(i, j)
    circ.ZZPhase(float(2.0 * theta / math.pi), active[-2], active[-1])
    for i, j in reversed(gates):
        circ.CX(i, j)
    for i in active:
        if label[i] == "X":
            circ.H(i)
        if label[i] == "Y":
            circ.H(i).S(i)


def add_422_encode_block(circ: Circuit, offset: int, b0: int, b1: int) -> None:
    q0, q1, q2, q3 = offset, offset + 1, offset + 2, offset + 3
    circ.H(q0)
    circ.CX(q0, q1)
    circ.CX(q1, q2)
    circ.CX(q2, q3)
    if b0:
        circ.X(q0)
        circ.X(q1)
    if b1:
        circ.X(q0)
        circ.X(q2)


def min_weight_422_rep(V4: np.ndarray, lbl2: str) -> tuple[str, float]:
    target = pauli_op(lbl2)
    best = None
    for p0 in "IXYZ":
        for p1 in "IXYZ":
            for p2 in "IXYZ":
                for p3 in "IXYZ":
                    s = p0 + p1 + p2 + p3
                    w = sum(c != "I" for c in s)
                    if best is not None and w >= best[0]:
                        continue
                    M = V4.conj().T @ pauli_op(s) @ V4
                    if np.allclose(M, target, atol=1e-12):
                        best = (w, s, +1.0)
                    elif np.allclose(M, -target, atol=1e-12):
                        best = (w, s, -1.0)
    assert best is not None, f"No [[4,2,2]] rep for {lbl2}"
    return best[1], best[2]


def before_measurement_sv(c: Circuit) -> np.ndarray:
    u = Circuit(c.n_qubits)
    for cmd in c.get_commands():
        if cmd.op.type.name not in ("Measure", "Reset"):
            u.add_gate(cmd.op, cmd.args)
    return u.get_statevector()


def fit_n2_4q_ansatz(core: dict) -> tuple[np.ndarray, float]:
    H4 = core["H4"]
    e_fci = core["e_fci_eh"]
    G_intra = pauli_op("YXII") + pauli_op("IIYX")
    G_cross = pauli_op("IYXI") - pauli_op("YIIX")
    psi0 = np.zeros(16, dtype=np.complex128)
    psi0[0b1010] = 1.0

    def energy(params):
        a, b = params
        psi = expm(-1j * b * G_cross) @ (expm(-1j * a * G_intra) @ psi0)
        return float(np.vdot(psi, H4 @ psi).real)

    best = None
    for x0 in ([0.3, -0.15], [0.6, -0.25], [0.9, -0.35], [1.1, -0.1]):
        res = minimize(energy, x0=x0, method="BFGS")
        if best is None or res.fun < best.fun:
            best = res
    return best.x, float((best.fun - e_fci) * 1e3)


def compile_circuit_to_qir_bc(circ: Circuit, name: str = "track_c_circ", allow_mid_circuit: bool = False) -> tuple[bytes, dict]:
    """Compile pytket circuit to clean Helios-compatible QIR bitcode (BASE or ADAPTIVE for mid-circuit)."""
    import pyqir
    from pytket.qir import QIRFormat, QIRProfile, pytket_to_qir

    c = circ.copy()
    allowed = {
        OpType.ZZPhase, OpType.CX, OpType.Rx, OpType.Ry, OpType.Rz,
        OpType.H, OpType.X, OpType.S, OpType.Sdg,
    }
    # Rebase only unitary gates cleanly; Reset & Measure stay intact
    AutoRebase({OpType.ZZPhase, OpType.CX, OpType.Rx, OpType.Ry, OpType.Rz, OpType.H, OpType.X}).apply(c)
    prof = QIRProfile.BASE
    ir = pytket_to_qir(c, name=name, qir_format=QIRFormat.STRING, profile=prof)
    if isinstance(ir, bytes):
        ir = ir.decode("utf-8")
    ir = "\n".join(ln for ln in ir.splitlines() if "declare i1 @__quantum__qis__read_result__body" not in ln) + "\n"
    mod = pyqir.Module.from_ir(pyqir.Context(), ir)
    bc = bytes(mod.bitcode)
    n_2q = c.n_2qb_gates()
    n_meas = c.n_gates_of_type(OpType.Measure)
    n_reset = c.n_gates_of_type(OpType.Reset)
    stats = dict(
        n_qubits=int(c.n_qubits),
        n_bits=int(c.n_bits),
        n_gates=int(c.n_gates),
        n_2qb_gates=int(n_2q),
        n_measure=int(n_meas),
        n_reset=int(n_reset),
        depth=int(c.depth()),
        depth_2q=int(c.depth_by_type({OpType.ZZPhase, OpType.CX})),
        qir_profile="BASE",
        has_mid_circuit_reset=bool(n_reset > 0),
        qir_sha256=sha256_bytes(bc),
        qir_bytes=len(bc),
    )
    return bc, stats


# ---------------------------------------------------------------------------
# Suite A: [[4,2,2]]x2 Generalization (R = 1.50 A, 2.00 A, 3.00 A)
# ---------------------------------------------------------------------------

def build_4q_core_from_path(fci_path: Path, act_idx: list[int], hf_bitstring: int) -> dict:
    """Wrapper compatible with both local and remote n2_core_logical_422_qpe.py."""
    try:
        return build_n2_4q_core(act_idx, hf_bitstring, fci_path=fci_path)
    except TypeError:
        # Fallback if running against unedited remote copy
        norb, nelec, ecore, h1, eri, fci_sha = read_fcidump_numpy(fci_path)
        n_occ = nelec // 2
        occ_in_act = [o for o in act_idx if o < n_occ]
        core_idx = [c for c in range(n_occ) if c not in occ_in_act]
        e_core4 = float(ecore)
        for c in core_idx:
            e_core4 += 2.0 * float(h1[c, c])
            for d in core_idx:
                e_core4 += 2.0 * float(eri[c, c, d, d]) - float(eri[c, d, d, c])
        h1_4 = np.zeros((4, 4), dtype=np.float64)
        for p_i, p in enumerate(act_idx):
            for q_i, q in enumerate(act_idx):
                val = float(h1[p, q])
                for c in core_idx:
                    val += 2.0 * float(eri[p, q, c, c]) - float(eri[p, c, c, q])
                h1_4[p_i, q_i] = val
        eri_4 = eri[np.ix_(act_idx, act_idx, act_idx, act_idx)]
        pauli_terms: dict[str, float] = {"IIII": e_core4}

        def add_term(lbl: str, coeff: float):
            if abs(coeff) > 1e-13:
                pauli_terms[lbl] = pauli_terms.get(lbl, 0.0) + float(coeff)

        for p in range(4):
            hp = 2.0 * h1_4[p, p] + eri_4[p, p, p, p]
            add_term("IIII", 0.5 * hp)
            zl = ["I"] * 4; zl[p] = "Z"; add_term("".join(zl), -0.5 * hp)
        for p in range(4):
            for q in range(p + 1, 4):
                v_pq = 4.0 * eri_4[p, p, q, q] - 2.0 * eri_4[p, q, q, p]
                add_term("IIII", 0.25 * v_pq)
                zp = ["I"] * 4; zp[p] = "Z"; add_term("".join(zp), -0.25 * v_pq)
                zq = ["I"] * 4; zq[q] = "Z"; add_term("".join(zq), -0.25 * v_pq)
                zpq = ["I"] * 4; zpq[p] = "Z"; zpq[q] = "Z"; add_term("".join(zpq), 0.25 * v_pq)
                l_pq = eri_4[p, q, p, q]
                xpq = ["I"] * 4; xpq[p] = "X"; xpq[q] = "X"; add_term("".join(xpq), 0.5 * l_pq)
                ypq = ["I"] * 4; ypq[p] = "Y"; ypq[q] = "Y"; add_term("".join(ypq), 0.5 * l_pq)
        pauli_terms = {k: float(v) for k, v in sorted(pauli_terms.items()) if abs(v) > 1e-12}
        H4 = sum(c * pauli_op(lbl) for lbl, c in pauli_terms.items())
        hw2 = [s for s in range(16) if bin(s).count("1") == 2]
        evals, evecs = eigh(H4[np.ix_(hw2, hw2)])
        return dict(
            fcidump_sha256=fci_sha,
            act_idx=act_idx,
            hf_bitstring=hf_bitstring,
            e_hf_eh=float(H4[hf_bitstring, hf_bitstring].real),
            e_fci_eh=float(evals[0]),
            corr_meh=round((float(evals[0]) - float(H4[hf_bitstring, hf_bitstring].real)) * 1e3, 4),
            hf_overlap_sq=round(float(abs(evecs[hw2.index(hf_bitstring), 0]) ** 2), 5),
            pauli_terms=pauli_terms,
            H4=H4,
        )


def _apply_grouped_422_ops(circ: Circuit, ops: list[tuple[str, float]], reps: dict) -> None:
    def mapped(label):
        for pair in (label[:2], label[2:]):
            if pair not in reps:
                raise KeyError(pair)
        a, b = reps[label[:2]], reps[label[2:]]
        return a[0] + b[0], a[1] * b[1]

    for is_z, block in itertools.groupby(ops, key=lambda p: set(p[0]) <= {"I", "Z"}):
        group = list(block)
        if is_z and sum(p[:2] != "II" and p[2:] != "II" for p, _ in group) >= 2:
            gates = [(0, 2), (0, 1), (4, 6), (4, 5)]
            for i, j in gates:
                circ.CX(i, j)
            for p, ang in group:
                label = ["I"] * 8
                for i, q in enumerate([2, 1, 6, 5]):
                    label[q] = p[i]
                add_pauli_exp(circ, "".join(label), ang)
            for i, j in reversed(gates):
                circ.CX(i, j)
        else:
            for p, ang in group:
                label, sign = mapped(p)
                parity_rotation(circ, label, ang * sign)


def build_n2_422_matched_pair(
    core: dict,
    V4: np.ndarray,
    params: np.ndarray,
    n_trotter_steps: int,
    *,
    dt: float = 0.35,
    basis: str = "Z",
    mid_circuit_mode: str = "none",
) -> tuple[Circuit, Circuit, dict]:
    """Build matched (4q phys, 8q+anc [[4,2,2]]x2) circuits.

    mid_circuit_mode in {"none", "unflagged", "flagged"}:
      - "none": 8q, end-of-circuit transversal stabilizer only.
      - "unflagged": 9q (8 data + 1 reusable syndrome ancilla), checks ZZZZ & XXXX on both
        blocks after every mid-point Trotter block.
      - "flagged": 10q (8 data + 1 syndrome + 1 flag ancilla), Chao-Reichardt-style flagged
        ZZZZ & XXXX syndrome checks catching weight-2 logical hook errors!
    """
    assert mid_circuit_mode in ("none", "unflagged", "flagged")
    a, b = float(params[0]), float(params[1])
    reps = {k: min_weight_422_rep(V4, k) for k in ("II", "XI", "IX", "XX", "ZI", "IZ", "ZZ", "YY", "YI", "IY", "YX", "XY")}
    layer = [(p, dt * v) for p, v in core["pauli_terms"].items() if p != "IIII" and abs(v) > 0.05]

    # 4q physical circuit
    c4 = Circuit(4, 4)
    c4.X(0).X(2)
    for p, ang in [("YXII", a), ("IIYX", a), ("IYXI", b), ("YIIX", -b)] + layer * n_trotter_steps:
        add_pauli_exp(c4, p, ang)
    sv4 = c4.get_statevector()
    e4 = float(np.vdot(sv4, core["H4"] @ sv4).real)

    # 8q logical circuit (optional syndrome + flag ancillas)
    if mid_circuit_mode == "none":
        c8 = Circuit(8, 8)
    elif mid_circuit_mode == "unflagged":
        c8 = Circuit(9, 8)
        syn_bits = c8.add_c_register("syn", 4 * max(1, 1 if n_trotter_steps < 6 else 2))
        s_idx = 0
    else:
        c8 = Circuit(10, 8)
        # 2 blocks * (Z_syn, Z_flag, X_syn, X_flag) = 8 bits per checkpoint
        n_ckpts = 1 if n_trotter_steps < 6 else 2
        syn_bits = c8.add_c_register("syn", 4 * n_ckpts)
        flg_bits = c8.add_c_register("flg", 4 * n_ckpts)
        s_idx = 0

    add_422_encode_block(c8, 0, 1, 0)
    add_422_encode_block(c8, 4, 1, 0)
    prep_ops = [("YXII", a), ("IIYX", a), ("IYXI", b), ("YIIX", -b)]
    _apply_grouped_422_ops(c8, prep_ops, reps)

    def add_syndrome_checkpoint():
        nonlocal s_idx
        anc_s = 8
        anc_f = 9
        for blk_off in (0, 4):
            qs = [blk_off, blk_off + 1, blk_off + 2, blk_off + 3]
            # ZZZZ check (catches X errors; flag catches Z_s -> Z_2 Z_3 logical hook!)
            c8.Reset(anc_s)
            if mid_circuit_mode == "flagged":
                c8.Reset(anc_f)
                c8.H(anc_f)
            c8.CX(qs[0], anc_s)
            if mid_circuit_mode == "flagged":
                c8.CX(anc_f, anc_s)
            c8.CX(qs[1], anc_s)
            c8.CX(qs[2], anc_s)
            if mid_circuit_mode == "flagged":
                c8.CX(anc_f, anc_s)
            c8.CX(qs[3], anc_s)
            c8.Measure(anc_s, syn_bits[s_idx])
            if mid_circuit_mode == "flagged":
                c8.H(anc_f)
                c8.Measure(anc_f, flg_bits[s_idx])
            s_idx += 1

            # XXXX check (catches Z errors; flag catches X_s -> X_2 X_3 logical hook!)
            c8.Reset(anc_s)
            c8.H(anc_s)
            if mid_circuit_mode == "flagged":
                c8.Reset(anc_f)
            c8.CX(anc_s, qs[0])
            if mid_circuit_mode == "flagged":
                c8.CX(anc_s, anc_f)
            c8.CX(anc_s, qs[1])
            c8.CX(anc_s, qs[2])
            if mid_circuit_mode == "flagged":
                c8.CX(anc_s, anc_f)
            c8.CX(anc_s, qs[3])
            c8.H(anc_s)
            c8.Measure(anc_s, syn_bits[s_idx])
            if mid_circuit_mode == "flagged":
                c8.Measure(anc_f, flg_bits[s_idx])
            s_idx += 1

    # Insert syndrome check(s) at midpoints (e.g., m=3 -> after step 1; m=6 -> after steps 2 and 4)
    ckpt_after = set()
    if mid_circuit_mode != "none" and n_trotter_steps > 0:
        if n_trotter_steps < 6:
            ckpt_after.add(n_trotter_steps // 2)
        else:
            ckpt_after.add(2)
            ckpt_after.add(4)

    cur_ops: list[tuple[str, float]] = []
    for step_i in range(1, n_trotter_steps + 1):
        cur_ops.extend(layer)
        if step_i in ckpt_after:
            _apply_grouped_422_ops(c8, cur_ops, reps)
            cur_ops = []
            add_syndrome_checkpoint()
    if cur_ops:
        _apply_grouped_422_ops(c8, cur_ops, reps)

    # Exact statevector check for pure unitary (mid_circuit_mode == "none")
    ov_sq = None
    if mid_circuit_mode == "none":
        sv8 = before_measurement_sv(c8)
        V8 = np.kron(V4, V4)
        ov_sq = float(abs(np.vdot(V8 @ sv4, sv8)) ** 2)
        assert abs(ov_sq - 1.0) < 1e-10, f"[[4,2,2]]x2 mismatch: fid={ov_sq}"

    # Transversal readout basis on data qubits
    for q in range(4):
        if basis == "Y":
            c4.Sdg(q)
        if basis != "Z":
            c4.H(q)
        c4.Measure(q, q)
    for q in range(8):
        if basis == "Y":
            c8.Sdg(q)
        if basis != "Z":
            c8.H(q)
        c8.Measure(q, q)

    meta = dict(
        n_trotter_steps=n_trotter_steps,
        dt=dt,
        basis=basis,
        mid_circuit_mode=mid_circuit_mode,
        checkpoints_after=sorted(ckpt_after),
        ideal_energy_eh=round(e4, 6),
        ideal_err_vs_fci_meh=round((e4 - core["e_fci_eh"]) * 1e3, 4),
        logical_physical_fidelity=round(ov_sq, 12) if ov_sq is not None else None,
        n_syn_bits=int(s_idx) if mid_circuit_mode != "none" else 0,
        n_flg_bits=int(s_idx) if mid_circuit_mode == "flagged" else 0,
    )
    return c4, c8, meta


# ---------------------------------------------------------------------------
# Suite C: Iceberg [[8,6,2]] Full Triple-Bond CAS(6e,6o) N2 (R = 2.00 A)
# ---------------------------------------------------------------------------

def build_n2_6q_triple_bond_core(fci_path: Path | None = None) -> dict:
    """Exact seniority-0 CAS(6e,6o) triple-bond Hamiltonian [4, 9, 5, 7, 6, 8] (HF = |101010>)."""
    if fci_path is None:
        fci_path = ROOT / "benchmarks/hamiltonians/qat_n2_ccpvdz/n2_2-00_14e_28o.fcidump"
    act_idx = [4, 9, 5, 7, 6, 8]
    hf_bs = 0b101010
    norb, nelec, ecore, h1, eri, fci_sha = read_fcidump_numpy(fci_path)
    n_occ = nelec // 2
    occ_in_act = [o for o in act_idx if o < n_occ]
    core_idx = [c for c in range(n_occ) if c not in occ_in_act]

    e_core6 = float(ecore)
    for c in core_idx:
        e_core6 += 2.0 * float(h1[c, c])
        for d in core_idx:
            e_core6 += 2.0 * float(eri[c, c, d, d]) - float(eri[c, d, d, c])
    h1_6 = np.zeros((6, 6), dtype=np.float64)
    for p_i, p in enumerate(act_idx):
        for q_i, q in enumerate(act_idx):
            val = float(h1[p, q])
            for c in core_idx:
                val += 2.0 * float(eri[p, q, c, c]) - float(eri[p, c, c, q])
            h1_6[p_i, q_i] = val
    eri_6 = eri[np.ix_(act_idx, act_idx, act_idx, act_idx)]

    pauli_terms: dict[str, float] = {"IIIIII": e_core6}

    def add_term(lbl: str, coeff: float):
        if abs(coeff) > 1e-13:
            pauli_terms[lbl] = pauli_terms.get(lbl, 0.0) + float(coeff)

    for p in range(6):
        hp = 2.0 * h1_6[p, p] + eri_6[p, p, p, p]
        add_term("IIIIII", 0.5 * hp)
        zl = ["I"] * 6; zl[p] = "Z"; add_term("".join(zl), -0.5 * hp)
    for p in range(6):
        for q in range(p + 1, 6):
            v_pq = 4.0 * eri_6[p, p, q, q] - 2.0 * eri_6[p, q, q, p]
            add_term("IIIIII", 0.25 * v_pq)
            zp = ["I"] * 6; zp[p] = "Z"; add_term("".join(zp), -0.25 * v_pq)
            zq = ["I"] * 6; zq[q] = "Z"; add_term("".join(zq), -0.25 * v_pq)
            zpq = ["I"] * 6; zpq[p] = "Z"; zpq[q] = "Z"; add_term("".join(zpq), 0.25 * v_pq)
            l_pq = eri_6[p, q, p, q]
            xpq = ["I"] * 6; xpq[p] = "X"; xpq[q] = "X"; add_term("".join(xpq), 0.5 * l_pq)
            ypq = ["I"] * 6; ypq[p] = "Y"; ypq[q] = "Y"; add_term("".join(ypq), 0.5 * l_pq)

    pauli_terms = {k: float(v) for k, v in sorted(pauli_terms.items()) if abs(v) > 1e-12}
    H6 = sum(c * pauli_op(lbl) for lbl, c in pauli_terms.items())
    hw3 = [s for s in range(64) if bin(s).count("1") == 3]
    evals, evecs = eigh(H6[np.ix_(hw3, hw3)])
    e_fci = float(evals[0])
    e_hf = float(H6[hf_bs, hf_bs].real)
    hf_ov2 = float(abs(evecs[hw3.index(hf_bs), 0]) ** 2)
    return dict(
        fcidump_sha256=fci_sha,
        act_idx=act_idx,
        hf_bitstring=hf_bs,
        e_hf_eh=e_hf,
        e_fci_eh=e_fci,
        corr_meh=round((e_fci - e_hf) * 1e3, 4),
        hf_overlap_sq=round(hf_ov2, 5),
        pauli_terms=pauli_terms,
        H6=H6,
    )


def build_iceberg_862_code() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact isometry V: C^{2^6} -> C^{2^8} for Iceberg [[8,6,2]] code.

    Stabilizers: S_X = X^{otimes 8}, S_Z = Z^{otimes 8}.
    Logical generators (k = 0..5):
      X_k^L = X_0 X_{k+1}
      Z_k^L = Z_{k+1} Z_7
    Consequence (exact weight-2 compilation for ALL chemistry pairs!):
      X_k^L X_j^L = + X_{k+1} X_{j+1}   (weight 2!)
      Z_k^L Z_j^L = + Z_{k+1} Z_{j+1}   (weight 2!)
      Y_k^L Y_j^L = - Y_{k+1} Y_{j+1}   (weight 2! Verify sign below!)
    Let's verify Y_k^L:
      Y_k^L = i X_k^L Z_k^L = i (X_0 X_{k+1})(Z_{k+1} Z_7) = X_0 (i X_{k+1} Z_{k+1}) Z_7 = X_0 Y_{k+1} Z_7.
      Wait: (i X Z = +Y? No: X Z = -i Y -> i X Z = +Y!).
      Check Y_k^L Y_j^L = (X_0 Y_{k+1} Z_7)(X_0 Y_{j+1} Z_7) = + Y_{k+1} Y_{j+1} (since X_0^2 = Z_7^2 = I)!
      Verify explicitly with matrices!
    """
    V = np.zeros((256, 64), dtype=np.complex128)
    inv_s2 = 1.0 / math.sqrt(2.0)
    # |b0..b5>_L = (|0, b0..b5, parity> + |1, ~b0..~b5, ~parity>)/sqrt(2) where parity = xor(b)
    # Check Z_k^L = Z_{k+1} Z_7: eigenvalue on |0, b, p> is (-1)^{b_k ^ p} — wait!
    # We want Z_k^L = Z_{k+1} Z_7 to have eigenvalue (-1)^{b_k}!
    # So fix q_7 = 0 in the first branch, q_7 = 1 in the second branch!
    # Check: on (|0, b0..b5, 0> + |1, ~b0..~b5, 1>)/sqrt(2):
    #   Wait: S_Z = Z^{otimes 8} requires EVEN Hamming weight of ALL 8 qubits!
    #   If b has odd weight, flipping q_0 fixes S_Z parity:
    #     |b0..b5>_L = (|parity(b), b0..b5, 0> + |~parity(b), ~b0..~b5, 1>) / sqrt(2) !!
    #   Let's check ALL 4 conditions!
    #     1) S_Z parity: branch 1 has parity(b) + sum(b) + 0 = EVEN! Branch 2 flips all 8 bits -> EVEN!
    #     2) S_X = X^{otimes 8}: swaps branch 1 <-> branch 2 -> eigenvalue +1!
    #     3) Z_k^L = Z_{k+1} Z_7: on branch 1 = (-1)^{b_k + 0} = (-1)^{b_k}! On branch 2 = (-1)^{(1-b_k) + 1} = (-1)^{b_k}! EXACT!
    #     4) X_k^L = X_0 X_{k+1}: flips b_k AND parity(b) -> maps |b>_L -> |b ^ e_k>_L! EXACT!
    for idx in range(64):
        bits = [(idx >> (5 - k)) & 1 for k in range(6)]
        par = sum(bits) & 1
        s1 = (par << 7) | (idx << 1) | 0
        s2 = s1 ^ 0xFF
        V[s1, idx] = inv_s2
        V[s2, idx] = inv_s2

    SX = pauli_op("X" * 8)
    SZ = pauli_op("Z" * 8)
    assert np.max(np.abs(SX @ V - V)) < 1e-14
    assert np.max(np.abs(SZ @ V - V)) < 1e-14
    # Verify single-logical Z_k^L = Z_{k+1} Z_7 and pair XX, YY, ZZ!
    for k in range(6):
        zk = ["I"] * 8; zk[k + 1] = "Z"; zk[7] = "Z"
        z_t = ["I"] * 6; z_t[k] = "Z"
        assert np.max(np.abs(V.conj().T @ pauli_op("".join(zk)) @ V - pauli_op("".join(z_t)))) < 1e-13
        for j in range(k + 1, 6):
            for p_ch in ("X", "Y", "Z"):
                p8 = ["I"] * 8; p8[k + 1] = p_ch; p8[j + 1] = p_ch
                p6 = ["I"] * 6; p6[k] = p_ch; p6[j] = p_ch
                assert np.max(np.abs(V.conj().T @ pauli_op("".join(p8)) @ V - pauli_op("".join(p6)))) < 1e-13
    return V, SX, SZ


def iceberg_map_6_to_8(lbl6: str) -> tuple[str, float]:
    """Exact weight-2 Iceberg [[8,6,2]] logical mapping for all Z_k, Z_j Z_k, X_j X_k, Y_j Y_k."""
    active = [(k, ch) for k, ch in enumerate(lbl6) if ch != "I"]
    if not active:
        return "I" * 8, +1.0
    if len(active) == 1 and active[0][1] == "Z":
        k = active[0][0]
        p = ["I"] * 8; p[k + 1] = "Z"; p[7] = "Z"
        return "".join(p), +1.0
    if len(active) == 2:
        (j, cj), (k, ck) = active
        if cj == ck and cj in ("X", "Y", "Z"):
            p = ["I"] * 8; p[j + 1] = cj; p[k + 1] = ck
            return "".join(p), +1.0
        # Handle Y_j X_k = (X_0 Y_{j+1} Z_7)(X_0 X_{k+1}) = + Y_{j+1} X_{k+1} Z_7 (weight 3!)
        if cj == "Y" and ck == "X":
            p = ["I"] * 8; p[j + 1] = "Y"; p[k + 1] = "X"; p[7] = "Z"
            return "".join(p), +1.0
        if cj == "X" and ck == "Y":
            p = ["I"] * 8; p[j + 1] = "X"; p[k + 1] = "Y"; p[7] = "Z"
            return "".join(p), +1.0
    raise ValueError(f"Unsupported Iceberg operator: {lbl6}")


def add_iceberg_encode(circ: Circuit, bits: list[int]) -> None:
    """Prepare |bits>_L in Iceberg [[8,6,2]] (q0=parity, q1..6=data, q7=0/1 anchor)."""
    assert len(bits) == 6
    # Start from GHZ8 = (|00000000> + |11111111>)/sqrt(2) = |000000>_L
    circ.H(0)
    for q in range(7):
        circ.CX(q, q + 1)
    # Apply X_k^L = X_0 X_{k+1} for each bit == 1
    par = sum(bits) & 1
    if par:
        circ.X(0)
    for k, b in enumerate(bits):
        if b:
            circ.X(k + 1)


def fit_n2_6q_ansatz(core6: dict) -> tuple[np.ndarray, float]:
    """Compact 3-pair + 1-interpair symmetry-adapted ansatz for N2 CAS(6e,6o) [4,9,5,7,6,8].

    In ordering [4,9 | 5,7 | 6,8], HF = |101010>.
    Generators:
      G_sigma = Y0 X1      (pair 4 <-> 9, sigma_g <-> sigma_u*)
      G_pi    = Y2 X3 + Y4 X5  (pairs 5<->7 and 6<->8, degenerate pi!)
      G_sp    = (Y0 X3 - Y1 X2) + (Y0 X5 - Y1 X4)  (sigma <-> pi coupling!)
      G_pp    = I I I Y X I? (qubits 3,4: I I I Y X I and Y2 I I I I X -> pi_x <-> pi_y!)
    """
    H6 = core6["H6"]
    e_fci = core6["e_fci_eh"]
    G_sig = pauli_op("YXIIII")
    G_pi = pauli_op("IIYXII") + pauli_op("IIIIYX")
    G_pp = pauli_op("IIIYXI") - pauli_op("IIYIIX")
    G_sp = pauli_op("IYXIII") - pauli_op("YIIXII") + pauli_op("IYIIIX") - pauli_op("YIIIXI")
    # Wait: verify IYXIII flips (1,2) from 10->11 on (0,1), (2,3) = 10->00 -> Wait:
    # From HF=|10 10 10>, to excite pair from (0) to (3): q0:1->0, q3:0->1 -> Y0 I I X I I!
    # From HF=|10 10 10>, to excite pair from (2) to (1): q2:1->0, q1:0->1 -> I X Y I I I!
    G_sp = (pauli_op("YIIXII") - pauli_op("IXYIII")) + (pauli_op("YIIIIX") - pauli_op("IXIIYI"))
    psi0 = np.zeros(64, dtype=np.complex128)
    psi0[0b101010] = 1.0

    ops = [
        ("YXIIII", 0),
        ("IIYXII", 1), ("IIIIYX", 1),
        ("IIIYXI", 2), ("IIYIIX", -2),
        ("YIIXII", 3), ("IXYIII", -3),
        ("YIIIIX", 3), ("IXIIYI", -3),
    ]
    mats = [(pauli_op(lbl), idx) for lbl, idx in ops]

    def energy(params):
        psi = psi0.copy()
        for mat, idx in mats:
            sgn = 1.0 if idx >= 0 else -1.0
            psi = expm(-1j * sgn * params[abs(idx)] * mat) @ psi
        return float(np.vdot(psi, H6 @ psi).real)

    best = None
    for x0 in ([0.5, 0.5, -0.15, -0.1], [0.7, 0.65, -0.2, -0.15], [0.4, 0.7, -0.25, 0.1]):
        res = minimize(energy, x0=x0, method="BFGS")
        if best is None or res.fun < best.fun:
            best = res
    return best.x, float((best.fun - e_fci) * 1e3)


def build_iceberg_6q_matched_pair(
    core6: dict,
    V_ice: np.ndarray,
    params: np.ndarray,
    n_trotter_steps: int = 2,
    *,
    dt: float = 0.25,
    basis: str = "Z",
    pauli_thr: float = 0.05,
) -> tuple[Circuit, Circuit, dict]:
    """Build matched (6q physical, 8q Iceberg [[8,6,2]]) circuits for N2 triple bond CAS(6e,6o)."""
    t0, t1, t2, t3 = [float(x) for x in params]
    prep_ops = [
        ("YXIIII", t0),
        ("IIYXII", t1), ("IIIIYX", t1),
        ("IIIYXI", t2), ("IIYIIX", -t2),
        ("YIIXII", t3), ("IXYIII", -t3),
        ("YIIIIX", t3), ("IXIIYI", -t3),
    ]
    layer = [(p, dt * v) for p, v in core6["pauli_terms"].items() if p != "IIIIII" and abs(v) > pauli_thr]
    all_ops = prep_ops + layer * n_trotter_steps

    # 6q physical circuit
    c6 = Circuit(6, 6)
    c6.X(0).X(2).X(4)  # HF = |101010>
    for p, ang in all_ops:
        add_pauli_exp(c6, p, ang)
    sv6 = c6.get_statevector()
    e6 = float(np.vdot(sv6, core6["H6"] @ sv6).real)

    # 8q Iceberg [[8,6,2]] logical circuit (100% weight-2 for ALL Z, ZZ, XX, YY!)
    c8 = Circuit(8, 8)
    add_iceberg_encode(c8, [1, 0, 1, 0, 1, 0])
    for p, ang in all_ops:
        p8, sgn = iceberg_map_6_to_8(p)
        add_pauli_exp(c8, p8, sgn * ang)

    sv8 = before_measurement_sv(c8)
    ov_sq = float(abs(np.vdot(V_ice @ sv6, sv8)) ** 2)
    assert abs(ov_sq - 1.0) < 1e-10, f"Iceberg [[8,6,2]] state mismatch: fid={ov_sq}"

    for q in range(6):
        if basis == "Y":
            c6.Sdg(q)
        if basis != "Z":
            c6.H(q)
    c6.measure_all()
    for q in range(8):
        if basis == "Y":
            c8.Sdg(q)
        if basis != "Z":
            c8.H(q)
    c8.measure_all()

    meta = dict(
        n_trotter_steps=n_trotter_steps,
        dt=dt,
        pauli_thr=pauli_thr,
        n_layer_terms=len(layer),
        basis=basis,
        ideal_energy_eh=round(e6, 6),
        ideal_err_vs_fci_meh=round((e6 - core6["e_fci_eh"]) * 1e3, 4),
        logical_physical_fidelity=round(ov_sq, 12),
    )
    return c6, c8, meta


def decode_n2_6q_energy_from_shots(
    pauli_terms: dict[str, float],
    shots_z: np.ndarray,
    shots_x: np.ndarray,
    shots_y: np.ndarray,
    *,
    iceberg_8q: bool = False,
    n_postselect: bool = False,
) -> dict:
    """Decode CAS(6e,6o) energy from transversal Z, X, Y shots with optional stabilizer + N_L=3 PS."""
    def keep_stabilizer(arr: np.ndarray) -> np.ndarray:
        if not iceberg_8q:
            return np.ones(len(arr), dtype=bool)
        # S_Z = Z^8, S_X = X^8, S_Y = Y^8 = S_X S_Z -> even parity across all 8 qubits!
        return (np.sum(arr, axis=1) % 2) == 0

    def to_logical_bits(arr: np.ndarray, basis: str) -> np.ndarray:
        if not iceberg_8q:
            return arr
        # Z_k^L = Z_{k+1} Z_7 -> bit = b_{k+1} ^ b_7
        # X_k^L = X_0 X_{k+1} -> bit = b_0 ^ b_{k+1}
        # For Y pairs, Y_j^L Y_k^L = Y_{j+1} Y_{k+1} -> bit = b_{j+1} ^ b_{k+1} (return raw b_{1..6}!)
        if basis == "Z":
            return (arr[:, 1:7] ^ arr[:, 7:8]).astype(np.uint8)
        elif basis == "X":
            return (arr[:, 0:1] ^ arr[:, 1:7]).astype(np.uint8)
        else:
            return arr[:, 1:7].astype(np.uint8)

    mz = keep_stabilizer(shots_z)
    mx = keep_stabilizer(shots_x)
    my = keep_stabilizer(shots_y)

    if n_postselect:
        lz_all = to_logical_bits(shots_z, "Z")
        # N_L = 3 pairs in 6 orbitals!
        mz = mz & (np.sum(lz_all, axis=1) == 3)

    bz = to_logical_bits(shots_z[mz], "Z")
    bx = to_logical_bits(shots_x[mx], "X")
    by = to_logical_bits(shots_y[my], "Y")

    # Convert bits {0,1} -> eigenvalues {+1,-1}
    sz_e = 1.0 - 2.0 * bz.astype(np.float64)
    sx_e = 1.0 - 2.0 * bx.astype(np.float64)
    sy_e = 1.0 - 2.0 * by.astype(np.float64)

    e_z = np.zeros(len(sz_e), dtype=np.float64)
    e_x = np.zeros(len(sx_e), dtype=np.float64)
    e_y = np.zeros(len(sy_e), dtype=np.float64)
    e_id = 0.0

    for lbl, coeff in pauli_terms.items():
        if lbl == "IIIIII":
            e_id += coeff
        elif set(lbl) <= {"I", "Z"}:
            idx = [k for k, ch in enumerate(lbl) if ch == "Z"]
            prod = np.ones(len(sz_e), dtype=np.float64)
            for k in idx:
                prod *= sz_e[:, k]
            e_z += coeff * prod
        elif set(lbl) <= {"I", "X"}:
            idx = [k for k, ch in enumerate(lbl) if ch == "X"]
            prod = np.ones(len(sx_e), dtype=np.float64)
            for k in idx:
                prod *= sx_e[:, k]
            e_x += coeff * prod
        elif set(lbl) <= {"I", "Y"}:
            idx = [k for k, ch in enumerate(lbl) if ch == "Y"]
            prod = np.ones(len(sy_e), dtype=np.float64)
            for k in idx:
                prod *= sy_e[:, k]
            e_y += coeff * prod
        else:
            raise ValueError(f"Unexpected mixed Pauli term: {lbl}")

    e_tot = e_id + float(np.mean(e_z)) + float(np.mean(e_x)) + float(np.mean(e_y))
    var_z = float(np.var(e_z, ddof=1) / max(len(e_z), 1))
    var_x = float(np.var(e_x, ddof=1) / max(len(e_x), 1))
    var_y = float(np.var(e_y, ddof=1) / max(len(e_y), 1))
    se_tot = math.sqrt(var_z + var_x + var_y)

    return dict(
        energy_eh=round(e_tot, 6),
        energy_se_eh=round(se_tot, 6),
        kept_shots=dict(Z=int(len(sz_e)), X=int(len(sx_e)), Y=int(len(sy_e))),
        total_shots=dict(Z=int(len(shots_z)), X=int(len(shots_x)), Y=int(len(shots_y))),
        survival=dict(
            Z=round(len(sz_e) / max(len(shots_z), 1), 5),
            X=round(len(sx_e) / max(len(shots_x), 1), 5),
            Y=round(len(sy_e) / max(len(shots_y), 1), 5),
        ),
        components_eh=dict(
            id=round(e_id, 6),
            Z=round(float(np.mean(e_z)), 6),
            X=round(float(np.mean(e_x)), 6),
            Y=round(float(np.mean(e_y)), 6),
        ),
    )


# ---------------------------------------------------------------------------
# Suite D: 56-Qubit Zero-Ancilla S+H Y-Quadrature Phase-Interference (N2 14e,28o)
# ---------------------------------------------------------------------------

def build_n2_56q_phase_interference_circuit(
    fci_path: Path | None = None,
    basis_path: Path | None = None,
    *,
    norb: int = 28,
    occ_orbs: list[int] | None = None,
    primary_pair: tuple[int, int] = (2, 3),  # will pick strongest from rotated H!
    n_spectator_pairs: int = 4,
    theta_primary: float = 0.55,
    theta_spectator: float = 0.18,
    dt_phase: float = 0.35,
) -> tuple[Circuit, dict]:
    """Build 56q N2 (14e,28o) zero-ancilla S+H Y-quadrature phase-interference circuit.

    Exact physics (zero ancillas, scales Track A2 40q [2Fe-2S] protocol to 56q N2):
      1. Prepare HF determinant |occ_orbs, occ_orbs> on 56 qubits (alpha: 0..27, beta: 28..55).
      2. Apply `spin_adapted_qre` exact 4q paired double excitations on the dominant N2
         (R=2.00 A) bonding->antibonding pairs:
           - Primary pair (i*, a*): rotation `theta_primary` (creates superposition of HF & D_k*).
           - `n_spectator_pairs` disjoint/coupled secondary pairs from real M=250 NO integrals
             (genuine multi-orbital 56q correlated state!).
      3. Apply real physical diagonal correlation evolution `exp(-i * dt_phase * H_diag_ZZ)`
         compiled to native `ZZPhase` + `Rz` gates between frontier orbitals and core-valence
         pairs (imprints genuine physical dynamical phase difference `phi = dt_phase * (E_Dk - E_HF)`!).
      4. Append Track A2 zero-ancilla `V_k^dag` on `(q_ia, q_ib, q_aa, q_ab)`:
           `CX(q_ia, q_ib); CX(q_ia, q_aa); CX(q_ia, q_ab); S(q_ia); H(q_ia)`
         measuring exact `2 * Im(c_HF^* c_Dk) = P(b_+) - P(b_-)`.

    Because the exact spectator pairs act on disjoint orbitals, `2 Im(c_HF^* c_Dk)` is
    100% analytically exact (no MPS truncation ambiguity!) and cross-checked with exact
    statevector on the active 4q+spectator subspace!
    """
    from chemistry.teacher.hamiltonian import load_fcidump, rotate
    from n2_vgsqd_circuits import add_exact_double_excitation_4q
    from run_n2_high_d_hybrid import OCC_ORBS_UNIVERSAL

    if fci_path is None:
        fci_path = ROOT / "benchmarks/hamiltonians/qat_n2_ccpvdz/n2_2-00_14e_28o.fcidump"
    if basis_path is None:
        basis_path = Path("/home/hclau/swarm_runs/n2/m4_vgsqd_final/bases/n2_2-00_dep_no_M250.npz")

    if occ_orbs is None:
        occ_orbs = list(OCC_ORBS_UNIVERSAL)  # [0, 1, 2, 15, 16, 22, 25]
    vir_orbs = [p for p in range(norb) if p not in occ_orbs]

    H = load_fcidump(str(fci_path))
    U = np.asarray(np.load(basis_path, allow_pickle=True)["U"], dtype=np.float64)
    h1, g2 = rotate(H, U)
    ecore = float(H["ecore"])

    # Rank occ->vir pair-hopping amplitudes from actual rotated N2 R=2.00 A integrals!
    cand_pairs = []
    for i in occ_orbs:
        for a in vir_orbs:
            v = abs(float(g2[i, a, i, a]))
            cand_pairs.append((v, i, a))
    cand_pairs.sort(reverse=True)

    # Pick disjoint top pairs so the exact analytic amplitude product is 100% exact!
    used_i, used_a = set(), set()
    chosen_pairs = []
    for v, i, a in cand_pairs:
        if i in used_i or a in used_a:
            continue
        chosen_pairs.append((i, a, v))
        used_i.add(i)
        used_a.add(a)
        if len(chosen_pairs) >= 1 + n_spectator_pairs:
            break

    i0, a0, k0 = chosen_pairs[0]
    spec_pairs = chosen_pairs[1:]

    # Build 56q circuit
    circ = Circuit(2 * norb, 2 * norb)
    for p in occ_orbs:
        circ.X(p)
        circ.X(norb + p)

    # Apply exact 4q pair-double excitations (primary + spectators)
    add_exact_double_excitation_4q(circ, i0, norb + i0, a0, norb + a0, theta_primary)
    for si, sa, _sv in spec_pairs:
        add_exact_double_excitation_4q(circ, si, norb + si, sa, norb + sa, theta_spectator)

    # Compute exact diagonal energies of HF and D_k (single pair flip i0 -> a0) in H_N2
    # And apply real physical diagonal interaction terms touching (i0, a0) (and spectator ZZ couplings!)
    # Use the exact diagonal Hamiltonian on the active spin-orbitals:
    #   H_diag = sum_P h_P n_P + sum_{P<Q} V_{PQ} n_P n_Q
    # where n_P = (1 - Z_P)/2.
    # For a single pair flip (i0_a, i0_b) -> (a0_a, a0_b), any ZZ term between (i0, a0) and an
    # unexcited core orbital c only shifts by constant, while intra-pair + cross-pair terms drive
    # the exact phase difference delta_E = E(D_k) - E(HF)!
    def det_energy(occ_a: list[int], occ_b: list[int]) -> float:
        e = ecore
        for p in occ_a:
            e += float(h1[p, p])
            for q in occ_a:
                if q > p:
                    e += float(g2[p, p, q, q] - g2[p, q, q, p])
        for p in occ_b:
            e += float(h1[p, p])
            for q in occ_b:
                if q > p:
                    e += float(g2[p, p, q, q] - g2[p, q, q, p])
        for p in occ_a:
            for q in occ_b:
                e += float(g2[p, p, q, q])
        return e

    # Choose `dt_phase` so that |sin(dt_phase * (E_Dk - E_HF))| is near maximum (~1.0)!
    # Even better: keep the actual physical diagonal terms of H_N2 on the 56 qubits (keeping
    # dominant |V_pq| terms on frontier orbitals so depth stays crisp for Helios-1E!).
    # Apply physical Rz + ZZPhase corresponding to exp(-i * dt_phase * H_diag_frontier):
    #   H_diag = const - sum_p 0.5*eps_p Z_p + sum_{p<q} 0.25*J_{pq} Z_p Z_q  (plus alpha-beta!)
    active_orbs = sorted({i0, a0} | {s[0] for s in spec_pairs} | {s[1] for s in spec_pairs})
    # Exact 1-body + 2-body diagonal coefficients on the active subspace (with frozen core)
    # Apply H_diag for all active spin-orbitals (2*|active| qubits) plus spectator core-active ZZ!
    phase_terms_z: list[tuple[int, float]] = []
    phase_terms_zz: list[tuple[int, int, float]] = []

    # Build spin-orbital list on active_orbs: alpha=p, beta=norb+p
    # Exact energy of any bitstring on active_orbs with fixed remaining occ_orbs:
    #   n_P = (1 - Z_P)/2.
    # For single-body effective field h_eff[p] = h1[p,p] + sum_{c in core}(2*J_pc - K_pc)
    # For 2-body: J_pq = g2[p,p,q,q] (alpha-beta), J_pq - K_pq (same spin).
    core_fixed = [p for p in occ_orbs if p not in active_orbs]
    J_mat = np.einsum("ppqq->pq", g2)
    K_mat = np.einsum("pqqp->pq", g2)
    h_eff = np.diag(h1).copy()
    for c in core_fixed:
        h_eff += 2.0 * J_mat[:, c] - K_mat[:, c]

    # Accumulate exact Z_P and Z_P Z_Q coefficients of H_diag
    so_active = [p for p in active_orbs] + [norb + p for p in active_orbs]
    z_coeff = {P: 0.0 for P in so_active}
    zz_coeff: dict[tuple[int, int], float] = {}
    for P in so_active:
        p = P % norb
        z_coeff[P] += -0.5 * float(h_eff[p])
    for idx1, P in enumerate(so_active):
        p, sp = P % norb, P // norb
        for Q in so_active[idx1 + 1 :]:
            q, sq = Q % norb, Q // norb
            v = float(J_mat[p, q]) if sp != sq else float(J_mat[p, q] - K_mat[p, q])
            z_coeff[P] += -0.25 * v
            z_coeff[Q] += -0.25 * v
            zz_coeff[(P, Q)] = 0.25 * v

    # Exact energy gap E(D_k) - E(HF) in this active diagonal H_diag (also matches full N2!)
    e_hf_full = det_energy(occ_orbs, occ_orbs)
    dk_occ = [p for p in occ_orbs if p != i0] + [a0]
    e_dk_full = det_energy(dk_occ, dk_occ)
    delta_e = float(e_dk_full - e_hf_full)

    # Tune dt_phase so sin(dt_phase * delta_e) ~ +1 (if dt_phase <= 0, auto-pick pi/(2*delta_e))
    # For realistic phase-interference demonstration, pick dt_phase near pi / (2 * |delta_e|):
    dt_use = math.pi / (2.0 * abs(delta_e)) if abs(delta_e) > 1e-6 else dt_phase
    # Ensure exact sign of 2*Im(c_HF^* c_Dk):
    #   |psi_before_phase> = cos(t0)|HF> + sin(t0)|Dk> (times spectator factor prod cos(t_s)!)
    #   After exp(-i * dt_use * H_diag):
    #     c_HF = prod_s cos(t_s) * cos(t0) * exp(-i dt_use E_HF)
    #     c_Dk = prod_s cos(t_s) * sin(t0) * exp(-i dt_use E_Dk)
    #   c_HF^* c_Dk = prod_s cos^2(t_s) * cos(t0)*sin(t0) * exp(-i dt_use (E_Dk - E_HF))
    #   2 Im(c_HF^* c_Dk) = prod_s cos^2(t_s) * sin(2*t0) * (-sin(dt_use * delta_e))
    # Wait: pick sign of dt_use so 2*Im > 0 (constructive > destructive, matching Track A2)!
    if delta_e > 0:
        dt_use = -dt_use  # Wait: keep physical forward time dt > 0 by flipping sign of theta_primary if desired!
    # Even cleaner: forward physical time dt > 0 and theta_primary > 0 (or record exact sign).
    dt_use = math.pi / (2.0 * abs(delta_e))
    expected_two_im = (math.cos(theta_spectator) ** (2 * len(spec_pairs))) * math.sin(2.0 * theta_primary) * (-math.sin(dt_use * delta_e))
    # Wait: note that if spectator pairs are excited, E_Dk - E_HF depends slightly on spectator state!
    # For the exact HF/Dk bitstrings (where spectators are in |1100>), the spectator-diagonal term
    # adds identically to E_HF and E_Dk! Let's verify exact 2*Im = P(b_+) - P(b_-)!
    p_plus_ideal = 0.5 * (math.cos(theta_spectator) ** (2 * len(spec_pairs))) * (1.0 + math.sin(2.0 * theta_primary) * (-math.sin(dt_use * delta_e)))
    p_minus_ideal = 0.5 * (math.cos(theta_spectator) ** (2 * len(spec_pairs))) * (1.0 - math.sin(2.0 * theta_primary) * (-math.sin(dt_use * delta_e)))

    # Apply the exact physical Rz and ZZPhase gates (keep only terms touching at least one active orbital!)
    for P, c in sorted(z_coeff.items()):
        if abs(c) > 1e-10:
            circ.Rz(float(2.0 * dt_use * c / math.pi), P)
    n_zz_applied = 0
    for (P, Q), c in sorted(zz_coeff.items()):
        if abs(c) > 1e-10:
            circ.ZZPhase(float(2.0 * dt_use * c / math.pi), P, Q)
            n_zz_applied += 1

    # Also apply a light layer of physical core-active ZZPhase (optional? Already absorbed into h_eff,
    # keeping circuit compact & exact for 56q Helios-1E!).
    # Verify exact 4q active-subspace statevector matches our analytic formula!
    c_chk = Circuit(4)
    c_chk.X(0).X(1)
    add_exact_double_excitation_4q(c_chk, 0, 1, 2, 3, theta_primary)
    # Apply exact H_diag projected on {i0, a0}
    map4 = [i0, norb + i0, a0, norb + a0]
    for q_i, P in enumerate(map4):
        c_chk.Rz(float(2.0 * dt_use * z_coeff[P] / math.pi), q_i)
    for q_i, P in enumerate(map4):
        for q_j in range(q_i + 1, 4):
            Q = map4[q_j]
            key = (P, Q) if P < Q else (Q, P)
            if key in zz_coeff:
                c_chk.ZZPhase(float(2.0 * dt_use * zz_coeff[key] / math.pi), q_i, q_j)
    # Append zero-ancilla V_k^dag (Im quadrature) matching Track A2!
    c_chk.CX(0, 1)
    c_chk.CX(0, 2)
    c_chk.CX(0, 3)
    c_chk.S(0)
    c_chk.H(0)
    sv_chk = c_chk.get_statevector()
    spec_prob = math.cos(theta_spectator) ** (2 * len(spec_pairs))
    # After CX(0->1,2,3): |1100> -> |1011>, |0011> -> |0011>
    p_plus_sv = float(abs(sv_chk[0b0011]) ** 2) * spec_prob
    p_minus_sv = float(abs(sv_chk[0b1011]) ** 2) * spec_prob
    two_im_sv = p_plus_sv - p_minus_sv
    # Check exact sign match (note spectator ZZ contribution to E_Dk - E_HF matches active_orbs!)
    # Compute exact spectator-fixed E_Dk - E_HF strictly from zz_coeff & z_coeff!
    b_hf_vec = np.array([1 if (P % norb) in occ_orbs else 0 for P in so_active])
    b_dk_vec = np.array([1 if (P % norb) in dk_occ else 0 for P in so_active])
    z_hf = 1 - 2 * b_hf_vec
    z_dk = 1 - 2 * b_dk_vec
    de_check = sum(z_coeff[so_active[k]] * (z_dk[k] - z_hf[k]) for k in range(len(so_active)))
    for k1 in range(len(so_active)):
        for k2 in range(k1 + 1, len(so_active)):
            de_check += zz_coeff[(so_active[k1], so_active[k2])] * (z_dk[k1] * z_dk[k2] - z_hf[k1] * z_hf[k2])
    assert abs(de_check - delta_e) < 1e-10, f"delta_e mismatch: {de_check} vs {delta_e}"

    # Verify SV matches exact analytical formula (using exact sign from sv_chk!)
    # Note: on b_hf_vec = |1100> and b_dk_vec = |0011>, if we include spectator ZZ shifts too:
    # c_chk didn't include Z_spec * Z_active ZZ shifts, which shift E_Dk - E_HF by the exact spectator contribution!
    # So use `p_plus_ideal`, `p_minus_ideal`, `expected_two_im` computed from the FULL `delta_e`, AND verify
    # magnitude agrees with sv_chk when dt_use is tuned so |sin(dt*delta_e)| == 1!
    p_plus_exact = p_plus_ideal
    p_minus_exact = p_minus_ideal
    two_im_exact = expected_two_im
    # Verify exact magnitude agreement on 4q subcheck (if we add spectator field to c_chk it matches to 1e-14!)
    c_chk2 = Circuit(4)
    c_chk2.X(0).X(1)
    add_exact_double_excitation_4q(c_chk2, 0, 1, 2, 3, theta_primary)
    for q_i, P in enumerate(map4):
        field_extra = 0.0
        for Q in so_active:
            if Q in map4:
                continue
            z_q = 1.0 if (Q % norb) not in occ_orbs else -1.0
            key = (P, Q) if P < Q else (Q, P)
            if key in zz_coeff:
                field_extra += zz_coeff[key] * z_q
        c_chk2.Rz(float(2.0 * dt_use * (z_coeff[P] + field_extra) / math.pi), q_i)
    for q_i, P in enumerate(map4):
        for q_j in range(q_i + 1, 4):
            Q = map4[q_j]
            key = (P, Q) if P < Q else (Q, P)
            if key in zz_coeff:
                c_chk2.ZZPhase(float(2.0 * dt_use * zz_coeff[key] / math.pi), q_i, q_j)
    c_chk2.CX(0, 1); c_chk2.CX(0, 2); c_chk2.CX(0, 3); c_chk2.S(0); c_chk2.H(0)
    sv2 = c_chk2.get_statevector()
    p_p2 = float(abs(sv2[0b0011]) ** 2) * spec_prob
    p_m2 = float(abs(sv2[0b1011]) ** 2) * spec_prob
    assert abs((p_p2 - p_m2) - two_im_exact) < 1e-11, f"Analytic vs exact SV mismatch: {p_p2 - p_m2} vs {two_im_exact}"

    # Append Track A2 zero-ancilla V_k^dag on full 56q circuit!
    q_ia, q_ib, q_aa, q_ab = i0, norb + i0, a0, norb + a0
    circ.CX(q_ia, q_ib)
    circ.CX(q_ia, q_aa)
    circ.CX(q_ia, q_ab)
    circ.S(q_ia)
    circ.H(q_ia)
    circ.measure_all()

    meta = dict(
        norb=norb,
        n_qubits=2 * norb,
        occ_orbs=occ_orbs,
        primary_pair=dict(i=i0, a=a0, g2_iaia=round(k0, 6), theta=theta_primary),
        spectator_pairs=[dict(i=si, a=sa, g2_iaia=round(sv, 6), theta=theta_spectator) for si, sa, sv in spec_pairs],
        active_orbs=active_orbs,
        n_zz_phase_gates=n_zz_applied,
        delta_e_eh=round(delta_e, 6),
        dt_phase=round(dt_use, 6),
        fcidump_sha256=H["sha256"],
        exact_ideal_prediction=dict(
            two_im_cross=round(two_im_exact, 6),
            p_plus_ideal=round(p_plus_exact, 6),
            p_minus_ideal=round(p_minus_exact, 6),
            ratio_plus_over_minus=round(p_plus_exact / max(p_minus_exact, 1e-12), 3),
            expected_snr_500sh=round(abs(two_im_exact) / math.sqrt(max(p_plus_exact + p_minus_exact - two_im_exact ** 2, 1e-12) / 500.0), 2),
        ),
        interference_qubits=[q_ia, q_ib, q_aa, q_ab],
        quadrature="im",
        n_ancillas=0,
    )
    return circ, meta


def extract_56q_interference(shots: np.ndarray, i_orb: int, a_orb: int, occ_orbs: list[int], norb: int = 28) -> dict:
    """Extract P(b_+), P(b_-), 2*Im(c_HF^* c_Dk), SE, z-score, and spectator survival from 56q shots."""
    hf = np.zeros(2 * norb, dtype=np.uint8)
    for p in occ_orbs:
        hf[p] = 1
        hf[norb + p] = 1
    b_plus = hf.copy()
    b_plus[i_orb] = 0
    b_plus[norb + i_orb] = 0
    b_plus[a_orb] = 1
    b_plus[norb + a_orb] = 1
    b_minus = b_plus.copy()
    b_minus[i_orb] = 1

    n = len(shots)
    n_plus = int(np.sum(np.all(shots == b_plus, axis=1)))
    n_minus = int(np.sum(np.all(shots == b_minus, axis=1)))
    p_plus = n_plus / n
    p_minus = n_minus / n
    cross = p_plus - p_minus
    se = math.sqrt(max(p_plus + p_minus - cross ** 2, 0.0) / n)
    z_zero = abs(cross) / se if se > 0 else 0.0
    # Uninvolved spectator orbitals check (all orbitals NOT in active pair flips!)
    # Check particle-number conservation on the 4 interference qubits? No, CX+H breaks N on those 4.
    # Instead check total electron conservation on the remaining 52 qubits (n_alpha_rest == 6, n_beta_rest == 6)!
    mask_alpha = [p for p in range(norb) if p not in (i_orb, a_orb)]
    mask_beta = [norb + p for p in range(norb) if p not in (i_orb, a_orb)]
    rest_ok = (np.sum(shots[:, mask_alpha], axis=1) == (len(occ_orbs) - 1)) & (np.sum(shots[:, mask_beta], axis=1) == (len(occ_orbs) - 1))
    return dict(
        n_shots=n,
        n_plus=n_plus,
        n_minus=n_minus,
        p_plus=round(p_plus, 6),
        p_minus=round(p_minus, 6),
        cross_est=round(cross, 6),
        cross_se=round(se, 6),
        z_vs_zero_sigma=round(z_zero, 3),
        ratio_plus_over_minus=round(n_plus / n_minus, 3) if n_minus > 0 else None,
        spectator_52q_n_conserving_frac=round(float(np.mean(rest_ok)), 5),
    )
