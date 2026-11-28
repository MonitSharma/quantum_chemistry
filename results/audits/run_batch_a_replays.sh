#!/usr/bin/env bash
set -uo pipefail

PY=/home/hclau/quantum_chemistry/.venv/bin/python
SCRIPTS=/home/hclau/swarm_runs/auditor_replays/scripts
REPORTS=/home/hclau/swarm_runs/auditor_replays/reports
REPO=/home/hclau/quantum_chemistry_main
QAT_N2=$REPO/benchmarks/hamiltonians/qat_n2_ccpvdz

export OMP_NUM_THREADS=8
export OPENBLAS_NUM_THREADS=8
export MKL_NUM_THREADS=8
export NUMBA_NUM_THREADS=8
export PYTHONUNBUFFERED=1

RUN="nice -n 10 numactl --cpunodebind=3 --membind=3 $PY"
mkdir -p "$REPORTS"

echo "=== [$(date -Is)] STAGE 1A: 2Fe-2S M4 Part B2 (10M hybrid singlet) ==="
$RUN "$SCRIPTS/verify_fe2s2_m4_part_b2.py" \
  --output "$REPORTS/fe2s2_m4_part_b2_independent_verify.json" \
  && echo "PASS: fe2s2_m4_part_b2" || echo "FAIL: fe2s2_m4_part_b2"

echo "=== [$(date -Is)] STAGE 1B: 4Fe-4S M3a QRE-SCI (6 K=512 states) ==="
$RUN "$SCRIPTS/verify_fe4s4_m3a_sci.py" \
  --repo-root "$REPO" \
  --sci-dir /home/hclau/swarm_runs/fe4s4/m3_qre_sci_p2b \
  --output "$REPORTS/fe4s4_m3a_sci_independent_verify.json" \
  && echo "PASS: fe4s4_m3a_sci" || echo "FAIL: fe4s4_m3a_sci"

echo "=== [$(date -Is)] STAGE 1C: 4Fe-4S M2c COO + PT2 (12 states to K=3200) ==="
$RUN "$SCRIPTS/verify_fe4s4_m2c_coo.py" \
  --repo-root "$REPO" \
  --fe4s4-scripts "$SCRIPTS" \
  --coo-dir /home/hclau/swarm_runs/fe4s4/coo_pt2_v1 \
  --loc-basis "$REPO/research/4fe4s/prerun/results/localized_basis.npz" \
  --p2b-basis "$REPO/results/fe4s4_p2_p3_20261007T025837Z/p2_split_no_basis.npz" \
  --output "$REPORTS/fe4s4_m2c_coo_independent_verify.json" \
  && echo "PASS: fe4s4_m2c_coo" || echo "FAIL: fe4s4_m2c_coo"

echo "=== [$(date -Is)] STAGE 1D: N2 M3 Addendum (3 short-bond WP0.1 teachers) ==="
$RUN "$SCRIPTS/verify_n2_m3_addendum.py" \
  --repo-root "$REPO" \
  --manifest-dir /home/hclau/swarm_runs/n2/m3_teachers/manifests \
  --state-dir /home/hclau/swarm_runs/n2/m3_teachers/states \
  --m2-dir /home/hclau/swarm_runs/n2/m2_high_m \
  --output "$REPORTS/n2_m3_addendum_independent_verify.json" \
  && echo "PASS: n2_m3_addendum" || echo "FAIL: n2_m3_addendum"

echo "=== [$(date -Is)] STAGE 1E: N2 M4 Final (18 persisted states, 9/9 geoms) ==="
$RUN "$SCRIPTS/verify_n2_m4_part_b1.py" \
  --repo-root "$REPO" \
  --state-dir /home/hclau/swarm_runs/n2/m4_vgsqd_final/states \
  --qat-dir "$QAT_N2" \
  --output "$REPORTS/n2_m4_final_18states_independent_verify.json" \
  && echo "PASS: n2_m4_final_18states" || echo "FAIL: n2_m4_final_18states"

echo "=== [$(date -Is)] STAGE 2: N2 M2 High-M (all 9/9 geometries 0.80-3.00A) ==="
declare -A N2_SHAS=(
  ["0-80"]="c2ab2fe9fd662d6d1c1991e941ca7ff5a3c83748aab79c3a590ef51a489a98c3"
  ["0-90"]="ddb16b7935ca424452b25a69389e10380b4336a44b4c87c7425b352842b0cc14"
  ["1-00"]="6f3ad188a19bed2ef1096df80fa2bd6897f295cc00cc3bb28ec07283d2ff7e03"
  ["1-10"]="e7496ffef9b7d890cd1b496ff339125f8c0a9ef4743621ca1b63189cc1f0caf1"
  ["1-20"]="81dabcc34ae8be1492975d98e1adc18fef0f7122e1b8fb54db67cdfe0dff05b3"
  ["1-50"]="947a5413ab8b223e680bfbe5fe139411b5a1d83324921cd1939fe188beec3516"
  ["2-00"]="946fa3c8aff867deb008cd3498c940fb23f582f9478c7101ba523a327114a00a"
  ["2-50"]="9efba9861849b58319f2001a43daaeae54533aa811faad5570b44c50745b7fea"
  ["3-00"]="5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb"
)
for tag in 0-80 0-90 1-00 1-10 1-20 1-50 2-00 2-50 3-00; do
  echo "--- [$(date -Is)] N2 M2 R${tag} ---"
  $RUN "$SCRIPTS/verify_n2_m2_r200.py" \
    --run-dir "/home/hclau/swarm_runs/n2/m2_high_m/R${tag}" \
    --qat-fcidump "$QAT_N2/n2_${tag}_14e_28o.fcidump" \
    --expected-qat-sha256 "${N2_SHAS[$tag]}" \
    --threads 8 \
    --stack-gib 16 \
    --output "$REPORTS/n2_m2_R${tag}_independent_verify.json" \
    && echo "PASS: n2_m2_R${tag}" || echo "FAIL: n2_m2_R${tag}"
done

echo "=== [$(date -Is)] STAGE 3: 4Fe-4S M2b SA-3 Spin-Basin Audit (3 roots + 3x 2-RDM) ==="
$RUN "$SCRIPTS/verify_fe4s4_m2b_sa3.py" \
  --threads 8 \
  --stack-gib 24 \
  --output "$REPORTS/fe4s4_m2b_sa3_independent_verify.json" \
  && echo "PASS: fe4s4_m2b_sa3" || echo "FAIL: fe4s4_m2b_sa3"

echo "=== [$(date -Is)] BATCH A COMPLETE ==="
