# TrimCI / COO audit

Status: **candidate, reproduction gate open; no promoted result yet**.

The literature describes TrimCI as a variational sparse-CI procedure that repeatedly expands a determinant space and trims it, and COO as a core-optimized orbital layer around sparse CI. The reported 4Fe4S TrimCI point near −326.9127 Eh at about 1.3×10^4 determinants makes this the highest-value classical candidate for the current weekend target.

Repository audit: the frozen challenge repository contains SQD, selected-CI, reduced-system, and DMRG controls, but no verified TrimCI or COO implementation. The paper-level references do not by themselves provide an executable artifact that can be checked against the current live QAT FCIDUMP hashes. Therefore the campaign will not label an existing control as TrimCI, and will not claim reproduction until an implementation passes: exact FCIDUMP hash check, singlet-sector check, determinant-count accounting, energy-convention check, and a seeded 4Fe4S K10k smoke run.

Promotion protocol once an artifact is available:

1. K10k on current live 4Fe4S, then K10k on current live 2Fe2S.
2. Promote only if the error against the declared reference is below 5 mHa; 5–20 mHa permits one K50k confirmation; above 20 mHa permits one K50k go/no-go run.
3. Every new kernel is benchmarked at 1/4/8/18 workers. 36/72 workers require a documented scaling hypothesis.

Until the gate is passed, this lane is an evidence-backed priority, not an executed claim.
