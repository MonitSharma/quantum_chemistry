# N2 matched comparison and independent-replication protocol

## Frozen scientific objective

Test whether the 16-qubit Helios spanning sampler plus the already-selected
one-iteration S-CORE policy discovers a more useful determinant solver space
than classical proposal policies at the same active-space Hamiltonian and
solver-space allocation.

The primary response variables are fixed before further execution:

1. particle-valid shot fraction;
2. unique valid joint support;
3. recovered joint support;
4. unique-alpha times unique-beta solver dimension;
5. error against the system's exact active-space FCI reference;
6. actual HQC;
7. across-execution error variance, estimated only after independent
   replications exist.

The recovery policy remains HF initialization, one iteration, no cap and
recovery seed 0. No iteration or prefix may be selected after inspecting its
energy.

## Independent execution identity

`run_n2_spanning_helios.py` accepts `--replication-id`. A safe ID creates an
independent manifest namespace, raw-sample filename and Nexus job name. The
existing primary records retain their old keys. For example,
`--replication-id independent-02` uses:

- `ideal_500__rep_independent-02`;
- `noisy_500__rep_independent-02`.

The normal duplicate guard applies inside each namespace. A noisy replication
is refused unless the matching same-shot ideal replication completed with the
requested shot count and 100% particle-sector validity. An ID is not a retry
switch and must never be used to bypass a protected record.

## Predeclared nested response curve

For every completed 2,000-shot execution, analyze prefixes of exactly 100, 500
and 2,000 shots in acquisition order. A 500-shot execution contributes the
100- and 500-shot prefixes only. Prefixes from one stream are correlated and
must not be described as independent jobs or used to estimate run-to-run
variance.

The local analyzer verifies the manifest and raw-sample hashes, then evaluates
postselection and the frozen S-CORE policy. Each classical comparator gets the
exact `(n_unique_alpha, n_unique_beta)` shape of that quantum view:

```bash
ANALYSIS=/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/R3p0000/gaopt_seed1234/retained_mps_analysis

.venv-qtm/bin/python chemistry/reduced/compare_sampling_baselines.py \
  --system "$ANALYSIS/n2_16q.npz" \
  --quantum-manifest "$ANALYSIS/helios_16q_spanning/HELIOS_16Q_MANIFEST.json" \
  --quantum-stages ideal_500 noisy_500 \
  --prefix-shots 100 500 2000 \
  --random-seeds 0 1 2 3 4 5 6 7 8 9 \
  --output results/n2_matched_comparison/N2_MATCHED_COMPARISON.json \
  --summary results/n2_matched_comparison/N2_MATCHED_COMPARISON.md
```

The deployable classical policies are uniform valid determinants,
HF-connected random determinants and Hamiltonian-diagonal selected CI. The
FCI-coefficient ranking is retained only as a non-deployable oracle bound.

The validated retained MPS belongs to the full CAS(14e,28o), while the live
Helios samples belong to CAS(8e,8o). It is scientifically invalid to place
those rows in this matched table. A true MPS row requires a reduced
CAS(8e,8o) MPS made in the exact frozen orbital basis.

## Paid commands, gated by the central HQC ledger

The following are templates, not blanket instructions to submit. Run
Helios-1SC first, reconcile the central ledger, and keep the proposed maximum
under 5,000 HQC per job and the campaign total under its charter.

```bash
# Cost only
.venv-qtm/bin/python chemistry/sqd/run_n2_spanning_helios.py \
  --analysis-dir "$ANALYSIS" --stage cost --shots 2000 \
  --max-total-cost 5000

# Matched independent ideal execution
.venv-qtm/bin/python chemistry/sqd/run_n2_spanning_helios.py \
  --analysis-dir "$ANALYSIS" --stage ideal --shots 2000 \
  --replication-id independent-02 --score-iters 1 \
  --max-total-cost 5000 --wait

# Allowed only after the matching ideal record passes
.venv-qtm/bin/python chemistry/sqd/run_n2_spanning_helios.py \
  --analysis-dir "$ANALYSIS" --stage noisy --shots 2000 \
  --replication-id independent-02 --score-iters 1 \
  --max-total-cost 5000 --wait
```

## Interpretation gate

The noisy-support mechanism is replicated only if an independently named
ideal/noisy pair shows the same directional support benefit without changing
the frozen recovery policy. A shot-response claim additionally requires error
and support to be reported at every predeclared prefix, including adverse
points. Variance remains “not estimable” until at least two independent
executions exist for the same mode and shot count.
