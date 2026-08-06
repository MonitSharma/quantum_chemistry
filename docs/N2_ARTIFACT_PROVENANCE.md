# N2 AutoSQD artifact provenance

The 16-qubit smoke and pilot inputs use the recovered certified artifact at
`analysis/retained_mps_analysis/n2_16q.npz`. The NPZ is intentionally ignored
by Git; it must be recovered locally rather than committed to the repository.

- Source: `/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/R3p0000/gaopt_seed1234/retained_mps_analysis/n2_16q.npz`
- SHA-256: `c69163f118534117291b20edb8330348bd44a6b6a95b71ce43e90b03e678adfc`
- Active space: `(8 orbitals, (4, 4) electrons, 16 qubits)`
- `E_HF`: `-108.2223730430487 Ha`
- `E_FCI`: `-108.74939286757518 Ha`

Do not substitute the structural 56-qubit mock or the full-space 28-orbital
file with an unknown FCI reference. If this artifact is unavailable, rebuild
the reduced system from the canonical tracker FCIDUMP and record its new hash
and energies separately.
