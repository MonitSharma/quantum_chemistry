# TrimCI / COO audit

Status: **upstream artifact installed; reproduction gate failed for the first bounded reference configuration; target pilot continues under explicit bounds**.

The literature describes TrimCI as a variational sparse-CI procedure that repeatedly expands a determinant space and trims it, and COO as a core-optimized orbital layer around sparse CI. The reported 4Fe4S TrimCI point near −326.9127 Eh at about 1.3×10^4 determinants makes this the highest-value classical candidate for the current weekend target.

The official upstream repository is `https://github.com/hao-zhang-quantum/TrimCI` at commit `438dafd51c1680a67cdcf85f2dd96497e004540a`, licensed MIT. It builds successfully as `trimci 0.2.0` in the campaign HPC environment with `block2`-independent C++/OpenMP support and PySCF 2.14.0 for orbital optimization. The repository documents FCIDUMP input, determinant budgets, checkpoints, and the three-phase COO workflow.

The convenience API has a reproducibility hazard: a nominal `n_dets=20` call generated a 10,001-determinant random initial pool and a 400,040-determinant pool. The campaign runner therefore uses an explicit `Config`, fixed seed, one worker, fixed initial pool, fixed core ratio, and disabled Phase 1/2 for the first reproduction/control. On the supplied upstream Fe4S4 reference FCIDUMP (SHA-256 `7d5fd209…98847`), the bounded 20-determinant attempt returned −326.152810 Eh versus the supplied −326.557423 Eh, a 404.6 mHa miss. This does not reproduce the supplied point and is not promoted as a reproduction.

The current live-QAT 4Fe4S K10k pilot uses the exact live hash `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af`, with the same explicit bounded runner. Its promotion decision will use the live-QAT reference and the declared 5/20 mHa gates; COO is kept as a separate orbital-optimization comparison.

Promotion protocol once an artifact is available:

1. K10k on current live 4Fe4S, then K10k on current live 2Fe2S.
2. Promote only if the error against the declared reference is below 5 mHa; 5–20 mHa permits one K50k confirmation; above 20 mHa permits one K50k go/no-go run.
3. Every new kernel is benchmarked at 1/4/8/18 workers. 36/72 workers require a documented scaling hypothesis.

Until the gate is passed, this lane is an evidence-backed priority, not an executed claim.
