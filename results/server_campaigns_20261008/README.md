# 4Fe–4S server runs, 8 October 2026: P2b and the lane-A extension

`fe4s4_ext_p2b_20261008T045424Z` (main@9626c13). Live QAT FCIDUMP `4ef1d575…` (LF), SU(2) DMRG.
MPS tensors stay on the server.

## P2b: split-localized natural orbitals in the ground spin basin (finished 15:22 SGT)

P2's orbital set (natural orbitals of P1 lane A's 1-RDM, split into 16 doubly occupied and 20 open
orbitals and localized within each block) was rerun with an ordering for the Fe1–Fe2 / Fe3–Fe4
coupling found in P3. Each orbital maps onto one Fe site or the ligands
([assignment](fe4s4_ext_p2b_20261008T045424Z/p2b_orders/site_assignment.json): 5/5/5/5/16, every
orbital at least 87% on its site).

| M | P2b energy (Eh) | P1 lane A at same M (Eh) | Difference (mEh) | P2b discarded weight | Lane A discarded weight |
|---:|---:|---:|---:|---:|---:|
| 250 (warm-up) | −327.2126987425 | −327.2053832986 | −7.3 | — | — |
| 500 | −327.2235651257 | −327.2203721484 | −3.2 | 4.4×10⁻⁵ | 2.7×10⁻⁴ |
| 1000 | −327.2314679083 | −327.2304814528 | −1.0 | 3.4×10⁻⁵ | 1.5×10⁻⁴ |
| 1000, polished and replayed | **−327.2316745866** (Δ 1×10⁻¹³) | | | | |

Spin check of the replayed state: ferromagnetic pairs Fe1–Fe2 (+3.72) and Fe3–Fe4 (+3.72), cross
pairs −4.6, total ⟨S²⟩ = 6×10⁻¹⁶, 20 open natural orbitals: the P3 ground basin. In that basin the
split natural orbitals are the better set, with discarded weights 4–6 times smaller. The first P2
run's constant 12.4 mEh deficit was a basin trap, not poor orbitals.

## Lane A extension to M = 3000 (running at the checkpoint)

A copy of P1 lane A (the original is untouched) resumed from its M = 2000 state at 13:00 SGT on
54 threads (NUMA CPUs 0–2, memory on all four nodes, 420 GiB gate), peaking near 343 GiB during
the first M = 3000 sweeps. When it finishes it polishes, replays and runs a spin check, writing
`laneA_to_M3000/replay.json` and `laneA_to_M3000_spin/spin_check.json` on the server; that will
be lane A's fourth extrapolation point. To stop it instead: `kill $(cat ext.pid)` and its child
`fe4s4_dmrg_worker.py` in the campaign directory (the copy's MPS is then unusable; the source run
is safe).
