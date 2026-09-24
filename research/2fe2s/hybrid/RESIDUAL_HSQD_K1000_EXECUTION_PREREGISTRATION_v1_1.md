# K=1000 execution amendment v1.1 erratum

This administrative erratum supersedes only the amendment lookup schema used by the preflight driver. The first attempt found that the driver expected top-level seed keys although v1.0 nests them under `seeds`; execution stopped before core construction. All science settings, seeds, budgets, proposer versions, solver configuration, and resource gates are inherited unchanged from v1.0. Corrected implementation hashes are frozen in the accompanying JSON.
