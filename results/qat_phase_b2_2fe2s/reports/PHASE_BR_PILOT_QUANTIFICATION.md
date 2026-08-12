# Phase-B-R Pilot Quantification

The historical pilot used `MAX_CYCLES = 2`, `select_cutoff = 0.005`, and
`ci_coeff_cutoff = 1e-4`, with final Cartesian spin-string dimensions of about
`3.5e4`–`3.7e4`. Its best recorded energy was `-116.399934612 Eh`.

Using the certified RHF Hamiltonian and the HF determinant, the replayed HF
energy is `-116.20581611847054 Eh`. With the historical HCI reference
`-116.605425 Eh`, the HF-to-HCI correlation energy is `-0.39960888152945984
Eh`. The pilot recovered `-0.19411849352945865 Eh`, or approximately
`48.577%` of the HF-to-HCI correlation energy.

This is a motivation for a production SCI test, not a claim about the pilot's
scientific validity or about quantum advantage.
