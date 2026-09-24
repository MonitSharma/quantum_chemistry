# Phase B (prepared, not launched)

Phase B is a separate manually gated one-block continuation from the verified
Phase A Stage C vector. It uses `direct_spin1`, max_space 64, the same Hamiltonian
and pinned environment, and writes checkpoints into `block_001/`. It will not
run from the Phase A workflow. After reviewing Phase A's energy/residual trajectory,
choose the block size (initially 16–32 updates is a proposal, not a commitment)
and explicitly invoke `scripts/run_2fe2s_davidson_phase_b_block.sh` with
`PHASE_B_ACK=I_EXPLICITLY_AUTHORIZE_PHASE_B`. Do not infer convergence or continue
automatically from one lower energy.
