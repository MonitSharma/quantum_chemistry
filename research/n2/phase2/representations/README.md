# N₂ representations

The current `ordering_tournament_v1` compares `none`, `fiedler`, and `gaopt`
ordering strategies on the same live FCIDUMP orbital basis. It is not yet a
full orbital-representation comparison.

The name `representation_tournament` is reserved for future certified runs
using genuinely transformed orbital bases, such as natural, localized, or
orbital-optimized orbitals. Every transformed Hamiltonian must carry an
orthogonality, invariant, inverse-transform, fixed-state energy, and SHA-256
certificate before use.
