# Table 1 — Production solver certification

| Solver | Joint determinants | Matrix-free Hx | PySCF matrix-element error | Nested monotonicity | B2 gate |
|---|---|---:|---:|---|---|
| Internal explicit-joint SCI (`solve_exact_joint_subspace`) | yes | yes, `K > 500` | covered by passing PySCF oracle tests | PASS | BLOCKED by energy accuracy |

The measured matrix-free matvec error was `0.0` on the validation instance.
The classical production gate requires a pure-classical result within 5 mHa
of live HCI; the best B2 result was 273.408 mHa above HCI.
