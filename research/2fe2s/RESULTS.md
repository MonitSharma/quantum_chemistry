# 2Fe–2S results

All tables use the accepted external classical HCI value, `−116.605425 Ha`, as the reference for `Δ ref` unless the row is itself the external reference. Negative differences are lower energies than HCI.

## 1. External reference results

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| HCI, QAT issue 187 | −116.605425 | 0 | — | — | External selected CI | Not recorded | Accepted classical reference |
| HI-VQE, QAT issue 114 | −116.6046821 | +0.743 | — | — | External hybrid | Not recorded | Accepted quantum/hybrid reference |

## 2. Classical calculations

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| PySCF direct-spin-0 FCI replay | −116.6056089912 | −0.184 | Yes | No | Full CAS | HPC metadata in manifest | Best certified project result |
| DMRG / block2 | −116.6051498552 | +0.275 | Yes | No | M=1000 | Not recorded | Strong diagnostic |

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
| 4000 | −116.60560650953288 | −0.181510 | 2.75556e−7 | In progress; best through sweep 6 in the timestamped snapshot; cycle convergence not yet reached |

The first M=4000 sweep passed its predeclared resource gate: 730.6 s DMRG time,
896.9 s end-to-end, 106.3 GiB peak RSS, and a clean persisted-checkpoint reload
(1.42e−14 Eh energy difference). Subsequent sweeps have reached a peak RSS of
183.1 GiB in the current snapshot. At sweep 6 the same-parity deltas were `1.2693e−8 Eh` and `6.3318e−8 Eh`, so the trajectory had not met its
cycle criterion; live progress is on the server and may be newer than the
committed snapshot.

**Hamiltonian identity caveat:** the DMRG ladder uses the `bd6ef…` FCIDUMP
above. The older full-CAS closeout page records a different FCIDUMP SHA-256
(`e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`). The
DMRG workflow carries the same numerical full-CAS reference value, but the
hash difference has not been reconciled here. Treat DMRG-to-full-CAS gaps as
provisional cross-artifact comparisons until the two Hamiltonian files are
compared; comparisons within this DMRG ladder use one pinned FCIDUMP.

See the [DMRG ladder and quantum exploration guide](classical/BLOCK2_DMRG_LADDER.md),
[probe record](../../results/2fe2s_dmrg_m4000_production/probe_result.json), and
[M=2000 replay certificate](../../results/2fe2s_dmrg_m2000_production/replay_certification.json).

## 5. Quantum/hybrid experiments

| Method | Energy (Ha) | Δ ref (mHa) | Variational? | Converged? | Scale | Runtime | Status |
|---|---:|---:|---|---|---|---|---|
| HI-VQE | −116.6046821 | +0.743 | Not established | Not established | External QAT result | Not recorded | Comparison point |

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
