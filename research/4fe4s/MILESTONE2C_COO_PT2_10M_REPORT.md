# Milestone 2c: Core-Optimized Orbitals (`arXiv:2605.22977`) & Selected-Space PT2 Scaling to $d = 1.024 \times 10^7$ on $[\mathrm{4Fe\text{--}4S}]$ CAS(54e,36o)

**Date:** 2026-11-27  
**System:** $[\mathrm{4Fe\text{--}4S}]$ CAS(54e,36o) [72 qubits], pinned live QAT FCIDUMP (`4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53`, $E_{\mathrm{core}} = 0$, $N_\alpha = N_\beta = 27$).  
**Provenance Lane:** `oracle` orbital-prep (P2b split-localized natural orbitals derive from Lane A DMRG 1-RDM; COO warm-starts orthogonally from P2b); zero quantum hardware/emulator spend (`0 HQC`, `0` QPU).  
**Status:** Complete, **12/12 persisted state checkpoints** ($K \in \{512, 1024, 2048, 3200\}$, $d = 2.62 \times 10^5 \to 1.024 \times 10^7$) independently replayed PASS directly from pinned QAT FCIDUMP + orthogonal $U$ (`max|Delta E| = 2.27e-13 Eh`, `delta_S2 = 0.0`, `max resid = 4.63e-8 Eh`).

---

## 1. Exact Core-Optimized Orbitals (COO) Optimization on $[\mathrm{4Fe\text{--}4S}]$

Starting from the orthogonal P2b split-localized natural orbital basis (`results/fe4s4_p2_p3_20261007T025837Z/p2_split_no_basis.npz`, `orth_maxdev = 4.22e-15`), we executed 4 macro-cycles of exact Core-Optimized Orbitals (`arXiv:2605.22977`, `scripts/fe4s4_swarm/run_coo_pt2_4fe4s.py`) at compact core size $K_{\mathrm{core}} = 64$ ($d_{\mathrm{core}} = 4,096$), alternating exact projected CI solves, exact analytical generalized-Fock orbital gradients $g_{pq} = 2(F_{pq} - F_{qp})$ (verified to $< 10^{-6}$ against central finite differences in `tests/test_fe4s4_swarm_coo.py`), and orthogonal matrix-exponential backtracking updates $U \leftarrow U \exp(-\alpha g)$:

| Cycle | $K_{\mathrm{core}}$ | $E_{\mathrm{before}}$ (Eh) | $E_{\mathrm{after}}$ (Eh) | Cycle Gain (mEh) | $\|g\|_F$ | Accepted Steps | $\langle \hat{S}^2 \rangle$ | $\max |U^\top U - I|$ | Wall (s) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 64 | $-327.00174456$ | $-327.05896140$ | **$-57.217$** | `4.061e-01` | 8 | 8.9447 | `4.11e-15` | 373.8 |
| 1 | 64 | $-327.06653746$ | $-327.08177346$ | **$-15.236$** | `1.818e-01` | 8 | 8.9293 | `3.77e-15` | 331.6 |
| 2 | 64 | $-327.08247298$ | $-327.09079454$ | **$-8.322$** | `1.387e-01` | 8 | 8.9328 | `4.11e-15` | 329.5 |
| 3 | 64 | $-327.09147552$ | $-327.09579954$ | **$-4.324$** | `8.439e-02` | 8 | 8.9304 | `4.00e-15` | 345.9 |

- **Total $K=64$ ($d=4,096$) COO variational lowering:** **$-94.055\ \mathrm{mE_h}$** ($-327.001745 \to -327.095800\ \mathrm{E_h}$), already beating BS-UHF ($-327.080917\ \mathrm{E_h}$) by $14.9\ \mathrm{mE_h}$ in a $4,096$-determinant spatial-orbital space!
- **Gate 1 Basis Verification:** `coo_basis.npz` satisfies $\max |U_{\mathrm{COO}}^\top U_{\mathrm{COO}} - I| = 4.00 \times 10^{-15}$ and exact one-body back-rotation error $\max |U_{\mathrm{COO}} h_1^{\mathrm{COO}} U_{\mathrm{COO}}^\top - h_1^{\mathrm{QAT}}| = 5.62 \times 10^{-14}\ \mathrm{E_h}$.

---

## 2. Head-to-Head Spatial-Orbital PT2 Scaling to $d = 1.024 \times 10^7$

We benchmarked symmetric product-space PT2 ($A = B$, $d = K^2$, physical residual $\|Hc - Ec\|_2 < 5 \times 10^{-8}\ \mathrm{E_h}$, exact $\langle \hat{S}^2 \rangle$) across three strictly orthogonal orbital bases on the exact same pinned QAT Hamiltonian:
1. **`er_localized`**: Edmiston–Ruedenberg localized basis (`localized_basis.npz`, `orth = 3.89e-15`).
2. **`p2b_split_no`**: Split-localized natural orbitals (`p2_split_no_basis.npz`, `orth = 4.22e-15`).
3. **`coo_from_p2b_matched`**: COO basis with exact bijective Hungarian site-matching back to P2b (`min |<p2b|coo>|^2 = 0.8965`, `mean = 0.9799`, `scripts/fe4s4_swarm/run_coo_core_ladder.py`). *(Also preserved in `coo_pt2_summary.json` is the negative control `coo_from_p2b` seeded with unremapped P2b site labels, which stalled at $-326.9913\ \mathrm{E_h}$ at $K=3200$, demonstrating the importance of orbital-label remapping after rotation.)*

