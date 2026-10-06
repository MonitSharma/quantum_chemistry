# Shared main integration — 6 October 2026

The published 2fe2s and n2 histories were merged into main, retaining their commits and historical evidence paths. Programme-specific entry points are research/2fe2s/ and research/n2/, with README, STATUS, METHODS, RESULTS, REPRODUCE, plots and lane documentation. Shared implementations remain in chemistry/ and scripts/ to preserve imports and reproductions.

The merged canonical ledger takes the 2Fe2S and 4Fe4S records from the published 2fe2s branch and the N2 record from the published n2 branch. Generated tables and N2 plot input provenance were refreshed. No scientific convergence gate was relaxed, and the latest N2 polish is documented separately rather than promoted to an exact result.

Both GitHub Actions workflows (scientific-infrastructure.yml and gitleaks.yml) were removed at the user's request. Manual validation scripts and tests remain.

The existing server checkouts and their local edits/untracked files are preserved. A new /home/hclau/quantum_chemistry_main worktree on main is the shared checkout for subsequent N2 and 2Fe2S work. Server-only checkpoint tensors have not been moved into Git.
