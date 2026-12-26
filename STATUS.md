# Project status

Canonical state:
[`results/project_state/CANONICAL_STATUS.json`](results/project_state/CANONICAL_STATUS.json)

The canonical JSON is the machine-readable source of truth. Human labels are defined in
[`docs/repository/SCIENTIFIC_LABELS.md`](docs/repository/SCIENTIFIC_LABELS.md).

| System | Current state | Best project result | Label | Next |
|---|---|---:|---|---|
| 2Fe–2S | `2FE2S_CLASSICAL_VARIATIONAL_RECORD_CERTIFIED` | −116.605609120429 Ha (FCI); −116.60558238 Ha (10M hybrid) | Certified variational energy | Manuscript release (`Track A2` 40q `5.68σ` phase verified) |
| N₂ | `d2h_no_high_m_9geoms_replayed` | −108.961509747293 Ha at 3.00 Å (DMRG M6000); `D=9.5M` hybrid **below HI-VQE on 4/4 anchors** | Validated finite-M & deployable `D=9.5M` singlets (`n2_high_d_hybrid_CERT.json`) | Manuscript release (`Track C` `7,702 HQC` blueprint certified) |
| 4Fe–4S | `flagship_12_34_m3000_certified` | −327.240044494658 Ha (`12_34 M=3000`); **`20M` `all-strings` `E_P=−327.240420 Eh`**; **`Helios-1` `20M` `−327.236211 / −327.239355 Eh`** | All 8/8 workstream audits **`PASS`** (`TDVP v3 M=512` `32q/36q` complete) | QAT submission (Zenodo preprint published: `10.5281/zenodo.25650255`) |

**Permanent Real `Helios-1` Hardware Cap (`zero_new_helios1_audit.json`, `PASS`):** `30` completed jobs = **`5,073.44 HQC`** (`29` Dec 1–2 jobs = `4,736.24 HQC` + `1` Dec 24 job `baec4515-c7f4-4959-838a-9391c104fcc6` = `337.20 HQC`). **`0` new real `Helios-1` HQC** spent during the Dec 25 swarm campaign; `Helios-1E`, `Helios-2E`, `SelenePlus` (`0.0 HQC`), `Helios-1SC` quotes (`0.0 HQC`), and local calibrated Monte Carlo runs are strictly separated.

## Programme pages

- [**Zenodo Preprint (`10.5281/zenodo.25650255`)**](https://zenodo.org/records/25650255) · [**In-repo PDF (`paper.pdf`, 13 pages)**](docs/manuscript/paper.pdf) ([`paper.tex`](docs/manuscript/paper.tex) · [`references.bib`](docs/manuscript/references.bib)) · **Project webpage:** <https://monitsharma.github.io/portfolio/work/quantum-chemistry/>
- [**Manuscript (`MANUSCRIPT.md`)**](docs/manuscript/MANUSCRIPT.md) · [**Supplementary Info (`SUPPLEMENTARY_INFO.md`)**](docs/manuscript/SUPPLEMENTARY_INFO.md)
- [**`[4Fe–4S]` QAT Submission Packet**](docs/submissions/4fe4s_qat_packet.md)
- [2026 Complete Research Report](research/RESEARCH_REPORT_2026.md) · [Literature & Falsification Ledger](research/QUANTUM_COMPETITION.md) · [Quantum Tracks Roadmap](research/QUANTUM_TRACKS_ROADMAP.md)
- [2Fe–2S](research/2fe2s/STATUS.md) · [N₂](research/n2/STATUS.md) · [4Fe–4S](research/4fe4s/STATUS.md)

## Current interpretation (26 December 2026 — Zenodo Preprint & All 8/8 Audits Verified)

- **`[2Fe–2S]`** holds a certified one-sided full-space variational record (`-116.605609120429 Eh`), a deployable `10M` hybrid singlet (`-116.60558238 Eh`, `+26.74 µEh`), and the real `Helios-1` `40q` zero-ancilla phase-interference detection (`5.68σ`, `317.90 HQC`). It serves as our exact ground-truth calibration system.
- **`N₂`** passes all 9/9 geometries vs QAT HCI (`-9.5` to `-18.8 µEh`) and HI-VQE (`-64.7` to `-281.0 µEh`) with SU(2) DMRG `M=5000–6000`. Its **deployable `D=9.5M` (`max_open=12`) hybrid singlet** (`n2_high_d_hybrid_CERT.json`, `PASS`) now sits **strictly below QAT HI-VQE on ALL 4/4 primary anchors** (`1.10 Å: -42.4`, `1.50 Å: -46.7`, `2.00 Å: -30.7`, `3.00 Å: -115.3 µEh`; honest null `|X_Q| ≤ 0.008 µEh`). Early-FTQC Track C (`n2_early_ftqc_helios1e_CERT.json`, `PASS`) verified `37/37` `Helios-1SC` quotes (`7,702.0 HQC`), exact `[[8,6,2]]` / mid-circuit flag (`0.0 → 1.0`) / `56q` (`2Im = -0.782326`, `33.93σ`) proofs, and `2` `SelenePlus` (`0.0 HQC`) receipts.
- **`[4Fe–4S]`** holds our flagship balanced-fragment `12_34 M=3000` SU(2) DMRG record (`-327.24004449 Eh`, `⟨S²⟩ = 2.96×10⁻¹⁴`), a **complete audited bipartite-cut 2-site Givens EMO-DMRG ladder** (`4fe4s_emo_dmrg_CERT.json`, `PASS`: `M=250 -2.012 mEh`, `M=500 -1.234 mEh / RSS -4.94%`, `M=1000 v2 E_sw=-327.23419908 / E_ray=-327.23412737 Eh`, `-0.802 mEh` vs flagship `sw5`, `-3.735 mEh` vs `S1-EMO`), **real `Helios-1` 72q `SPSCI` `12.0M` + full 6-state `20.0M` stretch** (`4fe4s_spsci_12m_helios1_CERT.json`, `PASS`: `12M E=-327.23548354 / E_P=-327.23869465 Eh`, `10/10` shuffles `p=1/11=0.0909`; **`20M E=-327.236211 / E_P=-327.239355 Eh`**, `-1.135 mEh` vs IBM/RIKEN, `-2.495 mEh` vs PrOSCI `3M`, `+40.0 µEh` vs IBM/RIKEN `D=4000` DMRG, `3/3` shuffles; classical `all-strings` **`E_P=-327.240420 Eh`**, `-0.375 mEh` below our `M=3000` DMRG; no QA claim), `[[74,72,2]]` diagnosis, Dec 16 `370`-det control, and **complete `20q–36q` dynamics (`4fe4s_dynamics_32q36q_CERT.json`, `PASS`:** `TDVP v3 M=512` `4/4` for `32q` `S_max=5.298` and `36q` **`S_max=5.533`**, `|TDVP-TEBD|=0.19982`, opposite `Fe4` sign; v1 archived).

## Historical status

The older BUDGET-SQD campaign ledger is preserved at
[`docs/archive/legacy_budget_sqd_status.md`](docs/archive/legacy_budget_sqd_status.md).
Historical findings remain at [`docs/archive/root_legacy/FINDINGS.md`](docs/archive/root_legacy/FINDINGS.md);
current result claims live in the programme `RESULTS.md` pages.
