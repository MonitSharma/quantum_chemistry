# 2Fe–2S results

## Verified Hybrid Singlet & Real `Helios-1` Phase Interference (Updated 25 Dec 2026)

| Result | Value | Verification / Notes |
|---|---|---|
| Deployable `COO + Helios-2E + Arm A` (`D = 10.0M`) | **`−116.6055823783 Eh`** (`+26.74 µEh` vs FCI) | `⟨S²⟩ = 2.39×10⁻¹⁷`, `res = 9.82×10⁻⁹ Eh`, `dE = −7.11×10⁻¹⁴ Eh` ([`2fe2s_m4_part_b2_hybrid_singlet_CERT.md`](../../results/audits/2fe2s_m4_part_b2_hybrid_singlet_CERT.md)); `−0.157 mEh` vs HCI, `−0.803 mEh` vs HI-VQE |
| Real `Helios-1` Track A2 `40q` Zero-Ancilla `S+H` Phase | **`2 Im = +0.1180 ± 0.0208` (`5.68σ`)** | Dec 1 job `81865ee4` (`317.90 HQC`, within permanent `30 jobs = 5,073.44 HQC` cap; `0` new real HQC); `72.5%` visibility, `99.40%` core survival ([`track_a_real_helios1_CERT.md`](../../results/audits/track_a_real_helios1_CERT.md)) |

## Retained product-space vectors — 2026-11-04

Stage A natural-orbital product spaces, replayed in a fresh process and in the full space with
PySCF. Energies are physical Rayleigh quotients (variational in the particle-number sector);
HI-VQE = −116.6046821 Eh.

| Strings per spin | Spin penalty | Energy (Ha) | − HI-VQE (mHa) | ⟨S²⟩ | Physical projected residual (Ha) | Singlet gate |
|---:|---|---:|---:|---:|---:|---|
| 7,000 | 0.05 | −116.6047286216 | −0.047 | 1.69e−3 | 3.7e−3 | Fail |
| 7,000 | none | −116.6047621806 | −0.080 | 3.02e−2 | 8.8e−9 | Fail (spin) |
| 10,000 | 0.05 | −116.6054888038 | −0.807 | 2.22e−4 | 1.3e−3 | Fail |
| 10,000 | none | −116.6054906716 | −0.809 | 7.83e−4 | 9.2e−9 | Fail (spin) |

Same-set α×β product spaces are not spin-closed; none of these is an accepted singlet result.
[Records](../../results/server_campaigns_20261104/README.md).

## Latest sampling diagnostic — 2026-10-02

The zero-HQC 1 October run is **inconclusive**. Its lowest raw energy estimate,
−116.42805300363156 Eh (2,048 shots per spin; 2,480,625 product determinants),
is 176.629 mEh above the recorded HI-VQE target, but has projected residual
1.065e−5 Eh and S²≈3.630. The sampler also failed occupation validation against
the retained MPS. This is not an accepted singlet or quantum result and does
not establish a scientific method no-go. Cost-matched recovery did not run.

The corrected follow-up **completed** 10 cases / 30 stages in 5.973 hours.
Sampling passed; no stage passed all acceptance gates. Best raw energy is
−116.42539164869234 Eh (seed 20261003, 590 shots/spin, 919 half strings,
844,561 product determinants). Its physical projected residual is 0.09015 Eh,
S²=0.01577 and solver convergence is false. It is 179.290 mEh above HI-VQE.
HF-only best raw energy is −116.39456769199508 Eh; expanded HF stages also fail
validation. The raw 30.824 mEh difference is not accepted sampler utility and
comes from unequal support sizes. Only one-determinant HF converged.

See the [closeout and plots](../../results/2fe2s_zero_hqc_gate_20261002/README.md)
and [Helios plan](quantum/HELIOS_1_TRANSFER_PLAN.md). HQC spent: zero.
Established references are unchanged; HI-VQE is not a verified global quantum record.

All tables use the accepted external classical HCI value, `−116.605425 Ha`, as the reference for `Δ ref` unless the row is itself the external reference. Negative differences are lower energies than HCI.

## 1. External reference results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| HCI, QAT issue 187 | −116.605425 | 0 | — | — | External selected CI | Not recorded | Accepted classical reference |
| HI-VQE, QAT issue 114 | −116.6046821 | +0.743 | — | — | External hybrid | Not recorded | Accepted quantum/hybrid reference |

## 2. Classical calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| Phase B PySCF direct-spin-1 Davidson | −116.60560912042881 | −0.184120 | Yes | No; residual `9.8649e−8 Ha` | Full CAS; 72 recorded updates | 2.02 h; peak RSS 128.7 GiB | Best independently rechecked explicit state; stopped on linear dependence before target |
| Phase A / QAT issue #239 exact-hash reproduction | −116.60560912042631 | −0.184120 | Yes | No; residual `6.9016e−7 Ha` | Full CAS | See Phase B manifest | Frozen starting vector; unchanged |
| PySCF direct-spin-0 FCI replay | −116.60560899122787 | −0.183991 | Yes | No; residual `9.5242e−5 Ha` | Full CAS | HPC metadata in manifest | Earlier certified project state |
| DMRG / Block2 M=4000 | −116.60560651330825 | −0.181513 | Yes | Cycle-converged | M=4000 | 3.59 h; peak RSS 183.3 GiB | Finite-M result; final checkpoint replay not recorded |

