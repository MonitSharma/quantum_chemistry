# Main promotion gate

Development work may enter `main` only when all applicable evidence is present:

1. Exact input hashes are frozen.
2. Execution commit and environment are recorded.
3. Important artifacts are persisted, including wavefunction data where needed.
4. Independent scientific replay is performed.
5. Numerical validation passes in the declared environment.
6. Tests pass, with environment failures separated from scientific failures.
7. Interpretation and variational/nonvariational labels are correct.
8. Resource ledger is complete.
9. Provenance has no unresolved ambiguity.
10. Documentation is complete and the result is worth stabilizing.

Important negative results may be promoted when they establish a reproducible
final finding. Exploratory partial integrations remain on `development`.
