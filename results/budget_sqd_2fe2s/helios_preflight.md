# Helios preflight

This is a non-submitting dry run. No paid jobs were submitted. The WSL pytket-quantinuum compile route returned `DeviceNotAvailable`; read-only QNexus discovery does list `Helios-1SC`, but its compile endpoint reports that compilation jobs are unsupported for this backend. Candidates therefore remain `BLOCKED_BACKEND_UNAVAILABLE`, not falsely marked compiled. Analytic number-preservation checks pass. Candidate hashes, gate counts, HQC estimates, and Nexus discovery evidence are in `helios_preflight.json`.
