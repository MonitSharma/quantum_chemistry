# Circuit iteration log

## Generation 0 — frozen scaffold

The original generic sinusoidal pool was retained as historical evidence. Its first support audit exposed a local simulator state-update bug; those pre-fix support conclusions are not used as scientific evidence.

## Generation 1 — source-informed graphs

ASCI rank-weighted transitions, exact HF single couplings, and normalized Hamiltonian weights were used to build four MST families. The HF-coupling MST passed the complete local promotion gate; the other families failed mainly on the 250-shot unique-support threshold.

## Generation 2 — controlled angle schedules

The hybrid graph was held fixed while bounded angle scale/transform schedules changed. The strongest schedule passed the complete local promotion gate. Selection used development seeds only.

## Generation 3 — sparse hybrid plus three edges

Adding three strongest hybrid edges did not pass the full gate. It was not promoted.

## Emulator result

Two promoted candidates were costed. Helios-1E completed smoke/discovery for both; generation_1_hf_mst completed 100-shot validation and an independent 100-shot replication. The generation_2 100-shot validation failed with provider parser error code 1000 at zero charge, so it was not retried blindly.

Decision: retain the replicated candidate as promising but do not claim general quantum advantage or physical-hardware superiority.
