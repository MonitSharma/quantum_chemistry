# Frozen system manifest

See `system_manifest.json` for byte, integral, orbital-basis, and orbital-ordering hashes. The canonical system is 30e/20o, sector (15,15), with 40 qubits. `canonical_2fe2s.fcidump` is generated deterministically from the frozen NPZ; the original external FCIDUMP source was not present in the checkout. The orbital-basis hash is the canonical C-order byte hash of the NPZ `mo_coeff` matrix; the ordering hash is the canonical JSON hash of explicit identity indices `[0, ..., 19]`.
