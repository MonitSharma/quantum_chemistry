# ML proposal audit

Status: **proposal lane; N2-first pilot only if implementation becomes reproducible**.

RCI (Transformer pairwise ranking) and PIGen-SQD (physics-informed generative configuration proposals) are plausible ways to reduce determinant-search cost. They do not replace the exact diagonalization and symmetry checks in the existing SQD pipeline. The first pilot must use N2 at three geometries (recommended 1.10, 1.50, and 3.00 Å), fixed determinant budgets, held-out seeds, duplicate accounting, and an exact live-QAT hash.

Promotion requires improvement in energy or compactness at the same budget without violating electron number, spin, or determinant uniqueness. Training leakage, checkpoint provenance, and stochastic seed must be recorded. No ML proposal is allowed to change the variational/nonvariational label of the downstream solver.