| $K$ | $d = K^2$ | `er_localized` (Eh) | `p2b_split_no` (Eh) | `coo_from_p2b_matched` (Eh) | COO vs P2b (mEh) | COO vs ER (mEh) | `coo_matched` $\langle \hat{S}^2 \rangle$ |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 64 | 4,096 | $-326.508395$ | $-326.932669$ | **$-327.078223$** | **$-145.55$** | **$-569.83$** | 8.904 |
| 128 | 16,384 | $-326.609160$ | $-327.033440$ | **$-327.095395$** | **$-61.95$** | **$-486.24$** | 8.892 |
| 256 | 65,536 | $-326.672324$ | $-327.071799$ | **$-327.104908$** | **$-33.11$** | **$-432.58$** | 8.874 |
| 512 | 262,144 | $-326.710419$ | $-327.092985$ | **$-327.112302$** | **$-19.32$** | **$-401.88$** | 8.859 |
| 1024 | 1,048,576 | $-326.730722$ | $-327.104499$ | **$-327.118169$** | **$-13.67$** | **$-387.45$** | 8.851 |
| 2048 | 4,194,304 | $-326.743904$ | $-327.112140$ | **$-327.122616$** | **$-10.48$** | **$-378.71$** | 8.844 |
| 3200 | 10,240,000 | $-326.751206$ | $-327.116372$ | **$-327.125239$** | **$-8.87$** | **$-374.03$** | 8.839 |

### Key Scientific Takeaways
1. **$10\times$–$16\times$ Determinant Compression from COO over P2b Split-NO:** At $K = 512$ ($d = 262,144$), `coo_from_p2b_matched` ($-327.112302\ \mathrm{E_h}$) already surpasses `p2b_split_no` at $K = 2048$ ($d = 4.19 \times 10^6$, $-327.112140\ \mathrm{E_h}$ — **$16\times$ larger space**). At $K = 1024$ ($d = 1.05 \times 10^6$), `coo_from_p2b_matched` ($-327.118169\ \mathrm{E_h}$) already surpasses `p2b_split_no` at $K = 3200$ ($d = 1.024 \times 10^7$, $-327.116372\ \mathrm{E_h}$ — **$10\times$ larger space**). This directly parallels our swarm's $[\mathrm{2Fe\text{--}2S}]$ COO-from-DMRG-NO result (`>2x` compression at 40 qubits) and extends it to 72 qubits and $10^7$ determinants.
2. **Massive Orbital-Basis Sensitivity ($> 374\ \mathrm{mE_h}$):** Raw ER-localized orbitals are $365$–$374\ \mathrm{mE_h}$ higher than P2b/COO at $d = 1.024 \times 10^7$ in determinant-space PT2.
3. **Spin-Contamination Wall in Unprojected Determinant Product Spaces:** Despite $d = 1.024 \times 10^7$ determinants and COO compression, unprojected $M_S = 0$ spatial product-space PT2 stays trapped in the broken-symmetry antiferromagnetic spin mixture ($\langle \hat{S}^2 \rangle = 8.76$–$8.99$, vs BS-UHF PT2 $-327.2091\ \mathrm{E_h}$ at $\langle \hat{S}^2 \rangle = 8.47$ and SU(2) DMRG singlet $-327.2396\ \mathrm{E_h}$ at $\langle \hat{S}^2 \rangle = 1.5 \times 10^{-13}$). This provides a direct quantitative proof that achieving a spin-pure variational singlet below $-327.240\ \mathrm{E_h}$ requires SU(2) spin-adapted 4-Fe-fragment reconstruction (`SqDMRG`, Milestone 3) rather than unprojected determinant expansion.

---

## 3. Independent Replay Verification & Resource Ledger

All 12 retained checkpoints (`er_localized`, `p2b_split_no`, `coo_matched` at $K \in \{512, 1024, 2048, 3200\}$) were verified directly against the pinned QAT FCIDUMP (`4ef1d575...`) and orthogonal basis matrices (`results/fe4s4_swarm/coo_pt2_v1/coo_matched_and_replay.json`):
- **Pass rate:** **12 / 12 PASS**
- **Max $|\Delta E_{\mathrm{replay}}|$:** `2.27e-13 Eh` (gate: `< 1e-8 Eh`)
- **Max $|\Delta \langle \hat{S}^2 \rangle|$:** `0.0` (exact match)
- **Max physical residual:** `4.63e-08 Eh` (gate: `< 1e-7 Eh`)
- **Basis orthogonality:** `max |U^T U - I| <= 4.22e-15`
- **Resource ledger:** `0 HQC` (`0` QPU / `0` emulator); SMU `LHC-104-070` NUMA 0 (`10` threads): `run_coo_pt2_4fe4s.py` `~4,400 s` (`5.67 GiB` peak RSS) + `run_coo_core_ladder.py` `~1,040 s` (`5.40 GiB` peak RSS).
- **Retained SMU artifacts:** `/home/hclau/swarm_runs/fe4s4/coo_pt2_v1/` (`coo_basis.npz`, `fcidump_4fe4s_coo.txt`, 12 `state_*_K*.npz` files, `coo_pt2_summary.json`, `coo_matched_and_replay.json`).
