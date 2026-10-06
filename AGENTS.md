# Server access and N2 work

For server/HPC requests, read [the access guide](docs/server/SMU_SERVER_ACCESS.md) and [connection metadata](config/server.env.example). Use SSH alias `smu_server` for `hclau@10.193.104.70`. Authentication is supplied by the machine's existing SSH configuration; never commit passwords, private keys, or tokens.

- Verify hostname `LHC-104-070`, branch, working-tree status, and active jobs before changing the server checkout.
- The general repository is `/home/hclau/quantum_chemistry`. New N2 and 2Fe2S work uses `/home/hclau/quantum_chemistry_main` on `main`. Historical N2 checkpoints remain in `/home/hclau/quantum_chemistry_n2`; historical 2Fe2S work remains in `/home/hclau/quantum_chemistry`. Do not change those branches or move their checkpoints.
- Preserve tracked edits, untracked files, source checkpoints, and failed evidence gates. Stage only files relevant to the task. Use fast-forward pulls; do not reset or clean a checkout to force synchronization.
- For long calculations, inspect current CPU, memory, NUMA placement, scheduler availability, and active workloads. Choose resources from measured availability. Use `nohup`, a dedicated log, and a recorded PID; verify the process survives launch.
- Prefer classical N2 workflows unless the user requests another method. Do not treat a lower energy, archived PID, or matched replay as convergence or an active job.
- Current diagnostic results are in `results/n2_phase2/production/directional_20261005/`; the campaign stopped at its gate, and M3000 was not launched. Read live status rather than assuming this remains current.
