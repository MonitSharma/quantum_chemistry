"""Run through ssh smu_server python3 - . Read only compact metadata, never load MPS."""
import hashlib
import json
import socket
from pathlib import Path

host = socket.gethostname()
if host != "LHC-104-070":
    raise RuntimeError(host)
home = Path.home()
swarm = home / "swarm_runs/n2"
main = home / "quantum_chemistry_main/results"
roots = [swarm / "m2_high_m", *main.glob("n2_*20261006T*")]
roots += [home / "quantum_chemistry_n2/results/n2_phase2", home / "quantum_chem/weekend_budget_sqd/inputs/hamiltonians/n2_ccpvdz"]
out = dict(host=host, files={}, scratch={}, logs={})
for root in roots:
    for p in root.rglob("*"):
        if p.is_symlink() or not p.is_file():
            continue
        if "scratch" in p.parts:
            parent = str(p.parent)
            entry = out["scratch"].setdefault(parent, dict(files=0, logical_bytes=0, mps_files=0))
            entry["files"] += 1
            entry["logical_bytes"] += p.stat().st_size
            entry["mps_files"] += int(".MPS." in p.name)
        elif p.suffix in (".npz", ".fcidump", ".py") or p.name in (
            "progress.json", "replay.json", "numa3.log", "run.log", "replay.log", "lane_numa2.log", "lane_numa3.log", "refined.log"
        ):
            if p.stat().st_size < 8_000_000:
                out["files"][str(p)] = hashlib.sha256(p.read_bytes()).hexdigest()
                if p.suffix == ".log" and (root == swarm / "m2_high_m" or root.parent == main):
                    out["logs"][str(p)] = [s for s in p.read_text().splitlines()
                                           if s.startswith("===") or "copied source" in s or "loaded KET" in s]
driver = swarm / "scripts/n2_high_m_campaign.py"
out["files"][str(driver)] = hashlib.sha256(driver.read_bytes()).hexdigest()
print(json.dumps(out, sort_keys=True, indent=2))
