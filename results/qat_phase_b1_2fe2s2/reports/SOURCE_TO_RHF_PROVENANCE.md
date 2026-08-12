# Tracker-to-RHF provenance

The historical executable derivation is:

```text
canonical Tracker FCIDUMP
  -> PySCF tools.fcidump.to_scf(..., molpro_orbsym=False)
  -> converged Newton-RHF orbitals C (20 x 20)
  -> h1e = C.T @ h1_tracker @ C
  -> eri = ao2mo.incore.full(eri_tracker, C, compact=False)
  -> fe2s2_40q_rhf_basis.npz
```

The code is `chemistry/fe2s2/prepare_fe2s2_campaign.py`, present at historical
commit `dcd46788f8cff8078874760fb21b5f39801d293a`. The archived historical NPZ
has SHA-256 `60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba`.
The complete active space was retained; no orbital truncation occurred.
