#!/usr/bin/env bash
# Status of a 2Fe-2S product-space campaign. Usage: bash scripts/server/status_2fe2s_product_space.sh [CAMPAIGN_DIR]
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="${PY:-/home/hclau/quantum_chemistry/.venv/bin/python}"
C="${1:-$(ls -d "$REPO"/results/2fe2s_product_space_campaign_* 2>/dev/null | tail -1)}"
echo "campaign: $C"; date -u
for f in "$C"/stage_*.pid; do p=$(cat "$f"); kill -0 "$p" 2>/dev/null && s=RUNNING || s=stopped; echo "$(basename "$f"): PID $p $s"; done
"$PY" - "$C" <<'PY'
import json, os, sys
for st in ("stage_A", "stage_B"):
    p = os.path.join(sys.argv[1], st, "progress.json")
    if not os.path.exists(p):
        continue
    d = json.load(open(p)); print(f"{st}: {d.get('status')}  peak RSS {d.get('peak_rss_gib', 0):.1f} GiB")
    inp = d["steps"].get("input")
    if inp and "rayleigh_energy_eh" in inp:
        print(f"  input vector Rayleigh {inp['rayleigh_energy_eh']:.12f} (delta {inp['delta_vs_phase_b']:.1e})")
    for k, r in d["steps"].items():
        if "energy_eh" in r:
            print(f"  {k:16s} N={r['n_strings']:6d} E={r['energy_eh']:.10f} S2={r['s2']:.1e} "
                  f"above PhaseB {r['gap_to_phase_b_meh']:8.3f} mEh  vs HI-VQE {r['gap_to_hivqe_meh']:+8.3f} mEh  "
                  f"({r['davidson_s']:.0f}s)")
    cov = d["steps"].get("coverage")
    if cov:
        for b, c in cov.items():
            print(f"  ideal-sampling distinct strings ({b}):",
                  {s: round(v) for s, v in c["expected_distinct_vs_shots"].items()})
PY
for l in "$C"/stage_*.log; do echo "--- $(basename "$l")"; grep -v Parsing "$l" | tail -3; done
free -g | head -2
