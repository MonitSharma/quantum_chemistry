# 2Fe-2S M=1000 production DMRG

This directory contains an isolated canonical (30e,20o) Block2 0.5.3 run at M=1000. It uses the existing SU(2), singlet, C1 Hamiltonian and established Fiedler ordering, starts from seed 1234 at M=500 and follows the repository's 500->1000 production schedule. The workflow does not launch M=2000.

The durable production MPS is stored in `scratch` with Block2 tag `KET` (the driver also keeps `KET_BEST`). `result.json` records every completed sweep and checkpoint metadata. `run_production.py` produces the production run; `replay_verify.py` independently evaluates the persisted checkpoint in a separate Python process against a clone of the durable scratch.

## Reconnect/status commands

```bash
cd /home/hclau/quantum_chemistry
cat results/2fe2s_dmrg_m1000_production/job.pid
ps -fp "$(cat results/2fe2s_dmrg_m1000_production/job.pid)"
tail -f results/2fe2s_dmrg_m1000_production/nohup.log
bash scripts/status_2fe2s_dmrg_m1000.sh
```

Recent sweep energies without opening the full log:

```bash
grep -E 'Sweep =|Time elapsed =|PRODUCTION_COMPLETE' results/2fe2s_dmrg_m1000_production/dmrg_stdout.log | tail -12
```

The result record becomes more detailed at the end of each bond-dimension stage. The text log records individual sweeps as they complete. CPU binding is to physical CPU IDs 0-17 and memory to NUMA node 0; SMT sibling IDs 72-89 are excluded.
