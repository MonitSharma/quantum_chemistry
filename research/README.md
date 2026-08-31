# Quantinuum Challenge Research Portfolio

This directory is the research-facing map of the project. It organizes the work by scientific system while keeping the raw inputs, scripts, run manifests, and machine-readable results in their original locations. The aim is traceability: every conclusion should lead to a method, an energy, a provenance record, and a clearly stated confidence level.

## The research story

The project began with the question of whether quantum sampling could improve difficult electronic-structure calculations. The work has since developed into a staged investigation:

1. establish chemically meaningful Hamiltonians and frozen references;
2. build classical baselines and determine what is actually converged;
3. preserve enough wavefunction and provenance data for independent replay;
4. diagnose where classical representations become expensive or incomplete; and
5. use quantum resources only for a bounded, falsifiable subproblem when the classical evidence identifies a genuine opportunity.

The three systems play different roles in that program:

| System | Scientific role | Current conclusion | Next gate |
|---|---|---|---|
| [2Fe-2S](2Fe-2S/README.md) | Open-shell transition-metal benchmark and certification case | Strong classical results exist, but the current scalar FCI result is not certified without a preserved CI vector | Validation-capable checkpoint, spin/norm/trace/Rayleigh/residual audit |
| [N₂](N2/README.md) | Stretched-bond representation and convergence stress test | DMRG improves systematically with bond dimension; M=1500 is still finite and above the HCI reference | Finish evidence-led representation study before any high-memory production or hardware run |
| [4Fe-4S](4Fe-4S/README.md) | Larger active-space and quantum-resource feasibility case | Classical and reduced-space pilots are informative but not a full-system accuracy claim | Preserve comparable wavefunctions and define a scientifically justified promotion gate |

## How to read the results

All energies are in Hartree (`Eh`) unless stated otherwise. “Variational” means the reported state was evaluated in the stated finite space; it does not automatically mean the calculation is converged. “Replay certified” means an independent project-side calculation reproduced the stored energy and relevant transforms. Upstream-reported values, proxy-space values, and physical full-system values are kept distinct.

The molecule pages are narrative entry points. They link to the canonical plans, scripts, manifests, and result JSON files rather than copying large HPC artifacts. This keeps the repository usable while retaining an auditable chain back to the computation.

## Portfolio status

- Physical quantum/provider calls: **0** in the recorded campaign.
- The project is currently classical-first: quantum experiments are considered only after a diagnostic and promotion gate.
- A result is never called “converged” solely because it is lower than a public reference; convergence, provenance, and replay evidence are separate requirements.

