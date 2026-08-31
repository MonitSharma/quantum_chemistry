# C5 G128 pre-sampling provenance audit

Status: frozen before C5 source generation.

## Boundary

The G128 construction selected `dice_path_G128_L2_A0.2` using the classical
Dice export and the canonical Hamiltonian. The construction runner is
`scripts/qat_phase_b5/run_dice_guided_training_path_screen.py`.

Allowed pre-sampling inputs are:

* `results/qat_phase_b5_2fe2s/dice/dice_top_10000.csv`, including its ordered
  determinant identities and coefficients;
* `results/qat_phase_b5_2fe2s/dice/dice_export_manifest.json`;
* the canonical FCIDUMP and canonical RHF integral NPZ;
* deterministic algorithm code and fixed parameters recorded by the runner.

The runner split the ordered Dice rows by parity (`rows[0::2]` for training,
`rows[1::2]` for held-out validation). For each training determinant it
decomposed a deterministic path of mixed-spin and same-spin double excitations.
Generator scores were the sum of squared Dice coefficients over co-occurring
paths; ties were broken by the serialized path key. The selected schedule was
then run from HF with fixed `G=128`, `L=2`, angle scales `0.15, 0.20`, and
5000 exact sparse samples per candidate. The samples were used for downstream
support/recovery only and were not part of the schedule definition.

## Information classification

| Information | C5 status | Reason |
|---|---|---|
| Dice identities/order/coefficients | allowed | present before G128 sampling and used by schedule construction |
| Dice export manifest | allowed | provenance of the classical export |
| canonical Hamiltonian/integrals | allowed | fixed pre-sampling system data |
| G128 schedule rule and fixed parameters | allowed | deterministic construction rule |
| G128 sampled determinant stream/NPZ | forbidden | generated after the sampling boundary |
| G128 500-anchor identities | forbidden | downstream sampled support |
| G128 K10 identities/coefficients/energy | forbidden | post-sampling recovery output |
| G128 K25 identities/coefficients | forbidden | later downstream output |
| C4 outcomes or post-freeze overlap analysis | forbidden | unavailable for prospective C5 construction |

C5 therefore uses a deterministic classical attribution proposal: HF plus the
first 499 non-HF rows of the frozen, coefficient-ranked Dice export. This is a
strong direct classical use of the same determinant/coefficient information
that informed G128, while excluding every sampled G128 support artifact.
