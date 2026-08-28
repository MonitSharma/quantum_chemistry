# Residual Phase 2 final report

Status: **CLASSICAL/OFFLINE CAMPAIGN COMPLETE; PROVIDER NO-GO**

## Scope and provenance

- Campaign start development head: `ef43f0604b33e53578cf45660ae77f32d9cd94b2`.
- Final local development head before this report: `50123c2`.
- 2Fe residual execution SHA: `4914e24d1f59bf4438e2339509961092f47ab21a`.
- 2Fe determinant-level rerun execution SHA: `cd644a2b13361b2fd9a18532455c9eeb8021f572`.
- 4Fe residual execution SHA recorded in output: `2e3daebfac217b0acf71787247c1c226e9fd21cb`.
- Scientific overnight execution SHA: `19f2b8b6ccc38d1c92918dfd47fd1dcb665406ef`.
- Test-audit SHA: `31837f78744f24a6574218723ec1ee345452e77b`.
- QAT snapshot: `e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1`.
- Provider calls, emulator HQCs, and physical HQCs: `0`, `0`, `0`.

The active inputs are hash-linked to the live QAT FCIDUMPs: 2Fe `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`; 4Fe `6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af`.

## 2Fe2S

The Phase-0 + orbital-optimization reproduction produced `-116.57890503641825 Eh` with 53,158 determinants. Strict projected-space redial passed with residual norm `1.3786e-13`; independent replay agrees within floating-point error. This is converged for the frozen selected space, not a global full-Hilbert-space convergence claim. The historical pilot value `-116.52766829291882 Eh` was improved by `51.237 mHa`.

The completed scaling run used cores `K={50,100,250,3834,7896,23954,44798}`, budgets `{100,250,500,1000}`, and multireference EN/PT2, HCI-like, and random-connected controls. It generated up to 38,891,996 unique external candidates. Total wall time was `59062.60 s` (16.41 h). The best recorded value was:

`K=44798`, `B=1000`, multireference EN/PT2: `-116.57910389491774 Eh`.

This is `0.198858 mHa` lower than the certified OrbOpt baseline. It remains `26.321 mHa` above the QAT HCI reference `-116.605425 Eh` and `25.579 mHa` above the QAT HI-VQE reference `-116.6046821 Eh`. Because the scaling JSON contains aggregate energies but not the selected determinant lists or coefficient vectors for each enlarged space, this result is a completed numerical output and consistency-checked record, but not an independently replayed selected-space certificate. The full determinant-level replay requirement therefore remains an artifact limitation.

A bounded determinant-level rerun was subsequently completed for `K={50,100,250}`, budgets `{100,250,500,1000}`, and the same three methods (36 cases total). The runner persisted each determinant list, coefficient vector, basis hash, residual, and artifact SHA. The independent replay auditor returned `PASS` for all 36 cases: reported energies matched replay Rayleigh quotients, basis/file hashes matched, and replay residuals remained below `1.3e-13`. The best bounded certified rerun value was `-116.41724510851743 Eh` at `K=250`, `B=1000`, HCI-like selection, basis size 1250. This bounded rerun is artifact-complete; it does not supersede the deeper aggregate-only result above.

The residual route is **PROMISING as a classical diagnostic at small budgets**, but the late-core gains are only about `1.684 mHa` at `B=1000`; classical discovery is not a compelling quantum bottleneck under this implementation.

## 4Fe4S

The strict K10,000 compact reference is `-327.0427023211641 Eh` with residual `5.03e-13`. Prospective residual enumeration covered K=100/250/500/1000, with 6,342,114 through 52,168,236 unique candidates and EN/PT2 gains of respectively `46.774`, `27.790`, `19.181`, and `11.975 mHa` at B=1000. Candidate-generation wall times were approximately 180.27, 805.66, 990.51, and 2034.57 s. Peak RSS rose to approximately 36.4 GiB. The measured scaling is substantial but still executable on the available HPC; classification: **CLASSICAL_RESIDUAL_MODERATE**, not a demonstrated scaling bottleneck.

The external TrimCI reference remains `-327.175 Eh`, but method and scale conventions are not certified equivalent to the compact full-COO state; no external accuracy claim is made.

## Coherence and offline quantum mechanisms

For 4Fe K=100, the coherent numerator versus incoherent mixture analysis passed and classified the coherence hypothesis as `COHERENCE_HYPOTHESIS_SUPPORTED`. At B=1000, coherent C-ranking recovered 46.232 mHa versus 44.076 mHa for incoherent M-ranking; EN utility recovered 46.774 mHa. First-order sampling was classified `COHERENT_RESIDUAL_SAMPLING_PROMISING`, with mean gains of approximately 9.43/17.55/25.67/34.49 mHa for B=100/250/500/1000.

The coherent Krylov artifact is an offline sparse exact `expm_multiply` reference over a 72-qubit logical mapping; no provider compilation or hardware execution occurred. QSCI-CMP was also tested offline. These artifacts demonstrate mechanisms and controls, not hardware advantage. The previously implemented classical-mixture Givens/Jastrow circuit remains frozen as `NO_GO_RESIDUAL_GIVENS_JASTROW_V1`.

## Other required paths and gates

- QSCI-CMP: `HOLD`; no demonstrated quantum incremental advantage.
- AFQMC: deferred/not integrated; no production run claimed.
- ML: `HOLD`; no bottleneck justification for a learning accelerator.
- Provider preflight: `NO_GO` for the frozen circuit; no provider action is authorized.
- N2: numerical certification passes internally at the tested points, but 3 Å scientific accuracy is insufficient and the full curve remains on hold.
- Targeted local audit: 20 local residual/artifact tests passed; HPC audit status is `PASS` with zero external usage.

## Final scientific conclusion

The campaign found a small additional classical improvement for 2Fe2S, confirmed that coherent multireference interference is a real mechanism in the residual numerator, and did not establish a quantum advantage or a classical residual-discovery bottleneck that justifies hardware use. The best Budget-SQD target remains **2Fe2S for further classical artifact-complete work**, with 4Fe4S the stronger scaling diagnostic. The exact next action is to use the artifact-complete runner for any further bounded classical search; only reconsider provider-compatible circuit design after an offline matched-budget gate passes.

The immutable HPC result archive is `/home/hclau/quantum_chem/archives/budget_sqd_residual_phase2_20260828.tar.gz`, SHA-256 `2234524b56d7d8b4d5a22406292809cedc30e365351633aee6999fa3b328fa87`; tar readback passed.
The bounded determinant-level rerun archive is `/home/hclau/quantum_chem/archives/budget_sqd_residual_phase2_rerun_60404e2_20260828.tar.gz`, SHA-256 `38be1400feb481aa9e8e8673c83e41621155027353ffdbaf4bb27e502e8f7a60`; tar readback passed.
