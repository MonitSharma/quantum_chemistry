# K=1000 solver remediation resource probe

**Solver/resource gate: PASS.** The historical `k1000_v1/preflight.json` HOLD remains unchanged. This result does not authorize or execute any RC-HSQD science panel.

The frozen prospective ASCI core hash matched `b5fda58727e63135567bae926624c60a11812367ebce81a79e6e3d9fd6f03f81`. On K=1000, dense Numba, dense-to-CSR, and direct connected sparse backends converged and agreed within 1e-10 Eh; explicit residuals were below 1e-9 Eh. The selected backend for a separately authorized future run is `csr_numba`.

Nested prospective supports at K=1100, 1250 (B=250), 1500, and 2000 all converged. Peak RSS was about 188 MB versus the frozen 8 GiB cap. One H_CC and one maximum H_CA/H_AA assembly are reused per stream; nested B matrices are prefix slices. Warm starts were equivalent to cold starts but did not reduce matvecs (201 either way).

Expected full-study cost is about 13.5 minutes based on measured solver/block costs plus K_C=100 feature/proposal timing scaled to K_C=1000. Conservative projection is under three hours, below the frozen 12-hour envelope. Projection details and assumptions are in `full_study_projection.json`.

No full-CAS or Tracker vector, hardware, provider, cloud service, or HPC/server job was accessed.
