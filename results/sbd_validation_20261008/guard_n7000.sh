#!/usr/bin/env bash
# Stop the SBD validation driver (and only its descendants) if it reaches N=7000 while the
# 4Fe-4S M=3000 extension is still running, to protect the extension from memory pressure.
D=/home/hclau/sbd_validation
EXT=/home/hclau/quantum_chemistry_main/results/fe4s4_ext_p2b_20261008T045424Z/ext.pid
DRV=$(cat $D/validation.pid)
descendants() { local p; for p in $(ps -o pid= --ppid "$1"); do echo "$p"; descendants "$p"; done; }
while kill -0 "$DRV" 2>/dev/null; do
  if grep -q "SBD N=7000" $D/validation.log && kill -0 "$(cat $EXT)" 2>/dev/null; then
    pids=$(descendants "$DRV"); kill $pids "$DRV" 2>/dev/null
    echo "=== $(date -u +%FT%TZ) guard: stopped validation before N=7000 (extension still running); PIDs $DRV $pids" >> $D/validation.log
    exit 0
  fi
  sleep 30
done
