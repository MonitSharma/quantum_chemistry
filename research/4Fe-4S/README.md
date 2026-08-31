# 4Fe-4S — scaling the classical-first evidence chain

## Research question

The 4Fe-4S system is the larger transition-metal benchmark: 54 electrons in 36 active orbitals (`54e/36o`), 72 qubits before ancillas, and an enormous full determinant space. It tests whether the project’s workflow remains honest when neither a direct full-space classical calculation nor a full hardware calculation is realistic.

The scientific objective is not to present a reduced model as the full molecule. It is to separate three questions: can the full-system classical workflow be reproduced, can the stored wavefunction be independently replayed, and is there a defensible small correlated sector for a future quantum-assisted study?

## Full-system provenance

The canonical full-system record is `4fe_4s_54e_36o`, with `NORB=36`, `NELEC=54`, and `MS2=0`. The classical-first screening artifact uses a 36×36 orbital-interaction matrix with SHA `ace8b5b66b634971c2069e860c06f82045dda9b074844f6633c24326c041eaeb`. The full-system FCIDUMP SHA recorded in the classical-first manifest is `4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53`; the bounded TrimCI/COO production manifest records its own input hash and must be used when reproducing that run.

## Methods tried

- Full-system TrimCI/COO-style bounded pilots with K10k/K50k schedules.
- Independent replay and residual qualification of the persisted K10k wavefunction.
- Reduced CAS(8e,8o) proxy: 23 frozen doubly occupied orbitals, 16 qubits, and active-RHF orbital rotation.
- SQD/quantum-resource accounting, coherence and residual diagnostics, and classical candidate screening.
- AFQMC-SQD remains diagnostic/deferred; no production AFQMC result is claimed.

## Energy record

| Calculation | Energy (Eh) | Interpretation |
|---|---:|---|
| Reduced CAS(8e,8o) HF | `-326.5474154727441` | Proxy-space value |
| Reduced CAS(8e,8o) CCSD | `-326.58274227233335` | Proxy-space value |
| Reduced CAS(8e,8o) FCI | `-326.5829228112775` | Proxy-space reference; not full-system accuracy |
| Full-system TrimCI/COO K10k reported value | `-327.0426859012167` | Persisted full-system pilot |
| Full-system TrimCI/COO PT2 estimate | `-327.0724849889195` | Perturbative estimate, not variational energy |

The K10k replay reproduced the reported energy to about `4×10⁻13 Eh`. Its residual norm was `0.0017352`, interpreted as the upstream Davidson stopping diagnostic rather than a replay mismatch. This justifies replay certification, not automatic promotion to a chemically accurate full-system result. Earlier weekend K10k/K50k method-scorecard values are retained as exploratory evidence and are not silently merged with the later certified replay record.

## Current conclusion

4Fe-4S has a useful classical evidence chain, but the reduced proxy and full-system pilot answer different questions. The proxy is suitable for circuit/resource and selection studies; it cannot validate the 54e/36o energy. The full-system pilot is reproducible at the stored state, but a stronger scientific claim requires consistent input provenance, determinant/coefficient preservation, and a comparability gate against an accepted reference.

## Next gate

Before any quantum experiment, define the correlated-sector reduction from full-system diagnostics, retain determinant-level and coefficient-level artifacts, and compare against a matched classical control at the same budget. Physical provider calls remain zero in the recorded campaign.

Supporting artifacts include [4fe4s_classical_first](../../results/4fe4s_classical_first/), [full TrimCI/COO results](../../results/full_trimci_coo/), and the repository-wide [RESEARCH_STATUS.md](../../docs/repository/RESEARCH_STATUS.md).

