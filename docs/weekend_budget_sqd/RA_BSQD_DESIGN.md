# RA-BSQD design note

RA-BSQD is specified as a resource-aware, recovery-aware sample-based diagonalization interface:

`sample source → raw sample hash → particle/spin recovery → unique determinant set → sparse Hamiltonian → classical eigensolver → uncertainty and provenance report`.

The interface must expose fixed sample/determinant budgets, sector labels, orbital ordering, duplicate counts, connected-subspace size, eigensolver tolerance, and a variational-status flag. A diagnostic AFQMC or generative proposal may enter only before the exact projected solve and must carry its nonvariational/proposal label forward. The interface has no provider dependency and no permission to allocate QPU, emulator, or HQC resources.
