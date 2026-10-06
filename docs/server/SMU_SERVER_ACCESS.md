# SMU server access for agents

Connection metadata is in [config/server.env.example](../../config/server.env.example). The local ignored `.env` contains the same connection fields for this checkout. These files identify the server; they do not provide authentication secrets. SSH already works from the current machine through the `smu_server` alias. Other agents running on this machine can use that alias directly.

```powershell
ssh smu_server hostname
ssh smu_server 'git -C /home/hclau/quantum_chemistry_n2 branch --show-current; git -C /home/hclau/quantum_chemistry_n2 status --short'
```

Expected hostname: `LHC-104-070`. N2 checkout: `/home/hclau/quantum_chemistry_n2`, branch `n2`. General checkout: `/home/hclau/quantum_chemistry`. N2 Python executable: `/home/hclau/quantum_chemistry/.venv/bin/python`.

## Authentication on another machine

Access requires a network route to the private address and an authorized SSH key or account authentication. A Git clone alone does not grant server access. Configure the following host entry in that machine's SSH config and use its existing authorized identity or SSH agent. Do not copy private keys into this repository.

```sshconfig
Host smu_server
    HostName 10.193.104.70
    User hclau
```

If authentication is unavailable, report the SSH error and request account provisioning. Do not invent a password or disable host-key checking. `.env` is ignored by Git and contains no password or key in this setup; repository code does not automatically load it. Use the SSH alias directly, or read the named metadata fields in your own tooling.

## Inspect before writing or launching

```bash
ssh smu_server 'hostname; git -C /home/hclau/quantum_chemistry_n2 branch --show-current; git -C /home/hclau/quantum_chemistry_n2 status --short; uptime; free -h; ps -eo pid,pcpu,pmem,etime,args --sort=-pcpu | head -20; command -v squeue; command -v numactl'
```

Use the [hardware runbook](LHC-104-070_SERVER_RUNBOOK.md) as historical context, then inspect current resources. Do not assume all 72 physical cores or approximately 503 GiB RAM are free. For long runs, use the relevant repository controller with its resource/time guards, launch under `nohup`, redirect stdout/stderr to a unique campaign log, and save `$!` to a campaign PID file. Verify the PID and initial log after launch. Never rerun an old controller merely to obtain a status report.

## Shared main checkout

New work on both programmes uses `/home/hclau/quantum_chemistry_main`, branch `main`. Programme documentation is separated into `research/n2/` and `research/2fe2s/`. This checkout shares Git history with the existing server repository. The old `2fe2s` and `n2` checkouts remain intact for existing edits, environments and absolute checkpoint paths; do not switch or clean them. Use the Python executable listed above, and inspect its dependencies for each workflow. Absolute paths embedded in archived reports describe historical runs rather than the new checkout.

## Shared main checkout

New work on both programmes uses `/home/hclau/quantum_chemistry_main`, branch `main`. Programme documentation is separated into `research/n2/` and `research/2fe2s/`. The old `2fe2s` and `n2` checkouts remain intact for existing edits, environments and absolute checkpoint paths; do not switch or clean them. Use the Python executable listed above, and inspect its dependencies for each workflow. Absolute paths in archived reports describe historical runs.

## N2 results and synchronization

- [Archived results review](../../results/reviews/20261006/N2_SERVER_RESULTS_REVIEW.md)
- [Archive manifest and server-only file inventory](../../results/reviews/20261006/N2_SERVER_ARCHIVE_MANIFEST.json)
- Latest diagnostic: `results/n2_phase2/production/directional_20261005/EXPERIMENT_GATE.json`, `GAUGE_CERTIFICATE.json`, `CAMPAIGN_STATUS.json`, and `one_site_M2500/POLISH.json` plus `independent_replay/REPLAY.json`.
- GitHub includes reports, small test inputs, source snapshots, and compressed logs. Large scratch/MPS tensors remain on the server. Decompress archived `.log.gz` files to inspect original log text; the manifest records original SHA-256 hashes.

As checked on 6 October 2026, the diagnostic stopped at its predefined gate on 5 October at 17:51 Singapore time; no N2 job was running and M3000 had not launched. The diagnostic polish is independently replayed but is not a converged replacement for the canonical headline.

Before syncing, inspect both working trees. Stage explicit result/documentation paths, commit and push `main`, then use `git pull --ff-only origin main` in the other checkout. Preserve unrelated work and compare commit IDs. Archived PID/lock files are historical artifacts and do not prove a job is live.
