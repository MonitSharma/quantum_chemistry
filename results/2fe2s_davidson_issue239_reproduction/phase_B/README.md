# 2Fe–2S Davidson Phase B

Phase B continued the frozen, independently verified Phase-A explicit CI vector using the same canonical CAS(30e,20o) FCIDUMP, pinned reproduction environment, 64 physical cores, and interleaved memory across verified NUMA nodes 0–3. It did not run DMRG or quantum hardware jobs, and Phase A remained read-only.

The run completed B64 blocks 1 and 2 (32 updates each). Block 3 made eight Davidson trajectory updates and improved residual/energy, but PySCF then reported a linearly dependent trial subspace; a fresh continuation from that saved endpoint returned zero new updates. The workflow stopped safely and preserved all checkpoints. The best endpoint passed fresh independent FCIDUMP reconstruction, direct Rayleigh/residual, norm, RDM/direct, and spin verification. The residual target `1e-8 Eh` was not reached.

B96 was not launched: B64 did not complete two consecutive stall-candidate blocks or reach the four-block cap, so the protocol condition for considering B96 was unmet.

See [`report.md`](report.md), [`summary.json`](summary.json), [`summary.csv`](summary.csv), and [`final_state.json`](final_state.json). Large CI vectors/checkpoints remain server-side and are excluded from Git.

Scripts: `scripts/run_2fe2s_davidson_phase_b.py`, `scripts/launch_2fe2s_davidson_phase_b_nohup.sh`, `scripts/status_2fe2s_davidson_phase_b.sh`, `scripts/finalize_2fe2s_davidson_phase_b.py`.
