# 2Fe–2S retained product-space vectors, 4 November 2026

Two reruns of the Stage A truth curve (the top-N half-strings of the exact Phase-B vector,
re-diagonalized in the product space S × S) on `LHC-104-070`, launched from main@42fa85b, one
NUMA node and 18 threads each, Davidson tolerance 1×10⁻⁸. Unlike the
[6 October run](../server_campaigns_20261006/README.md), every final vector was kept and replayed.

| Run | Spin penalty | NUMA | Sizes solved | Status |
|---|---|---:|---|---|
| `2fe2s_vector_replay_20261103T201812Z_penalized` | 0.05 (as on 6 October) | 3 | natural 7,000, 10,000; canonical 3,500, 7,000 | Complete |
| `2fe2s_vector_replay_20261103T201812Z_physical` | none | 2 | natural 7,000, 10,000 | Stopped on request during canonical 3,500; replayed by hand |

The canonical sizes ran because the launcher treated an empty `CANON_A` as unset; that is fixed.
Both runs re-checked the Phase-B vector against the canonical FCIDUMP (`bd6ef317…`): Rayleigh
energy −116.60560912042874 Eh, 7×10⁻¹⁴ from the record.

## Results

Replay: `scripts/server/fe2s_replay_vector.py --pyscf`, a fresh process that rebuilds the rotated
Hamiltonian from the FCIDUMP and evaluates the stored vector with no penalty, then embeds it in
the full determinant space and re-evaluates it with PySCF in both the natural-orbital and FCIDUMP
bases. Gate (Helios Stage 1): replay within 10⁻⁸ Eh, physical projected residual < 10⁻⁷ Eh, |S²| < 10⁻⁵.

| Basis, strings | Penalty | Energy (Eh) | − HI-VQE (mEh) | ⟨S²⟩ | Physical residual (Eh) | Replay Δ | PySCF Δ | Gate |
|---|---|---:|---:|---:|---:|---:|---:|---|
| natural 7,000 | 0.05 | −116.6047286216 | −0.047 | 1.69×10⁻³ | 3.7×10⁻³ | 0 | 9×10⁻¹³ | fail |
| natural 7,000 | none | −116.6047621806 | −0.080 | 3.02×10⁻² | 8.8×10⁻⁹ | 0 | 9×10⁻¹³ | fail (spin) |
| natural 10,000 | 0.05 | −116.6054888038 | −0.807 | 2.22×10⁻⁴ | 1.3×10⁻³ | 1×10⁻¹³ | 3×10⁻¹² | fail |
| natural 10,000 | none | −116.6054906716 | −0.809 | 7.83×10⁻⁴ | 9.2×10⁻⁹ | 3×10⁻¹⁴ | 3×10⁻¹² | fail (spin) |
| canonical 3,500 | 0.05 | −116.5568854056 | +47.797 | 7.81×10⁻² | 2.6×10⁻² | 0 | 4×10⁻¹⁴ | fail |
| canonical 7,000 | 0.05 | −116.5932110747 | +11.471 | 2.17×10⁻² | 1.3×10⁻² | 4×10⁻¹⁴ | 9×10⁻¹⁴ | fail |

HI-VQE = −116.6046821 Eh. PySCF ⟨S²⟩ agrees with the product-space value to 6×10⁻¹⁴ in every case.

## What this establishes

- **The 6 October energies are reproducible and now replayable.** The penalized run reproduces
  them to 7×10⁻¹⁰ Eh (7,000) and 1.4×10⁻⁹ Eh (10,000), within the 10⁻⁵ tolerance of the original solve, and every vector now replays to 10⁻¹² Eh
  against code that shares nothing with the product-space solver.
- **Penalized vectors are not physical eigenvectors.** Their penalized residuals were below 10⁻⁸,
  but their physical projected residuals are 10⁻³–10⁻² Eh. The penalty residual must not be
  reported as solver convergence.
- **Physical solves converge but mix spin.** Without the penalty the residual reaches 9×10⁻⁹ Eh and
  the energy is 0.002–0.034 mEh lower, but ⟨S²⟩ is larger at 7,000 strings (0.030).
- **No retained state passes the singlet gate.** A same-set α × β product space is not closed under
  spin flips, so it cannot hold an exact singlet eigenvector. The HI-VQE crossing at 7,000 strings
  is an energy statement for an oracle ranking, not a singlet result; spin completion or a
  spin-adapted space is needed for that claim.
- All energies are physical Rayleigh quotients, so they remain variational upper bounds in the
  particle-number sector.

## Costs

| Run, size | Davidson wall | Peak RSS |
|---|---:|---:|
| penalized, natural 7,000 / 10,000 | 1.1 h / 3.2 h | 32 / 54 GiB |
| physical, natural 7,000 / 10,000 | 2.0 h / 5.3 h | 32 / 54 GiB |
| replay with PySCF, per vector | 12–18 min | — |

## Files

Per run: `LAUNCH_RECEIPT.json`, `stage_A/progress.json` (energies, residuals, vector SHA-256),
`stage_A/no_basis.npz` (natural orbitals and occupations) and one `stage_A/<basis>_<N>.replay.json`
per vector. The vectors themselves (0.1–0.8 GB each, `U`, `S`, `c`, energy, FCIDUMP hash) and the
logs stay on the server under `~/quantum_chemistry_main/results/` with the same directory names;
their SHA-256 hashes are in the replay records.
