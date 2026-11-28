#!/usr/bin/env bash
set -euo pipefail
export QC_REPO_ROOT=/home/hclau/quantum_chemistry_main
export OMP_NUM_THREADS=12
export OPENBLAS_NUM_THREADS=12
export MKL_NUM_THREADS=12
export NUMBA_NUM_THREADS=4
PY=/home/hclau/quantum_chemistry/.venv/bin/python
FCIDUMP=/home/hclau/phase0_scratch/repo/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump
COO_BASIS=/home/hclau/swarm_runs/fe2s2/m3_coo_vs_dmrg_no/basis_coo_from_dmrg_no.npz
SHOTS=/home/hclau/swarm_runs/fe2s2/m2_calib_40q_spinfree/m2_helios2e_chi_ladder_shots.npz
OUT=/home/hclau/swarm_runs/fe2s2/m4_prod_coo_hybrid_singlet
mkdir -p "$OUT"

cat > "$OUT/manifest.json" << 'EOF'
{
  "fcidump": "/home/hclau/phase0_scratch/repo/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump",
  "fcidump_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
  "norb": 20,
  "nelec": [15, 15]
}
EOF

echo "=== [$(date -Iseconds)] START M4 Production Deployable Hybrid Singlet (COO-from-DMRG-NO + Helios-2E QSystemErrorModel shots) ==="
"$PY" /home/hclau/swarm_runs/fe2s2/scripts/run_m4_production_singlet.py "$FCIDUMP" \
  --basis "$COO_BASIS" \
  --helios-shots-npz "$SHOTS" \
  --shots-key qsystem_noisy_chi128 \
  --frozen-core-orbs 10 \
  --fast-seed-dim 60000 \
  --targets 6000000,10000000 \
  --growth 3.2 \
  --max-csr-gib 14.0 \
  --basis-prep-wall-s 1254.8 \
  --helios-hqc 128.68 \
  --helios-job-ids 86a76960-811d-4604-a9d7-31cb1c679a3c \
  --out "$OUT"

echo "=== [$(date -Iseconds)] START Independent Fresh-Process PySCF Replay ==="
"$PY" /home/hclau/quantum_chemistry_main/scripts/phase0/replay_masked_vector.py \
  "$OUT/manifest.json" \
  "$OUT/fe2s2_hybrid_singlet.final.npz" \
  --out "$OUT/replay"

echo "=== [$(date -Iseconds)] M4 PRODUCTION HYBRID SINGLET + REPLAY COMPLETE ==="
