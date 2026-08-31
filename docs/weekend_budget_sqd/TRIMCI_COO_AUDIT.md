# TrimCI / COO audit

Status: **upstream artifact installed; bounded supplied-reference reproduction failed; no full COO reproduction claim**.

The literature describes TrimCI as a variational sparse-CI procedure and COO as a core-optimized orbital layer around sparse CI. The official upstream repository is `https://github.com/hao-zhang-quantum/TrimCI` at pinned commit `438dafd51c1680a67cdcf85f2dd96497e004540a`, and it was installed as `trimci 0.2.0` in the isolated HPC environment.

The convenience API has a reproducibility hazard: a nominal `n_dets=20` call generated a much larger random initial pool. The campaign runner therefore uses an explicit `Config`, fixed seed, one worker, fixed initial pool, fixed core ratio, and disabled Phase 1/2. On the supplied upstream Fe4S4 reference FCIDUMP, the bounded 20-determinant attempt returned -326.152810 Eh versus the supplied -326.557423 Eh, a 404.6 mHa miss. This is `REPRODUCTION_FAILED / NOT VALIDATED_AGAINST_SUPPLIED_REFERENCE` and is not promoted as a reproduction.

The current live-QAT pilots are bounded TrimCI Phase-0 plus orbital optimization. They must not be described as full three-phase COO reproductions. Numerical values are preserved; only the provenance and method labels are clarified.

## Promotion protocol

At K10k, improvement below 5 mHa stops; 5--10 mHa is a hold requiring one explicitly justified follow-up; 10--30 mHa permits K50; and above 30 mHa strongly permits K50. Promotion to K200 requires meaningful incremental K10-to-K50 improvement, a healthy late-stage slope, no numerical issues, and a documented scientific question. A large remaining absolute error is never sufficient by itself.
