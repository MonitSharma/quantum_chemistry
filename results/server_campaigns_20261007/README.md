# 4Fe–4S server campaigns, 7 October 2026: P2 and the P3 spin-basin map

Evidence copied from `LHC-104-070:/home/hclau/quantum_chemistry_main/results/` (MPS tensors and
rotated FCIDUMPs stay on the server). Hamiltonian: live QAT FCIDUMP `4ef1d575…` (LF). All DMRG
is SU(2)-adapted (exact singlets). "Replayed" means the stored MPS was reloaded in a fresh process
and ⟨ψ|H|ψ⟩/⟨ψ|ψ⟩ recomputed from the written integrals.

## P3: one run per Fe-pair coupling (`fe4s4_p3_20261007T094824Z`, main@449c39d)

The cubane's singlet couples two ferromagnetic Fe pairs antiparallel, and there are three ways to
pair four irons. Each run used ER-localized orbitals with an ordering that places one pair's
d orbitals at one end of the chain, the sulfur orbitals in the middle and the other pair at the
far end; which pairing each run actually reached was measured, not assumed.

| Run | Pairing reached (⟨S_A·S_B⟩ > 0) | M = 1000, replayed (Eh) | Above lowest (mEh) | Replay Δ (Eh) | Total S² | Fe charges |
|---|---|---:|---:|---:|---:|---|
| `pair_12_34` | Fe1–Fe2, Fe3–Fe4 (+3.80) | **−327.2231060453** | 0 | +3×10⁻¹³ | 4×10⁻¹⁴ | 6.029–6.039 |
| `pair_14_23` | Fe1–Fe4, Fe2–Fe3 (+3.80) | −327.2207234800 | +2.38 | −6×10⁻¹⁴ | 2×10⁻¹³ | 6.027–6.039 |
| `pair_13_24` | Fe1–Fe3, Fe2–Fe4 (+3.68) | −327.2180521515 | +5.05 | +7×10⁻¹³ | 1×10⁻¹³ | 6.016–6.102 |

All three landed in the coupling their ordering favoured; the RDM-rebuilt energies agree with the
replays to better than 10⁻¹². **The ground basin is Fe1–Fe2 / Fe3–Fe4**, the coupling of P1 lane A,
with the other two 2.4 and 5.1 mEh higher at M = 1000 (finite-M gaps). Cross-pair couplings are
−4.4 to −4.7 and local Fe spins 1.92–1.98 in every basin. Pairing-biased orderings converge more
slowly than Fiedler ordering: P1 lane A, in the same basin with Fiedler order, was −327.2304815 Eh
at M = 1000.

## P3 check of the P1 lanes (`fe4s4_p2_p3_20261007T025837Z/p3_lane_*`)

| Lane | M | Energy (Eh) | Pairing | Fe charges | Open orbitals |
|---|---:|---:|---|---|---:|
| P1 lane A (random start) | 2000 | −327.2369974 | Fe1–Fe2, Fe3–Fe4 (+3.67) | 6.048–6.063, even | 20 |
| P1 lane B (occupation-biased start) | 1000 | −327.2203028 | Fe1–Fe3 only (+2.23) | 6.15 / 5.96, valence-localized | 18 |

Lane B's 10 mEh deficit at equal M is a basin difference: it sits in the highest of the three
couplings, with localized valence.

## P2: split-localized natural orbitals (`fe4s4_p2_p3_20261007T025837Z/p2_split_no`)

Natural orbitals of P1 lane A's 1-RDM, split into 16 doubly occupied and 20 open orbitals and
ER-localized within each block (`p2_split_no_basis.npz`), Fiedler order, random start.

| M | Energy (Eh) | P1 lane A at same M (Eh) | Difference (mEh) | Wall time (36 threads) | Peak RSS |
|---:|---:|---:|---:|---:|---:|
| 500 | −327.2085540806 | −327.2203721484 | +11.8 | 10 min | 13 GiB |
| 1000 | −327.2180388643 | −327.2304814528 | +12.4 | 56 min | 49 GiB |
| 2000 | −327.2245994635 | −327.2370068219 | +12.4 | 5.3 h | 155 GiB |

Stopped on request at 17:43 SGT during the first M = 3000 sweep. Its spin check is
[invalid](fe4s4_p3_20261007T094824Z/p2_spin/INVALID.md) because the interrupted MPS was
inconsistent. The constant 12.4 mEh offset matches a basin difference; P2 was rerun on 8 October
with an ordering for the ground basin (P2b).
