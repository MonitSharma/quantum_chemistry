# Zenodo 10.5281/zenodo.23064186 — IBM/RIKEN broken-symmetry SQD deposit

Dataset for K. Kumar et al., *Broken-Symmetry Reference States for Sample-Based Quantum Diagonalization
with Near-DMRG Accuracy*, arXiv:2611.04496 (v1, 3 Nov 2026). Dataset creators: Kunal Kumar, Tomonori
Shirakawa, Boseong Kim, Ryo Wakizaka, Ikko Hamamura, Mitsuhisa Sato, Seiji Yunoki, Mario Motta, Hiroshi
Horii, and Yuri Kobayashi. [Zenodo source record](https://doi.org/10.5281/zenodo.23064186).

Record version v1 was published 30 Sep 2026 and modified 4 Nov 2026. The Rights field and description
name [Apache License 2.0](LICENSE-APACHE-2.0.txt). The description's hyperlink points to
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The ten Zenodo files are copied byte for byte.
[Companion code](https://github.com/kunalroy332/qcsc-prefect).

Downloaded 24 November 2026: 10 files, 75.2 MB. All 10 match Zenodo's MD5 values and the 9 data files match
`checksums.sha256`. That manifest also lists a `README.md` that the record does not contain, so verify with:

```
grep -v ' README.md$' checksums.sha256 | shasum -a 256 -c -     # macOS;  sha256sum -c on Linux
```

This file is named PROVENANCE.md, not README.md, so it does not collide with that manifest entry.

| File | What it is | Checked against |
|---|---|---|
| `fe2s2.fcidump` | 2Fe–2S CAS(30e,20o), localized basis | Orthogonal rotation from tracker FCIDUMP `bd6ef317…`, max two-electron element difference 9.9×10⁻¹⁴ Eh |
| `fe4s4_zhendongli.fcidump` | 4Fe–4S CAS(54e,36o), localized basis | Orthogonal rotation from tracker FCIDUMP `4ef1d575…`, max two-electron element difference 3.9×10⁻¹² Eh |
| `fe2s2_bsuhf.uhf.fcidump`, `fe4s4_bsuhf.uhf.fcidump` | Integrals in the BS-UHF basis | Not used; we rebuild the basis (below) |
| `*_bsuhf.summary.txt` | BS-UHF energies and fragment maps | Reproduced: −116.51269170 / ⟨S²⟩ 4.89315; −327.08091697 / 8.877004 |
| `fe2s2_ibmfez_uhf_pool_{100k,500k}.npz` | ibm_fez rows (25,945 / 130,964) | Bit order confirmed: most frequent α string is the reference |
| `fe4s4_kingston_uhf_pool.npz` | ibm_kingston rows, merged and deduplicated (1,765,772) | — |

The rotation check aligned the sorted eigenvectors of the nondegenerate one-electron matrices,
fixed the relative eigenvector signs with two-electron elements of the form `(ii|ij)`, and rotated the
entire tensor into the deposit basis. Core energies matched exactly. Maximum one-electron element
differences were 1.9×10⁻¹⁴ and 2.3×10⁻¹⁴ Eh for 2Fe–2S and 4Fe–4S, respectively. The tracker files were
the [retained 2Fe–2S benchmark](../../../results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump)
and the [pinned 4Fe–4S tracker snapshot](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/blob/e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1/data/variational-problems/hamiltonians/4fe_4s/4fe_4s_54e_36o.fcidump).

Row layout: β half then α half, big-endian; inside a half the rightmost bit is orbital 0, in the BS-UHF
canonical orbital order. Loader: `research/4fe4s/hybrid/bs_sqd_zenodo/scripts/common.py`.
Analysis: [research/4fe4s/hybrid/bs_sqd_zenodo/README.md](../../../research/4fe4s/hybrid/bs_sqd_zenodo/README.md).
