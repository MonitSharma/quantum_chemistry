# Canonical project state

`CANONICAL_STATUS.json` is the machine-readable source of truth for current state across the 2Fe-2S, N₂, and 4Fe-4S programmes. It deliberately distinguishes:

- external accepted references from project results;
- classical and quantum/hybrid external references as separate, method-labeled records;
- certified results from exploratory results;
- current live-QAT hashes from historical frozen hashes;
- programme-level N₂ state from geometry-specific Hamiltonian instances.

Run `python scripts/certification/validate_project_state.py` before changing a programme status page. The validator checks required fields, the explicit external-reference lanes, particle/spin-sector arithmetic, any available local FCIDUMP hash, and the canonical status mirrors.
