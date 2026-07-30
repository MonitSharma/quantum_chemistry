# 4Fe-4S classical-first evidence and launch gate

Generated `2026-07-29T04:15:05.646129+00:00`. This builder spent **0 HQC**.

## Identity and provenance

- FCIDUMP: 54 electrons, 36 spatial orbitals, MS2=0; SHA-256 `4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53`.
- Target: singlet (S=0), 72 system qubits before any implementation ancillas.
- Basis: localized Fe 3d and S 3p active orbitals from BP86/TZP-DKH with sf-X2C, per tracker Hamiltonian README.

## Full-system evidence (same claimed tracker identifier; see legacy hash caveat)

| Method | Energy (Ha) | vs best TrimCI (mHa) | Status |
|---|---:|---:|---|
| RHF | -326.547415475852 | +627.585 | external/reference; convergence metadata unavailable |
| CISD | -326.742123419020 | +432.877 | external/reference; convergence metadata unavailable |
| local DMRG legacy M=500 | -326.833003408064 | +341.997 | not converged; FCIDUMP hash absent |
| local DMRG fresh M=500 | -326.861927632318 | +313.072 | not converged |
| SQD tracker | -326.913000000000 | +262.000 | external/reference; convergence metadata unavailable |
| TrimCI_202511_6e7 | -327.175000000000 | +0.000 | external/reference; convergence metadata unavailable |

The best fresh local DMRG checkpoint is `-326.861927632318 Ha` at M=500; it is not converged. The two M=500 runs differ by `28.924 mHa`. The legacy summary lacks an FCIDUMP hash, so it is a claimed rather than cryptographically verified replica. Therefore discarded-weight extrapolation is not defensible.

The raw checkpoint status is `running`, but its recorded scratch directory is absent. It is historical evidence only and must not be presented as resumable; use a new result root for a fresh restart.

No full-system HCI/SHCI artifact was found. TrimCI is retained under its own method name.

## Local sparse-circuit evidence

The tests use the frozen-core CAS(8e,8o) proxy with exact FCI. They compare one chain and three edge-diverse connected spanning trees over three fixed seeds. They establish executable architecture and recovery behavior only; they do not measure 54e/36o accuracy or support.

| Candidate | 72q pre-fusion 2q gates | 50-shot mean recovered | 50-shot mean error (mHa) | 2000-shot mean error (mHa) |
|---|---:|---:|---:|---:|
| s-chain-r1 | 7048 | 3.7 | 28.112 | 5.176 |
| spanning-tree-1-r1 | 7072 | 5.0 | 13.290 | 1.670 |
| spanning-tree-2-r1 | 7088 | 5.0 | 13.290 | 1.635 |
| spanning-tree-3-r1 | 7064 | 5.0 | 13.290 | 1.767 |

## Cost and launch decision

The existing Helios-1SC S-r1 measurement is `25.0` HQC for 1 shot and `1981.0` HQC for 100 shots (95% confidence). Under a 1,000-HQC hard cap it projects only **50 shots**. The exact frozen HUGR must be costed again.

**Decision: the 72q system is not emulator- or hardware-ready.** Full-system determinant support is unmeasured, and reduced 50-shot behavior cannot justify a 54e/36o energy claim. Prepare the packet, but do not submit it.

Promotion requires: a passing 2Fe-2S de-risk, frozen molecule-specific parameters, exact SC cost, a prospective spin-aware recovery policy, and an evidence-backed full-system support target that fits the cap.

## Reproduce

```bash
.venv-qtm/bin/python chemistry/reduced/evaluate_4fe4s_candidates.py --fcidump /ABSOLUTE/PATH/4fe_4s_54e_36o.fcidump
.venv-qtm/bin/python chemistry/validate/build_4fe4s_launch_packet.py --fcidump /ABSOLUTE/PATH/4fe_4s_54e_36o.fcidump --tracker-submissions /ABSOLUTE/PATH/submissions.json
```

After molecule-specific parameters are frozen, refresh the free structure-only SC cost (this contacts Nexus):

```bash
.venv-qtm/bin/python chemistry/sqd/cost_full_lucj.py --variants S-r1 --out results/4fe4s_classical_first/s_chain_sc_recost.json
```

Machine-readable packet: `launch_packet.json`.
