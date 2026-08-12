# Post-frozen classical robustness

The registered comparator family in `matched_classical_continuations_v3.json` is unchanged. The rows here are explicitly labelled `POST_FROZEN_ROBUSTNESS_BASELINE`.

`heat_bath_style` ranks a deterministic connected candidate pool by `max_i |H_ai c_i|` over the frozen A95 anchor eigenvector. `EN2_proposal` is a separate denominator-scaled diagnostic. Neither is called production HCI/SHCI. Dice/SHCISCF was checked in an isolated-environment context and is recorded as unavailable in `dice_attempt.json`; no SHCI result is fabricated.

The random connected-set distribution is descriptive only. The exact CPU implementation used 2,000 deterministic draws rather than the 10,000 target and records that limitation in its JSON manifest.