Phase B lowered the Phase-A Rayleigh value by only `2.5011e−12 Ha` (`0.002501 nEh`), but reduced its residual about sevenfold. Fresh verification passed the Hamiltonian/vector hashes, norm², RDM/direct agreement (`3.98e−13 Ha`), and spin check. Block 3 stopped after eight updates on a linearly dependent trial subspace; a restart added zero updates. The residual target `1e−8 Ha` was not reached. B96 was not eligible under the prescribed gate. See the [Phase B report](../../results/2fe2s_davidson_issue239_reproduction/phase_B/report.md).

## 3. Selected-CI calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| Orbital-optimized selected CI | −116.5789050364 | +26.520 | Yes | Yes, selected space | 53,158 determinants | Not recorded | Superseded by full CAS |
| Dice / SHCI | −116.5277641310 | +77.661 | Yes | No | 1,573,366 determinants | Memory-limited | Exploratory |

## 4. Block2 DMRG / MPS ladder

This is a classical matrix-product-state (MPS) calculation, useful as a compact
reference for later SQD and quantum-sampling studies. The current runs pin the
FCIDUMP SHA-256 `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`
and the same Fiedler ordering. Ritz and direct persisted-MPS energies are
recorded separately; the latter is the energy attached to each saved finite-M
state.

| M | Best direct MPS energy (Eh) | Δ HCI (mEh) | Discarded weight | State |
|---:|---:|---:|---:|---|
| 1000 | −116.6050357755166 | +0.389224 | 7.62179e−5 | KET_BEST replay-certified; source refinement did not meet its convergence target |
| 2000 | −116.60554090347244 | −0.115903 | 1.20560e−5 | 24 sweeps; two-cycle convergence; KET and KET_BEST fresh-process replays passed |
| 4000 | −116.60560651330825 | −0.181513 | 2.75644e−7 | 10 sweeps; two consecutive stable cycles; cycle-converged |

The M=4000 run finished after 10 sweeps in 12,924 s wall time. The final Ritz
energy was −116.60560710796017 Eh; the best direct persisted-MPS energy was
−116.60560651330825 Eh, 0.002478 mEh above the full-CAS reference. The two
stable cycles ended at sweeps 8 and 10; peak RSS was 183.3 GiB and the final
discarded weight was 2.75644e−7. This is a cycle-converged finite-M variational
result; an independent fresh-process replay of the final M=4000 checkpoints is
not recorded.

The reconciliation certificate shows that converting the `bd6ef…` FCIDUMP
from LF to CRLF reproduces the certified `e95634…` hash. The reconstructed
serialization and the DMRG input have identical h1, ERI, and ECORE values at
zero tolerance. The hashes differ because of line endings, not Hamiltonian
content; direct MPS-to-FCI comparisons are appropriate. See the
[reconciliation record](../../results/2fe2s_hamiltonian_reconciliation/README.md).

See the [DMRG ladder and quantum exploration guide](classical/BLOCK2_DMRG_LADDER.md),
[probe record](../../results/2fe2s_dmrg_m4000_production/probe_result.json), and
[M=2000 replay certificate](../../results/2fe2s_dmrg_m2000_production/replay_certification.json).

## 5. Quantum/hybrid experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| HI-VQE | −116.6046821 | +0.743 | Not established | Not established | External QAT result | Not recorded | Comparison point |
| HI-VQE case 1.3 (Qunova + RIKEN, arXiv:2601.06935v2 Table 3) | −116.604779 | +0.646 | Yes; spin not reported | No | 63,857,547 dets; 50k shots, IBM Heron | Not recorded | Best published hybrid; 0.830 mEh above exact |
| SQD (IBM + RIKEN), as quoted in 2601.06935v2 | ≈ −116.4537 | ≈ +151.7 | Yes | No | 56 M dets | Not recorded | Comparison point; see [QUANTUM_COMPETITION.md](../QUANTUM_COMPETITION.md) |

## 6. Certification results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| Independent Rayleigh replay | −116.60560899122787 | −0.184 | Yes | No; residual `9.5242e−5 Ha` | Retained full-CAS vector | Peak RSS 71.9 GB | Certified one-sided variational result |

Evidence: [Rayleigh certificate](../../results/2fe2s_classical_closeout/RAYLEIGH_CERTIFICATE.json), [execution manifest](../../results/2fe2s_classical_closeout/EXECUTION_MANIFEST.json).

## 7. Resource usage

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| FCI closeout | −116.6056089912 | −0.184 | Yes | No | 18 physical threads, one NUMA node, 90 GB cap | Recorded in execution manifest | Vector retained server-side |

## 8. Closed negative experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| BUDGET-SQD recovery | −116.4213899080 | +184.035 | No | No | K=25,000 | Not recorded | Closed negative support/recovery result |

The certified energy is a one-sided variational statement, not an exact eigenvalue or two-sided FCI error bound. The full-CAS vector is retained as a calibration reference and is not committed to Git.


## 9. Zero-HQC core-embedding oracle (final gate)

This is a separate classical feasibility experiment, not a certified 2Fe–2S ground-state result. It tests a perfect-sampler ceiling for frozen core10/core12 configurations plus selected environment excitations. All 70 selected-space points completed. The final Stage-1 gate is `NO_GO_CORE_SPLIT`: neither core10 nor core12 reached the HI-VQE comparison energy. No quantum hardware/provider was used.

The [final gate report](CORE_ORACLE_PROGRESS.md) contains scope, reference hashes, exact core-FCI checks, completed energies/resources, all 70 points, decision JSON, and plots.
