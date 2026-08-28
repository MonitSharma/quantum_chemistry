# 2Fe₂S next actions

1. Preserve the two live N₂ DMRG jobs: PIDs 1988930 and 2114342. Do not kill,
   move, restart, or share their occupied NUMA resources aggressively.
2. Implement a deterministic memory-safe full-parent residual reducer from the
   certified 53,158-determinant OrbOpt state.
3. Validate streaming candidate keys, `g_a`, `H_aa`, EN/PT2 ranking, and top-B
   selection against the existing reference on K=50/100/250.
4. If the forecast is below the single-node safety budget, run the first true
   nested expansion S0 + B=2500 on a free NUMA node.
5. Strictly replay and certify every promoted variational state. PT2 is
   diagnostic only and cannot count as a record.
6. Continue to SCI natural orbitals, bounded DMRG, and Dice/HCI escalation as
   justified by measured gain per CPU-hour. Campaign status remains RUNNING
   until an explicit certified energy is below -116.605426 Eh.
