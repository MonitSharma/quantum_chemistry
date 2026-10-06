#!/usr/bin/env bash
# Status of an N2 D2h/NO campaign. Usage: bash scripts/server/status_n2_d2h_no.sh [CAMPAIGN_DIR]
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="${PY:-/home/hclau/quantum_chemistry/.venv/bin/python}"
C="${1:-$(ls -d "$REPO"/results/n2_d2h_no_campaign_* 2>/dev/null | tail -1)}"
echo "campaign: $C"; date -u
for f in "$C"/lane_numa*.pid; do p=$(cat "$f"); kill -0 "$p" 2>/dev/null && s=RUNNING || s=stopped; echo "$(basename "$f"): PID $p $s"; done
"$PY" - "$C" <<'PY'
import glob, json, os, sys
HCI = {"0.80": -108.6659613, "0.90": -109.0626004, "1.00": -109.2323757, "1.10": -109.2811222, "1.20": -109.2685746,
       "1.50": -109.128547, "2.00": -108.9851887, "2.50": -108.9641991, "3.00": -108.9614962}
for d in sorted(glob.glob(os.path.join(sys.argv[1], "R*"))):
    p = os.path.join(d, "progress.json")
    if not os.path.exists(p):
        continue
    P = json.load(open(p)); g = f"{P['geometry_angstrom']:.2f}"
    lad = P.get("ladder", []); last = lad[-1] if lad else {}
    pol = P["stages"].get("polish"); rep = os.path.join(d, "replay.json")
    rep = json.load(open(rep)) if os.path.exists(rep) else None
    best = rep["replay_energy"] if rep else (pol or last or {}).get("energy")
    gap = f"{1e6 * (best - HCI[g]):+.1f} uHa vs HCI" if best else ""
    print(f"{g} A  {P.get('status')}: last M={last.get('M')} E={last.get('energy')}  polish={pol and pol['energy']}  "
          f"replay={rep and rep['replay_energy']}  {gap}  rss={P.get('peak_rss_gib', 0):.1f}GiB")
PY
for l in "$C"/lane_numa*.log; do echo "--- $(basename "$l")"; grep -v Parsing "$l" | tail -4; done
free -g | head -2
