# Server runbook: 2Fe–2S product-space and N₂ D2h/NO campaigns (6 October 2026)

Two independent nohup campaigns, prepared from the [strategy review](../STRATEGY_REVIEW_20261005.md).
Both were dry-run end to end in a 4-vCPU container: small inputs, shimmed `numactl`, resume and
replay exercised. They have **not** yet run on LHC-104-070. Run everything from
`/home/hclau/quantum_chemistry_main` on `main`, after this commit is on `main`.

## 0. Before launching

```bash
ssh smu_server
cd /home/hclau/quantum_chemistry_main && git status --short && git pull --ff-only origin main
hostname; uptime; free -g; numactl -H | grep -E "free|cpus"
ps -eo pid,psr,pcpu,pmem,etime,args --sort=-pcpu | head -20      # who is using which NUMA node
PY=/home/hclau/quantum_chemistry/.venv/bin/python
$PY -c "import pyscf, numba, pyblock2; print('ok')"   # if numba is missing: $PY -m pip install numba
```

Pick free NUMA nodes from that output. The defaults below assume nodes 0–3 are idle. Each launcher
refuses a node with less than its free-memory floor or more than 4 busy CPUs, unless `FORCE=1`.

## 1. N₂: D2h + natural-orbital SU(2) DMRG, all nine geometries

```bash
bash scripts/server/launch_n2_d2h_no.sh
# defaults: LANES="2:3.00,0.90,1.50,2.50,0.80 3:2.00,1.10,1.20,1.00"  THREADS=18  STACK_GIB=48
#           LADDER=500:6,1000:6,2000:6,3000:6,4000:8
bash scripts/server/status_n2_d2h_no.sh            # newest campaign; or pass its directory
```

For each geometry, `scripts/server/n2_d2h_no_worker.py` runs these steps in order:

1. Rebuild the Hamiltonian in D2h and check equivalence against the QAT FCIDUMP and, if present,
   the live FCIDUMP under `LIVE_DIR`.
2. Canonical M=250 → 500, then irrep-blocked natural orbitals. The rotated FCIDUMP is written with
   `ORBSYM`.
3. Warm M ladder.
4. One-site zero-noise polish at the final M, so the sweep energy belongs to the retained MPS.

`scripts/server/n2_replay.py` then re-evaluates the retained MPS in a fresh process from the
written FCIDUMP and stores `replay.json`. Progress is in `R<geom>/progress.json`, the MPS in
`R<geom>/scratch`.

**Resume:** rerun the launcher with `CAMPAIGN=<same dir>`. Finished M stages are skipped; the
worker reloads the retained MPS.

**Expectations, from 4-thread runs at 3.00 Å:**
- M=2000 6 sweeps took 584 s; the 4-thread container OOM'd at M=3000 with ~14 GB.
- Rough projection at 18 threads: ~1–1.5 h per geometry to M=4000. Memory should stay well
  below 128 GiB per node.
- These are estimates. Watch `rss` in the status output after the M=3000 stage, then decide on
  `LADDER=...,5000:8` in a resumed run.

## 2. 2Fe–2S: exact truncation curve (A) and classical control ladder (B)

```bash
bash scripts/server/launch_2fe2s_product_space.sh
# defaults: NODE_A=1 NODE_B=0 THREADS=18 BUDGET_GIB=40
#   CI=/home/hclau/quantum_chemistry/results/2fe2s_davidson_issue239_reproduction/phase_B/maxspace64/block_003/attempt_001/fci_ritz_vector.npy
#   SIZES_A=2000,...,10000  CANON_A=3500,7000  SIZES_B=3500,5000,7000,9000
bash scripts/server/status_2fe2s_product_space.sh
```

**Stage A** (`fe2s_exact_truncation.py`), in order:
1. Hash-checks the FCIDUMP and recomputes the Phase-B vector's Rayleigh energy; aborts if it is
   more than 1e-7 Eh from −116.60560912042881.
2. Rotates the vector exactly into its natural orbitals and records ideal-sampling coverage in
   both bases.
3. Re-diagonalizes the top-N product spaces, warm-started from the projected exact vector.

Output: the true N needed to get below HI-VQE (−116.6046821), and the maximum number of useful
strings any sampler can deliver at a given shot budget.

**Stage B** (`fe2s_control_ladder.py`): the no-prior-knowledge classical pipeline. Localized
ligand-hole start, then iterated natural orbitals at N = 3,500 → 9,000. Any quantum-seeded entry
must be compared against this.

**Memory:** about 8·N² bytes per vector, with the Davidson subspace capped by `BUDGET_GIB`. At
N=10,000 that is 0.8 GB per vector, ≈40–50 GiB peak.

**Time:** single-node runtime at N≥7,000 is not yet measured. Read the first `davidson_s` values
in the status output before extending sizes.

## 3. Checking in later

Everything runs under `nohup` with PID files, so you can disconnect freely.

```bash
ssh smu_server 'cd /home/hclau/quantum_chemistry_main && bash scripts/server/status_n2_d2h_no.sh && bash scripts/server/status_2fe2s_product_space.sh'
```

To stop a campaign, `kill <PID>` from the `*.pid` files. Completed steps survive and resume.
None of these outputs is a certified record. Promotion still goes through the existing gates.
