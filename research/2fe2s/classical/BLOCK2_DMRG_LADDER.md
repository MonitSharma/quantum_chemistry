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
the reference. The M=4000 row is a timestamped in-progress snapshot, not a
converged result.

| Bond dimension M | Best direct persisted-MPS energy (Eh) | Gap to adopted reference (mEh) | Discarded weight | State |
|---:|---:|---:|---:|---|
| 1000 | −116.6050357755166 | 0.573216 | 7.62179×10⁻⁵ | KET_BEST replay-certified; refinement did not meet its convergence target |
| 2000 | −116.60554090347244 | 0.068088 | 1.20560×10⁻⁵ | 24 sweeps; two stable complete cycles; KET and KET_BEST fresh-process replay passed |
| 4000 | −116.60560650953288 | 0.002482 | 2.75556×10⁻⁷ | Best through sweep 6 in the progress snapshot; production still running |

The sweep-6 energy is about `0.0025 mEh` above the workflow's adopted
full-CAS number. This is already close to the `0.01–0.02 mEh` scale discussed
for deciding whether still larger M is worthwhile, but it is not the final
M=4000 value and has not passed cycle convergence or independent replay.

### Hamiltonian identity caveat

The older FCI closeout records a different FCIDUMP SHA-256:
`e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`.
The MPS workflow carries the same numerical full-CAS reference value, but the
hash difference has not been reconciled in this documentation update. For
that reason, treat gaps from this MPS series to the older FCI closeout as
**provisional cross-artifact comparisons** until the two integral files are
shown to represent the same Hamiltonian. The MPS-to-MPS trend is internally
comparable because M=1000, 2000, and 4000 use the pinned `bd6ef…` Hamiltonian.
Do not relabel the FCI certificate or promote the M=4000 in-progress point as
a ground-state result.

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

Later completed sweeps raised the recorded process peak RSS to **183.1 GiB**.
At the progress snapshot, complete cycles 4 and 6 were not stable; the latest
same-parity deltas were `1.2693e-8 Eh` and `6.3318e-8 Eh`; the required stop
condition is two consecutive complete cycles with both same-parity direct
energy deltas ≤`1e-8 Eh`. The latest Ritz energy (`−116.60560710268689 Eh`) and direct persisted-MPS
expectation (`−116.60560650953288 Eh`) are distinct quantities and must remain separately labelled.

## Quantum-side reading path

1. Read the [quantum lane guide](../quantum/EXPLORATION_GUIDE.md) for the
   Hamiltonian/sector, sample-to-determinant representation, and claim limits.
2. Read the [residual-utility sentinel plan](../hybrid/QUANTUM_SENTINEL_PLAN.md)
   before designing an SQD or sampling experiment. It requires matched
   classical proposal controls and an immutable sample/decoder protocol.
3. Use the [2Fe–2S results ledger](../RESULTS.md) and the probe/production
   artifacts below to keep comparisons tied to their method and provenance.
4. Keep the retained FCI vector as a hidden evaluation oracle until proposal
   samples and scoring rules are frozen; do not use oracle amplitudes to tune
   the headline circuit or stopping rule.

This documentation update authorizes no provider, emulator, or physical-QPU
execution. The existing sentinel plan's preflight and authorization gates still
apply.

## Reproduction and live status

On the HPC server:

```bash
ssh lhc-server
cd /home/hclau/quantum_chemistry
bash scripts/status_2fe2s_dmrg_m4000.sh
```

Stable probe artifacts are in
[`results/2fe2s_dmrg_m4000_production/`](../../../results/2fe2s_dmrg_m4000_production/).
The [immutable publication snapshot](../../../results/2fe2s_dmrg_m4000_production/progress_snapshot.json) records the sweep count at the time of this update. The live, atomically updated `production_history.json`, current stdout, and
scratch/checkpoints remain on the server; consult them for current state rather
than the Git progress snapshot. Other useful records are the [M=2000
production report](../../../results/2fe2s_dmrg_m2000_production/REPORT.md),
[M=2000 replay certificate](../../../results/2fe2s_dmrg_m2000_production/replay_certification.json),
[M=2000 core-scaling report](../../../results/2fe2s_dmrg_m2000_core_benchmark/REPORT.md),
and [M=4000 resource-probe JSON](../../../results/2fe2s_dmrg_m4000_production/probe_result.json).
