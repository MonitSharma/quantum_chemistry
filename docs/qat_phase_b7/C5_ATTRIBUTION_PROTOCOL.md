# C5 attribution protocol

`C5_DICE_TRAINING_ATTRIBUTION` is the last B7 control. It uses only the
frozen pre-sampling Dice export and canonical Hamiltonian inputs listed in
`C5_ALLOWED_INFORMATION.json`.

The source is exactly 500 determinants: HF followed by the first 499
non-HF rows in the immutable Dice coefficient-ranked CSV. No sampled G128
determinant, coefficient, energy, or overlap is read during source creation.
The source is deterministic, sector-valid, and independently replayed in its
500-dimensional dense Slater–Condon space before any G128 overlap diagnostic.

Downstream recovery is one independent `EN_TOP_B` run with anchor size 500,
target size 10,000, batch size 1,000, coefficient core 1,000, 18 workers,
and the NUMA-0 CPU contract. No K25, K50, emulator, or QPU run is allowed.
