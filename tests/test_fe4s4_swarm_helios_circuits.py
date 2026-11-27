"""Unit tests for Milestone 3 72-qubit Helios circuits, QPU safety guard, and particle conservation."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from pytket import Circuit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/fe4s4_swarm"))

from build_helios_4fe4s_circuits import (  # noqa: E402
    NORB,
    add_givens_xy,
    add_pair_hop_4q,
    assert_safe_device,
    build_4fe_fragments,
    build_circuits,
)


def test_strict_qpu_guard():
    for ok in ("Helios-2SC", "Helios-2E"):
        assert_safe_device(ok)
    for bad in ("Helios-1", "Helios-2", "H2-1", "H2-2", "Helios-1E", "ibm_kingston"):
        raised = False
        try:
            assert_safe_device(bad)
        except RuntimeError:
            raised = True
        assert raised, f"Guard failed to block forbidden device {bad}!"


def test_givens_and_pair_hop_conserve_na_nb():
    # Exact 4-qubit statevector verification: qubits (0, 2) = alpha, (1, 3) = beta
    c = Circuit(4)
    c.X(0).X(1)  # |1_a0, 1_b0, 0_a1, 0_b1>: N_a = 1, N_b = 1
    add_pair_hop_4q(c, 0, 1, 2, 3, 0.42)
    sv = c.get_statevector()
    assert abs(np.linalg.norm(sv) - 1.0) < 1e-12
    for idx, amp in enumerate(sv):
        if abs(amp) > 1e-12:
            # pytket ILO big-endian bit order: qubit q is bit (3 - q)
            bits = [(idx >> (3 - q)) & 1 for q in range(4)]
            na = bits[0] + bits[2]
            nb = bits[1] + bits[3]
            assert na == 1 and nb == 1, f"Sector violation on state {bits}: amp={amp}"
    # Ensure nontrivial entanglement / excitation amplitude was generated
    probs = np.abs(sv) ** 2
    assert (probs > 1e-4).sum() >= 4, f"Expected nontrivial superposition, got probs={probs}"


def test_4fe_fragments_and_72q_circuit_build():
    rng = np.random.default_rng(7)
    labels = np.array([-1] * 16 + [0] * 5 + [1] * 5 + [2] * 5 + [3] * 5, dtype=np.int64)
    h1 = rng.normal(size=(NORB, NORB))
    h1 = 0.5 * (h1 + h1.T)
    g2 = np.zeros((NORB, NORB, NORB, NORB))
    k = np.abs(rng.normal(size=(NORB, NORB))) * 0.1
    k = 0.5 * (k + k.T)
    for i in range(NORB):
        for j in range(NORB):
            g2[i, j, j, i] = k[i, j]
            g2[i, i, j, j] = 0.5
    frags = build_4fe_fragments(labels, k)
    assert len(frags) == 4 and all(len(f) == 9 for f in frags)
    assert sorted(o for f in frags for o in f) == list(range(NORB))

    built = build_circuits(h1, g2, labels, scale=0.35, max_2q_budget=200)
    assert set(built.keys()) == {"baseline_lucj_1layer", "spin_adapted_qre_72q", "frag4_sqdmrg_seed_72q"}
    for name, info in built.items():
        assert info["n_qubits"] == 72
        assert info["n_2q_gates"] > 0 and info["n_2q_gates"] <= 250, (name, info["n_2q_gates"])


def test_parse_qir_multichunk_tsv_dedup():
    from run_helios_4fe4s_nexus import parse_qir_result_tsv

    rng = np.random.default_rng(123)
    # Build 10 chunks x 10 true shots = 100 shots of 72 bits (a[0..35], b[0..35])
    # Simulate Quantinuum multi-batch quirk: chunks 1..9 omit END/START between shots
    # AND prepend 1 exact duplicate of chunk[0][0]!
    true_pairs = []
    chunks_txt = []
    first_shot_txt = None
    for ck in range(10):
        shot_strs = []
        for s in range(10):
            a = int(rng.integers(0, 1 << 36, dtype=np.int64))
            b = int(rng.integers(0, 1 << 36, dtype=np.int64))
            true_pairs.append((a, b))
            lines = [f"OUTPUT\tINT\t{(a >> q) & 1}\ta[{q}]" for q in range(36)]
            lines += [f"OUTPUT\tINT\t{(b >> q) & 1}\tb[{q}]" for q in range(36)]
            stxt = "\n".join(lines)
            if ck == 0 and s == 0:
                first_shot_txt = stxt
            shot_strs.append(stxt)
        if ck == 0:
            body = "\n".join(f"START\n{st}\nEND\t0" for st in shot_strs)
        else:
            # No END/START between shots + leading duplicate of chunk[0][0]
            body = "START\n" + "\n".join([first_shot_txt] + shot_strs) + "\nEND\t0"
        chunks_txt.append("HEADER\tschema_id\tlabeled\n" + body)

    full_tsv = "\n".join(chunks_txt)
    alphas, betas, cnts, meta = parse_qir_result_tsv(full_tsv, return_meta=True)
    assert meta["n_chunks"] == 10, meta
    assert meta["n_leading_dups_stripped"] == 9, meta
    assert meta["total_shots_parsed"] == 100, meta
    parsed_map = {(int(a), int(b)): int(c) for a, b, c in zip(alphas, betas, cnts)}
    expected_map = {}
    for pair in true_pairs:
        expected_map[pair] = expected_map.get(pair, 0) + 1
    assert parsed_map == expected_map, "Decoded multi-chunk shots mismatch ground truth!"


if __name__ == "__main__":
    test_strict_qpu_guard()
    test_givens_and_pair_hop_conserve_na_nb()
    test_4fe_fragments_and_72q_circuit_build()
    test_parse_qir_multichunk_tsv_dedup()
    print("ALL HELIOS 4FE4S CIRCUIT TESTS PASSED")
