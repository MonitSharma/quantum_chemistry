# Server campaigns, 6–7 October 2026

Evidence copied from `LHC-104-070:/home/hclau/quantum_chemistry_main/results/`:
progress, replay and launch records, logs, orbital rotations and 1-RDMs. MPS tensors,
rotated FCIDUMPs and large CI arrays stay on the server under the same directory names.
All energies are in Eh. "Replay" is the fresh-process ⟨ψ|H|ψ⟩ of the retained MPS,
rebuilt from the written FCIDUMP.

## N2 cc-pVDZ CAS(14e,28o): D2h + natural-orbital DMRG

`n2_d2h_no_campaign_20261006T034945Z` (main@04cf421, 03:49–09:17 UTC on 6 October)
and `n2_refined_no_20261006T104146Z` (main@ab46f52, the 1.50 Å rerun).

| R (Å) | Final energy | M | QAT HCI | vs HCI (µEh) | Replay Δ |
|---:|---:|---:|---:|---:|---:|
| 0.80 | −108.6659702759 | 4000 | −108.6659613 | −9.0 | −3e-13 |
| 0.90 | −109.0626133982 | 4000 | −109.0626004 | −13.0 | +1e-13 |
| 1.00 | −109.2323891319 | 4000 | −109.2323757 | −13.4 | −4e-14 |
| 1.10 | −109.2811318364 | 4000 | −109.2811222 | −9.6 | +4e-14 |
| 1.20 | −109.2685803068 | 4000 | −109.2685746 | −5.7 | +2e-13 |
| 1.50 | −109.1285628783 | 5000 | −109.1285470 | −15.9 | −4e-13 |
| 2.00 | −108.9851893105 | 4000 | −108.9851887 | −0.6 | +1e-13 |
| 2.50 | −108.9642073810 | 4000 | −108.9641991 | −8.3 | −1e-13 |
| 3.00 | −108.9615051153 | 4000 | −108.9614962 | −8.9 | −7e-14 |

Energies are after a zero-noise one-site polish, so they belong to the stored MPS. 1.50 Å
first ended at −109.1284142597 (+132.7 µEh) with natural orbitals from a canonical M = 500
state; its rerun took natural orbitals from that run's M = 4000 MPS (on a copy) and climbed
to M = 5000. M = 3000 → 4000 still lowered sweep energies by 5–21 µEh, so none of these is a
converged limit.

## 2Fe-2S CAS(30e,20o): product-space truth curve

`2fe2s_product_space_campaign_20261006T034951Z` (main@04cf421). HI-VQE = −116.6046821;
Phase B = −116.60560912042881.

| Strings per spin | Stage A, natural orbitals | vs HI-VQE (mEh) | Stage B, blind ladder | vs HI-VQE (mEh) |
|---:|---:|---:|---:|---:|
| 2,000 | −116.5856636112 | +19.018 | | |
| 3,000 | −116.5954732501 | +9.209 | | |
| 3,500 | | | −116.5951392468 | +9.543 |
| 4,000 | −116.6000949382 | +4.587 | | |
| 5,000 | −116.6026455762 | +2.037 | −116.5953264994 | +9.356 |
| 6,000 | −116.6039822657 | +0.700 | | |
| 7,000 | −116.6047286209 | **−0.047** | −116.6012855729 | +3.397 |
| 8,000 | −116.6051325989 | −0.450 | | |
| 9,000 | | | −116.6045719285 | +0.110 |
| 10,000 | −116.6054888024 | −0.807 | | |

Stage A in canonical orbitals: 3,500 strings +47.797 mEh, 7,000 strings +11.471 mEh. Both
stages read `tracker_2fe2s_30e_20o_canonical.fcidump` (SHA-256 `bd6ef317…`); Stage A's
check against the Phase-B vector energy passed (Rayleigh −116.605609120429).

**Qualifications (added 3 November 2026).**
- *Spin and residual.* These are physical Rayleigh energies, so they remain variational upper
  bounds in the particle-number sector, but none is a clean singlet: Stage A ⟨S²⟩ falls from
  0.029 (2,000 strings) to 0.0017 (7,000) and 2.2×10⁻⁴ (10,000), all above the 10⁻⁵ Helios
  readiness criterion. The stored residual is that of the spin-penalized problem; the physical
  projected residual was not recorded, and the final vectors were not kept for replay. The
  [4 November reruns](../server_campaigns_20261104/README.md) close this: penalized physical
  residuals are 1.3–3.7×10⁻³ Eh, and no retained state passes the singlet gate.
- *Oracle ranking.* Stage A ranks strings by the exact Phase-B marginal in its natural orbitals,
  so 7,000 is the first tested crossing for that ranking and basis, not a minimum for any method.
  The non-oracle Stage B ladder is still +0.110 mEh at 9,000.
- *Coverage.* The archived `progress.json` coverage step treated the two halves of a shot as
  independent draws from the pooled marginal. [`coverage_joint.json`](2fe2s_product_space_campaign_20261006T034951Z/stage_A/coverage_joint.json)
  recomputes it with each shot drawn from the joint |c(α,β)|². For this vector the change is
  below 0.1%. The larger correction is that `shots_95pct` is the shot count for seeing
  string k itself. Collecting the whole top-k set with 95% confidence (`set_shots_95pct`,
  union bound) takes about 2.5–2.8 times more: for example 1.56×10⁷ rather than 5.8×10⁶ ideal
  shots for the top 7,000 natural-orbital strings. Both are ideal sampling of the exact vector,
  not a hardware sampler.

## 4Fe-4S CAS(54e,36o): plan phase P1

`fe4s4_p1_dmrg_20261006T104151Z` (main@ab46f52). SU(2) DMRG in ER-localized orbitals,
live QAT FCIDUMP `4ef1d575…`.

| Lane | Start | M = 500 | M = 1000 | M = 2000 | Polished, replayed | Peak RSS |
|---|---|---:|---:|---:|---:|---:|
| A | random singlet | −327.2203721 | −327.2304815 | −327.2370068 | **−327.2369974** (Δ 7e-13) | 160 GiB |
| B | occupation-biased | −327.2028370 | −327.2204465 | stopped by memory gate | −327.2203028 (Δ 4e-13) | 36 GiB |

Lane A passes gate G1 (≤ −327.230 Eh, replayed, singlet): 62.0 mEh below QAT TrimCI
(−327.175) and 2.6–10.0 mEh above the published finite DMRG and TrimCI+COO values. A
three-point fit against discarded weight gives about −327.244 Eh (indicative only). Lane B
is 10 mEh higher at equal M with 18 instead of 20 open natural orbitals; the P3 check
(launched 7 October) tests whether it sits in a different spin basin.
