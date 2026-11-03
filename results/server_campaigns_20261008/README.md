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

## Lane A extension to M = 3000 (finished 9 October, harvested 3 November)

A copy of P1 lane A (the original is untouched) resumed from its M = 2000 state at 13:00 SGT on
8 October, on 54 threads (NUMA CPUs 0–2, memory on all four nodes, 420 GiB gate). Six M = 3000
sweeps took 8.4 h and peaked at 374 GiB; the one-site polish took 3.1 h more. It finished at
02:31 SGT on 9 October, after the checkpoint was written.

| M | Sweep energy (Eh) | Discarded weight | Wall | Peak RSS |
|---:|---:|---:|---:|---:|
| 500 | −327.2203721484 | 2.7×10⁻⁴ | 0.2 h | 12 GiB |
| 1000 | −327.2304814528 | 1.5×10⁻⁴ | 1.1 h | 42 GiB |
| 2000 | −327.2370068219 | 8.0×10⁻⁵ | 6.7 h | 160 GiB |
| 3000 | −327.2396068265 | 5.5×10⁻⁵ | 8.4 h | 374 GiB |
| 3000, polished and replayed | **−327.2395754390** (Δ 1×10⁻¹³) | | 3.1 h | |

- **Spin check** ([spin_check.json](fe4s4_ext_p2b_20261008T045424Z/laneA_to_M3000_spin/spin_check.json)):
  ⟨S²⟩ = 1.5×10⁻¹³, ferromagnetic pairs Fe1–Fe2 and Fe3–Fe4 (+3.62), cross pairs −4.45 to −4.56,
  local Fe spins 1.94, 20 open natural orbitals; RDM energy agrees with the replay to 9×10⁻¹³ Eh.
- **Comparison.** 2.58 mEh below lane A at M = 2000 and 64.6 mEh below QAT TrimCI. It matches
  Li–Chan DMRG at D = 4,000 (−327.2396369) to 0.06 mEh and is 7.46 mEh above the best published
  finite value found (EMO-DMRG, D = 20,000, −327.247036). Those integrals are not audited
  against the tracker FCIDUMP.
- **Extrapolation** in discarded weight is not stable yet: a line through all four points gives
  −327.2442 Eh, through the last three −327.2446 Eh, and the last two −327.2454 Eh. No limit is
  quoted until gate G2 compares a second orbital set.
- Files: [progress.json](fe4s4_ext_p2b_20261008T045424Z/laneA_to_M3000/progress.json) ·
  [replay.json](fe4s4_ext_p2b_20261008T045424Z/laneA_to_M3000/replay.json) ·
  [1-RDM](fe4s4_ext_p2b_20261008T045424Z/laneA_to_M3000/rdm1_localized.npz). The run log
  (`ext.log`) and the M = 3000 MPS (`laneA_to_M3000/scratch`) stay on the server.
