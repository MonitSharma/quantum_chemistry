# 2Fe–2S Block2 DMRG / MPS ladder

**Purpose.** This page connects the classical DMRG/MPS reference to future
quantum-sampling and SQD exploration. DMRG is a classical algorithm; these
runs are not quantum results and do not establish quantum advantage.

## Problem identity

- Active space: CAS(30 electrons, 20 spatial orbitals), 40 spin orbitals.
- Sector: spin singlet, `Nα=Nβ=15`, `SU(2)`, point group `C1`.
- FCIDUMP SHA-256 used by the MPS ladder:
  `bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`.
- Fiedler orbital order (zero-based):
  `[3,2,18,17,19,16,12,13,9,10,8,5,4,6,7,1,14,11,0,15]`.
- Machine: `LHC-104-070`; Block2 0.5.3; 36 physical cores on NUMA nodes 0–1.

The current M=4000 workflow starts from the independently replay-certified
M=2000 `KET_BEST` at
`results/2fe2s_dmrg_m2000_production/scratch::KET_BEST` on the server. It
copies the state before modifying anything and checks its direct expectation
before the first M=4000 sweep. Checkpoint binaries and scratch directories stay
on the server and are not tracked by Git.

## Numerical ladder

The DMRG production metadata adopts `−116.60560899122787 Eh` as its full-CAS
comparison reference. Gaps below are `E_MPS − E_reference`; positive is above
the reference. M=4000 completed and met its configured two-cycle convergence
criterion.

| Bond dimension M | Best direct persisted-MPS energy (Eh) | Gap to adopted reference (mEh) | Discarded weight | State |
|---:|---:|---:|---:|---|
| 1000 | −116.6050357755166 | 0.573216 | 7.62179×10⁻⁵ | KET_BEST replay-certified; refinement did not meet its convergence target |
| 2000 | −116.60554090347244 | 0.068088 | 1.20560×10⁻⁵ | 24 sweeps; two stable complete cycles; KET and KET_BEST fresh-process replay passed |
| 4000 | −116.60560651330825 | 0.002478 | 2.75644×10⁻⁷ | 10 sweeps; two consecutive stable cycles; cycle-converged |

M=4000 finished with direct energy `−116.60560651330825 Eh` and Ritz energy
`−116.60560710796017 Eh`. The two stable same-parity cycle checks ended at
sweeps 8 and 10, with maximum late-sweep delta below `2.0×10⁻⁹ Eh`. Peak RSS
was 183.3 GiB. The final M=4000 state has not been independently replayed in a
fresh process, so cycle convergence should not be described as replay
certification.

### Hamiltonian identity

The certificate's `e95634…` hash is reproduced by converting the canonical
`bd6ef…` FCIDUMP from LF to CRLF. The comparison tool reports exact h1, ERI,
and ECORE equality at zero tolerance for that reconstructed serialization.
Thus the two hashes represent the same integral content; cross-artifact
DMRG-to-FCI gaps are direct comparisons. The [reconciliation record](../../../results/2fe2s_hamiltonian_reconciliation/README.md)
contains the hashes, method, and limitations.

## M=4000 resource probe

The first M=4000 sweep was a production sweep and remains sweep 1 of the same
trajectory. It passed all continuation gates:

| Probe measure | Observed | Gate |
|---|---:|---|
| DMRG sweep time | 730.6 s | ≤1800 s: pass |
| Sweep plus direct expectation | 896.9 s | Recorded; not the 1800 s gate metric |
| Peak RSS | 106.3 GiB | <50% of 503.3 GiB total RAM: pass |
| RAM available after probe | 468.5 GiB | Required 159.4 GiB: pass |
| Reloaded KET energy difference | 1.42×10⁻¹⁴ Eh | ≤1×10⁻⁸ Eh: pass |
| Probe direct energy | −116.60559787924348 Eh | Above adopted reference: pass |
| Checkpoint / disk | 630 MiB scratch; 5.1 TiB free | Durable checkpoint: pass |

The final result records a peak RSS of **183.3 GiB**. The production result
metadata preserves each sweep's Ritz and direct persisted-MPS energy separately,
as well as discarded weights, cycle checks, and runtime.

## Quantum-side reading path

1. Read the [quantum lane guide](../quantum/EXPLORATION_GUIDE.md) for the
   Hamiltonian/sector, sample-to-determinant representation, and claim limits.
2. Read the [Dynamical SCI v1 protocol](../hybrid/DYNAMICAL_SCI_V1_PROTOCOL.md)
   for the current proposal-mechanism study. It requires matched classical
   controls and an immutable sample/decoder protocol; the older sentinel is
   historical for this experiment.
3. Use the [2Fe–2S results ledger](../RESULTS.md) and the probe/production
   artifacts below to keep comparisons tied to their method and provenance.
4. Keep the retained FCI vector as a hidden evaluation oracle until proposal
   samples and scoring rules are frozen; do not use oracle amplitudes to tune
   the headline circuit or stopping rule.

Hardware/provider use is forbidden during Stages 1–3 of the current protocol.
This ladder remains a classical reference and grants no execution authority.

## Reproduction and live status

On the HPC server:

```bash
ssh lhc-server
cd /home/hclau/quantum_chemistry
bash scripts/status_2fe2s_dmrg_m4000.sh
```

Probe and completed-run metadata are in
[`results/2fe2s_dmrg_m4000_production/`](../../../results/2fe2s_dmrg_m4000_production/).
`production_result.json` records the terminal 10-sweep result and convergence
checks. Checkpoints and scratch remain on the server. Other useful records are
the [M=2000 production report](../../../results/2fe2s_dmrg_m2000_production/REPORT.md),
[M=2000 replay certificate](../../../results/2fe2s_dmrg_m2000_production/replay_certification.json),
[M=2000 core-scaling report](../../../results/2fe2s_dmrg_m2000_core_benchmark/REPORT.md),
and [M=4000 resource-probe JSON](../../../results/2fe2s_dmrg_m4000_production/probe_result.json).
