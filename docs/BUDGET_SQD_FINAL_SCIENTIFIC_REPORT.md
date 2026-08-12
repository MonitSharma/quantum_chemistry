# BUDGET-SQD final scientific report

Status: **interim v3 confirmation; confirm-01 and confirm-02 terminally analyzed**  
Branch: `main`  
Candidate: `generation_2_hybrid_angle_3`  
Scientific HUGR: `82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b`

## Scope and frozen question

BUDGET-SQD tests a fixed-budget determinant-discovery workflow for the frozen
30-electron/20-spatial-orbital, 40-qubit `[2Fe-2S]` active space. Quantum
sampling proposes particle-valid determinants; an exact projected solver then
evaluates a subspace with exactly `K` unique joint determinants. The original
v2 primary endpoint was `K=100,r=10`; its physical H2-1 support limitation is
historical and remains unchanged.

Protocol v3 is a new prospective question: does the frozen candidate
reproducibly deliver positive fixed-budget utility and positive excess over the
strongest registered continuation at `K=100,r=5`, with exactly 50 shots per
independent H2-1 job? V3 does not rescue or redefine v2 `r=10`.

## Evidence currently available

### Emulator

Five successful independent generation-2 100-shot Helios-1E emulator jobs
support a candidate-specific positive fixed-budget result at the original
`K=100,r=10` setting and positive mean excess over the strongest registered
matched classical continuation. Provider failures prevent a balanced causal
claim about chemistry-informed construction.

### H2-1 v2 discovery

The 25-shot and 50-shot v2 jobs were analyzed independently. They returned 5
and 6 anchor-novel determinants, respectively, and positive `r=5` utility. Both
were support-short for `r=10`. H2-1 lifetime spend before v3 is 53.98 HQC.

### Zero-HQC v3 analysis

The new local analysis package contains 9 independent streams, 601 valid-shot
rows, 36 pairwise overlap comparisons, support-accumulation curves,
physical/emulator recurrence, prefix utility, LOO and exact five-determinant
Shapley diagnostics, HQC/shot efficiency, and eight publication figures. The
post-frozen robustness package records a direct heat-bath-style baseline, an
EN2 proposal diagnostic, deterministic search-budget curves, a 2,000-draw
random connected-set distribution, and an explicit Dice/SHCI unavailable
record.

### V3 physical confirmation

Fresh H2-1SC cost-only estimates are 21 HQC at 95% confidence for the exact
50-shot primary and 21 HQC for the optional near-zero circuit. No cost-only HQC
was charged. Confirm-01 (`ff8d886e-17a0-432e-8862-833de8ea2214`) was submitted
after the exact-name Nexus duplicate check and completed at 19.93 HQC. It
returned 33/50 particle-sector-valid shots and 9 anchor-novel determinants at
r=5. `G_Q=0.000001555531397912091 E_h` was positive, but registered excess was
`-0.00151075981952431 E_h`; the classification is
`REGISTERED_CLASSICAL_STRONGER`. This is not a provider failure and is not
retried. Confirm-02 (`374c9acb-bf59-4b4a-ba9a-9ad07a69e3a2`) then completed at
19.93 HQC with 35/50 particle-sector-valid shots and 7 anchor-novel
determinants. Its `G_Q=0.00007658183236003424 E_h` was positive, but registered
excess was `-0.0014357335185621878 E_h`; it is classified
`REGISTERED_CLASSICAL_STRONGER` and is not retried. Confirm-03
(`33844313-1560-463d-bb51-5d2730aca448`) is submitted as the final predeclared
primary slot; its result and final cost remain pending.

## Claim discipline

The package does not claim quantum advantage, computational speedup, generic
superiority to selected CI, emulator prediction of hardware, chemical accuracy,
or chemistry-design causality. H2-1 and Helios-1E are separate strata. Failed
provider jobs are technical missing observations, not negative chemistry
results. Support shortfall is not imputed as zero energy gain.

## Closeout criteria

The final version of this report will be updated only after v3 jobs are either
terminally analyzed or legitimately provider-blocked. It will report every
job-level value, support-feasibility fraction, positive-utility fraction,
registered and post-frozen comparisons, determinant-level diagnostics, exact
HQC accounting, optional-control status, pending Helios status, and the
strongest defensible claim.
