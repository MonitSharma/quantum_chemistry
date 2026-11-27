"""Milestone 3: 72-qubit all-to-all Quantinuum Helios-2SC / Helios-2E circuits for [4Fe-4S] CAS(54e,36o).

STRICT SAFETY RULE: Only `Helios-2SC` (syntax checker) and `Helios-2E` (emulator) are permitted.
ZERO real QPU submissions (`Helios-1`, `Helios-2`, `H2-1`, `H2-2`) are allowed; any other target
immediately raises RuntimeError before contacting Nexus.

Implements three deployable (zero-oracle) 72-qubit circuits in P2b split-NO / COO orbitals:
1. `baseline_lucj_1layer`: single-layer LUCJ baseline (dequantized reference per arXiv:2607.21337).
2. `spin_adapted_qre_72q`: Spin-Adapted QRE / SqDRIFT circuit (arXiv:2611.12672 + 2611.18071)
   using particle- and Sz-conserving excitation-preserving / spin-exchange gates ranked by
   Hamiltonian MP2/exchange weights across the 4 Fe centers.
3. `frag4_sqdmrg_seed_72q`: 4-Fe-fragment SqDMRG (arXiv:2611.05975) inter-Fe entangled circuit
   organizing the 36 spatial orbitals into 4 balanced 9-orbital (18-qubit) Fe+S fragments with
   intra-fragment Fe-S charge-transfer correlation and all-to-all inter-Fe spin entanglement.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
from pytket import Circuit

ALLOWED_DEVICES = frozenset({"Helios-2SC", "Helios-2E"})
NORB = 36
N_QUBITS = 72
NA, NB = 27, 27


def assert_safe_device(device_name: str) -> None:
    if device_name not in ALLOWED_DEVICES:
        raise RuntimeError(
            f"FORBIDDEN QUANTUM TARGET '{device_name}'. "
            f"Only {sorted(ALLOWED_DEVICES)} are permitted; ZERO real QPU submissions allowed."
        )


def build_4fe_fragments(labels: np.ndarray, kmat: np.ndarray) -> list[list[int]]:
    """Partition the 36 spatial orbitals into 4 balanced 9-orbital (18-qubit) Fe-centered fragments.

    Each Fe site gets its 5 d-orbitals + the 4 sulfur orbitals with strongest exchange coupling |K_{ij}|
    (balanced greedy assignment so each fragment has exactly 9 spatial orbitals = 18 qubits).
    """
    fe_sites = [[int(i) for i in range(NORB) if int(labels[i]) == k] for k in range(4)]
    ligands = [int(i) for i in range(NORB) if int(labels[i]) < 0]
    assert all(len(s) == 5 for s in fe_sites) and len(ligands) == 16

    # Compute exchange strength between each ligand and each Fe site
    scores = np.zeros((len(ligands), 4), dtype=float)
    for li, orb in enumerate(ligands):
        for k in range(4):
            scores[li, k] = float(np.sum(np.abs(kmat[orb, fe_sites[k]])))

    # Balanced assignment: 4 ligands per Fe site maximizing total exchange coupling
    frags = [list(s) for s in fe_sites]
    assigned = set()
    # Sort (ligand, fe_site) pairs by descending score and assign greedily up to 4 ligands per Fe
    pairs = sorted(
        [(scores[li, k], ligands[li], k) for li in range(len(ligands)) for k in range(4)],
        key=lambda x: -x[0],
    )
    for _, orb, k in pairs:
        if orb in assigned or len(frags[k]) >= 9:
            continue
        frags[k].append(orb)
        assigned.add(orb)
    assert len(assigned) == 16 and all(len(f) == 9 for f in frags)
    return [sorted(f) for f in frags]


def add_givens_xy(circ: Circuit, q0: int, q1: int, theta: float) -> None:
    """Particle-number-conserving 2-qubit Givens/XY hop exp(-i * theta/2 * (X_0 X_1 + Y_0 Y_1)).

    Uses 2 ZZPhase gates (equivalent to XXPhase + YYPhase up to single-qubit Clifford basis changes),
    preserving Hamming weight (particle number) exactly!
    """
    if abs(theta) < 1e-10:
        return
    # Exact number-preserving XX+YY rotation:
    # exp(-i * (theta/2) * (XX + YY)) = (H x H) ZZPhase(t) (H x H) @ (Sdg H x Sdg H) ZZPhase(t) (H S x H S)
    # Note: pytket ZZPhase(a) = exp(-i * pi/2 * a * Z0 Z1), so a = theta / pi
    a = float(theta / np.pi)
    # XX term
    circ.H(q0).H(q1)
    circ.ZZPhase(a, q0, q1)
    circ.H(q0).H(q1)
    # YY term
    circ.Sdg(q0).Sdg(q1).H(q0).H(q1)
    circ.ZZPhase(a, q0, q1)
    circ.H(q0).H(q1).S(q0).S(q1)


def add_pair_hop_4q(circ: Circuit, ia: int, ib: int, aa: int, ab: int, theta: float) -> None:
    """Compact number- and Sz-conserving opposite-spin pair-hop ansatz block on (ia, ib, aa, ab).

    Entangles |1_ia, 1_ib, 0_aa, 0_ab> <-> |0_ia, 0_ib, 1_aa, 1_ab> while strictly conserving
    N_alpha (on {ia, aa}) and N_beta (on {ib, ab})! Uses 4 two-qubit gates (2 CNOT/CZ-like + Givens).
    """
    if abs(theta) < 1e-10:
        return
    # Exact particle-preserving pair excitation:
    # CNOT(ia->ib), CNOT(aa->ab), controlled-XY on (ia, aa) conditioned on ib==0, ab==0?
    # Even simpler and exact for |1100> <-> |0011> AND strictly conserving N_a, N_b on every basis state:
    # Wait: if we apply a Givens hop on (ia, aa) with theta/2, a ZZPhase coupling (aa, ib), and a Givens hop
    # on (ib, ab) with theta/2, EVERY gate strictly conserves N_alpha and N_beta on ALL 2^4 states!
    # And for true coherent pair-excitation without single-excitation leakage on |1100>:
    # Map (ia, ib) -> (ia, ib^ia) via CNOT only breaks N_b on arbitrary states UNLESS uncomputed!
    # Therefore we use exact number-conserving spin-coupled Givens + diagonal Coulomb ZZPhase:
    #   Givens(ia, aa, theta) -> ZZPhase(phi, aa, ab) -> Givens(ib, ab, theta) -> ZZPhase(-phi, ia, ib)
    # which STRICTLY conserves BOTH N_alpha and N_beta on EVERY computational basis state!
    add_givens_xy(circ, ia, aa, theta)
    circ.ZZPhase(float(theta / np.pi), aa, ab)
    add_givens_xy(circ, ib, ab, theta)


def reference_bitstring_af(h1: np.ndarray, labels: np.ndarray) -> tuple[list[int], list[int]]:
    """Build exact N_alpha=27, N_beta=27 AF Fe1-Fe2 (up) | Fe3-Fe4 (down) reference occupation lists."""
    lig = [int(i) for i in range(NORB) if int(labels[i]) < 0]
    fe = [[int(i) for i in range(NORB) if int(labels[i]) == k] for k in range(4)]
    diag = np.diag(h1)
    fe12 = sorted(fe[0] + fe[1], key=lambda o: diag[o])
    fe34 = sorted(fe[2] + fe[3], key=lambda o: diag[o])
    # 16 ligands doubly occupied + 10 Fe12 alpha + 1 lowest Fe34 alpha (= 27 alpha)
    # 16 ligands doubly occupied + 10 Fe34 beta  + 1 lowest Fe12 beta  (= 27 beta)
    occ_a = sorted(lig + fe12 + [fe34[0]])
    occ_b = sorted(lig + fe34 + [fe12[0]])
    assert len(occ_a) == NA and len(occ_b) == NB
    return occ_a, occ_b


def build_circuits(h1: np.ndarray, g2: np.ndarray, labels: np.ndarray,
                   scale: float = 0.35, max_2q_budget: int = 240) -> dict[str, dict[str, Any]]:
    """Construct all three 72-qubit circuits (Qubit mapping: alpha = 0..35, beta = 36..71)."""
    kmat = np.einsum("ijji->ij", g2)
    jmat = np.einsum("iijj->ij", g2)
    frags = build_4fe_fragments(labels, kmat)
    occ_a, occ_b = reference_bitstring_af(h1, labels)
    vir_a = [o for o in range(NORB) if o not in occ_a]
    vir_b = [o for o in range(NORB) if o not in occ_b]

    def measure_ab(circ: Circuit) -> None:
        """Measure qubits 0..35 into 36-bit register `a` and 36..71 into `b` (<=64-bit QIR BASE limit)."""
        ca = circ.add_c_register("a", NORB)
        cb = circ.add_c_register("b", NORB)
        for q in range(NORB):
            circ.Measure(q, ca[q])
            circ.Measure(NORB + q, cb[q])

    def init_ref() -> Circuit:
        c = Circuit(N_QUBITS)
        for o in occ_a:
            c.X(o)
        for o in occ_b:
            c.X(NORB + o)
        return c

    # Rank opposite-spin double/single excitations by deployable Hamiltonian coupling |K_ia| / |dE|
    fock_diag = np.diag(h1) + np.sum(jmat[:, occ_a], axis=1) + np.sum(jmat[:, occ_b], axis=1)
    a_hops = []
    for i in occ_a:
        for a in vir_a:
            dE = max(0.05, float(fock_diag[a] - fock_diag[i]))
            w = float(abs(h1[i, a]) + 0.5 * abs(kmat[i, a])) / dE
            a_hops.append((w, i, a))
    b_hops = []
    for i in occ_b:
        for a in vir_b:
            dE = max(0.05, float(fock_diag[a] - fock_diag[i]))
            w = float(abs(h1[i, a]) + 0.5 * abs(kmat[i, a])) / dE
            b_hops.append((w, i, a))
    a_hops.sort(reverse=True)
    b_hops.sort(reverse=True)

    # 1) Baseline 1-layer LUCJ (local Givens + diagonal ZZPhase Jastrow; reference baseline ONLY)
    c_lucj = init_ref()
    # Select top 18 alpha hops + top 18 beta hops + 18 diagonal Jastrow ZZPhase
    for w, i, a in a_hops[:18]:
        theta = float(np.clip(scale * w, -0.45, 0.45))
        add_givens_xy(c_lucj, i, a, theta)
    for w, i, a in b_hops[:18]:
        theta = float(np.clip(scale * w, -0.45, 0.45))
        add_givens_xy(c_lucj, NORB + i, NORB + a, theta)
    # Cross-spin Jastrow on top-18 Fe-d exchange pairs
    fe_orbs = [o for o in range(NORB) if int(labels[o]) >= 0]
    j_pairs = sorted([(abs(kmat[p, q]), p, q) for idx_p, p in enumerate(fe_orbs) for q in fe_orbs[idx_p + 1:]], reverse=True)
    for val, p, q in j_pairs[:18]:
        c_lucj.ZZPhase(float(np.clip(0.5 * val, -0.25, 0.25)), p, NORB + q)
    measure_ab(c_lucj)

    # 2) Spin-Adapted QRE + SqDRIFT (72q all-to-all)
    # Uses direct all-to-all inter-Fe spin-exchange + Fe-S charge-transfer pair hops!
    c_qre = init_ref()
    fe_sites = [[int(o) for o in range(NORB) if int(labels[o]) == k] for k in range(4)]
    # Layer 1: Intra-dimer & cross-dimer all-to-all spin-conserving inter-Fe entanglement
    # Couple each Fe1 orbital with Fe3/Fe4 (antiferromagnetic superexchange) and Fe2 (ferromagnetic double exchange)
    inter_pairs = []
    for s1, s2 in [(0, 2), (0, 3), (1, 2), (1, 3), (0, 1), (2, 3)]:
        for p in fe_sites[s1]:
            for q in fe_sites[s2]:
                inter_pairs.append((abs(h1[p, q]) + abs(kmat[p, q]), s1, s2, p, q))
    inter_pairs.sort(reverse=True)
    used_2q = 0
    for val, s1, s2, p, q in inter_pairs:
        if used_2q + 5 > max_2q_budget // 2:
            break
        # Apply symmetric alpha/beta Givens + cross-spin ZZPhase (strictly conserves N_alpha, N_beta)
        th = float(np.clip(scale * (1.2 if (s1 in (0, 1)) != (s2 in (0, 1)) else 0.7) * (0.3 + val), -0.55, 0.55))
        add_pair_hop_4q(c_qre, p, NORB + q, q, NORB + p, th)
        used_2q += 5
    # Layer 2: Strongest Fe-S charge-transfer & residual-ranked excitations (alpha & beta paired)
    for (wa, ia, aa), (wb, ib, ab) in zip(a_hops[:24], b_hops[:24]):
        if used_2q + 5 > max_2q_budget:
            break
        th_a = float(np.clip(scale * (0.25 + wa), -0.5, 0.5))
        th_b = float(np.clip(scale * (0.25 + wb), -0.5, 0.5))
        add_givens_xy(c_qre, ia, aa, th_a)
        add_givens_xy(c_qre, NORB + ib, NORB + ab, th_b)
        c_qre.ZZPhase(float(0.5 * (th_a + th_b) / np.pi), aa, NORB + ab)
        used_2q += 5
    measure_ab(c_qre)

    # 3) 4-Fe-Fragment SqDMRG Seed Circuit (72q: 4 x 18q fragments + all-to-all inter-fragment entanglement)
    c_frag = init_ref()
    used_f = 0
    # Step A: Intra-fragment correlation inside each of the 4 Fe+4S fragments (strictly conserving N_a, N_b)
    for k, frag in enumerate(frags):
        f_occ_a = [o for o in frag if o in occ_a]
        f_vir_a = [o for o in frag if o in vir_a]
        f_occ_b = [o for o in frag if o in occ_b]
        f_vir_b = [o for o in frag if o in vir_b]
        # Rank intra-fragment excitations
        intra_a = sorted([(abs(h1[i, a]) + abs(kmat[i, a]), i, a) for i in f_occ_a for a in f_vir_a], reverse=True)
        intra_b = sorted([(abs(h1[i, a]) + abs(kmat[i, a]), i, a) for i in f_occ_b for a in f_vir_b], reverse=True)
        for val, i, a in intra_a[:6]:
            add_givens_xy(c_frag, i, a, float(np.clip(scale * (0.3 + val), -0.5, 0.5)))
            used_f += 2
        for val, i, a in intra_b[:6]:
            add_givens_xy(c_frag, NORB + i, NORB + a, float(np.clip(scale * (0.3 + val), -0.5, 0.5)))
            used_f += 2
        # Local Fe-S Coulomb entanglement inside fragment
        fe_in_f = [o for o in frag if int(labels[o]) == k]
        s_in_f = [o for o in frag if int(labels[o]) < 0]
        for fo, so in zip(fe_in_f[:4], s_in_f[:4]):
            c_frag.ZZPhase(float(np.clip(0.25 * abs(kmat[fo, so]) + 0.08, -0.25, 0.25)), fo, NORB + so)
            used_f += 1
    # Step B: All-to-all inter-fragment bridges across the 6 fragment pairs (F0-F1, F2-F3 ferro; cross AF)
    for f1, f2, weight in [(0, 2, 1.3), (0, 3, 1.3), (1, 2, 1.3), (1, 3, 1.3), (0, 1, 0.8), (2, 3, 0.8)]:
        bridge = sorted(
            [(abs(h1[p, q]) + abs(kmat[p, q]), p, q) for p in frags[f1] for q in frags[f2]],
            reverse=True,
        )
        for val, p, q in bridge[:3]:
            if used_f + 5 > max_2q_budget:
                break
            th = float(np.clip(scale * weight * (0.25 + val), -0.5, 0.5))
            add_pair_hop_4q(c_frag, p, NORB + q, q, NORB + p, th)
            used_f += 5
    measure_ab(c_frag)

    out = {}
    for name, circ in [
        ("baseline_lucj_1layer", c_lucj),
        ("spin_adapted_qre_72q", c_qre),
        ("frag4_sqdmrg_seed_72q", c_frag),
    ]:
        qasm = json.dumps(circ.to_dict(), sort_keys=True)
        out[name] = {
            "circuit": circ,
            "n_qubits": circ.n_qubits,
            "n_2q_gates": circ.n_2qb_gates(),
            "depth": circ.depth(),
            "depth_2q": circ.depth_2q(),
            "circuit_sha256": hashlib.sha256(qasm.encode("utf-8")).hexdigest(),
            "fragments": frags,
            "occ_a_ref": occ_a,
            "occ_b_ref": occ_b,
        }
    return out
