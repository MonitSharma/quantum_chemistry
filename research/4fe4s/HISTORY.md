# 4Fe-4S history

The system was placed on classical-first hold because PT2 estimates and unconverged DMRG do not provide the same claim strength as a replayable variational certificate. This prevented an expensive quantum campaign from being compared against an unstable classical baseline.

Historical TrimCI and DMRG artifacts remain under `results/full_trimci_coo/` and related result packages.

## 6 October 2026: pre-run experiments

Laptop-scale experiments E1–E6 showed that the canonical RHF orbitals had trapped earlier DMRG and selected-CI attempts. In Edmiston–Ruedenberg localized orbitals, SU(2) DMRG reached −327.21534 Eh at M = 400, below the QAT TrimCI entry. The apparent historical-versus-live FCIDUMP hash mismatch was traced to CRLF line endings. The canonical status block was left unchanged pending a replayed server run. See [prerun/README.md](prerun/README.md).
