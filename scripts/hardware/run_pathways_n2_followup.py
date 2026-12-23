"""Resume a fixed, hash-addressed Nexus campaign. Save receipts immediately."""
import argparse
import gzip
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import qnexus as qnx
from qnexus.exceptions import ZeroMatches

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/helios1_pathways_n2_followup"
sys.path.insert(0, str(ROOT / "scripts/fe2s2_swarm"))
from helios2e_runner import make_helios2e_config


def save(path, data):
    serialized = json.dumps(data, indent=2) + "\n"
    if path.exists() and path.read_text() == serialized:
        return
    tmp = path.with_suffix(".tmp")
    tmp.write_text(serialized)
    for attempt in range(8):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 7:
                raise
            time.sleep(0.05 * 2**attempt)


def update(args):
    designs = json.loads((OUT / (args.molecule+"_design.json")).read_text())["jobs"]
    path = OUT / (args.molecule+"_receipts.json")
    ledger = json.loads(path.read_text()) if path.exists() else {}
    project = qnx.projects.get(name="qchem-bundle-a-helios1")
    # Even if every one of the eleven smoke checks costs its full 40 credits,
    # both hardware allocations and all smoke checks together fit in 5,000.
    limit = {"fe": 650, "n2": 3900}[args.molecule]
    if args.stage == "hardware":
        for key in designs:
            for stage in ["sc", "emu"]:
                if ledger[key][stage]["status"] != "COMPLETED":
                    raise ValueError("Preflight incomplete: "+key)
            quote = ledger[key]["sc"]["cost"]
            if not math.isfinite(quote) or quote <= 0:
                raise ValueError("Missing positive syntax-check quote")
        if sum(math.ceil(ledger[k]["sc"]["cost"]*1.08) for k in designs) > limit:
            raise ValueError("Combined hardware caps exceed allocation")

    for key, design in designs.items():
        bc = (OUT / (key+".bc")).read_bytes()
        digest = hashlib.sha256(bc).hexdigest()
        assert digest == design["stats"]["qir_sha256"]
        record = ledger.setdefault(key, dict(sha256=digest, shots=design["shots"]))
        assert digest == record["sha256"] and record["shots"] == design["shots"]
        stem = f"pf1_{key}_{digest[:10]}_{design['shots']}"
        if args.stage != "check":
            try:
                qir = qnx.qir.get(name=stem, project=project)
            except ZeroMatches:
                qir = qnx.qir.upload(qir=bc, name=stem, project=project)
        stages = {"preflight": ["sc", "emu"], "hardware": ["hw"], "check": [s for s in ["sc","emu","hw"] if s in record]}[args.stage]
        for stage in stages:
            entry = record.setdefault(stage, {})
            if entry.get("status") == "COMPLETED" and (stage == "sc" or (OUT / (key+"_"+stage+".tsv.gz")).exists()):
                print(key, stage, "COMPLETED", entry["cost"], flush=True)
                continue
            name = stem+"_"+stage
            if "id" in entry:
                job = qnx.jobs.get(id=entry["id"])
            else:
                try:
                    job = qnx.jobs.get(name=name, project=project)
                except ZeroMatches:
                    if args.stage == "check":
                        continue
                    if stage == "emu":
                        cfg = make_helios2e_config(chi=128, noisy=True)
                        opts = dict(max_cost=[40])
                    else:
                        cfg = qnx.models.HeliosConfig(system_name="Helios-1SC" if stage=="sc" else "Helios-1")
                        opts = dict(target_region="us")
                        if stage == "hw":
                            entry["max_cost"] = math.ceil(record["sc"]["cost"]*1.08)
                            opts["max_cost"] = [entry["max_cost"]]
                    job = qnx.start_execute_job(programs=[qir], n_shots=[20 if stage=="emu" else design["shots"]],
                        n_qubits=[design["stats"]["n_qubits"]], backend_config=cfg, name=name, project=project, **opts)
                entry["id"] = str(job.id)
                save(path, ledger)
            status = qnx.jobs.status(job)
            entry["status"] = str(status.status).split(".")[-1]
            if entry["status"] == "COMPLETED":
                entry["cost"] = float(qnx.jobs.cost(job))
                if stage != "sc":
                    raw = qnx.jobs.results(job)[0].download_result().results
                    with gzip.open(OUT / (key+"_"+stage+".tsv.gz"),"wt",encoding="utf-8") as f:
                        f.write(raw)
            save(path, ledger)
            print(key, stage, entry, flush=True)
    return ledger

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("molecule", choices=["fe", "n2"])
    parser.add_argument("stage", choices=["preflight", "check", "hardware", "watch"])
    args = parser.parse_args()
    if args.stage != "watch":
        update(args)
    else:
        args.stage = "check"
        while True:
            ledger = update(args)
            states = [job["hw"]["status"] for job in ledger.values()]
            if all(s == "COMPLETED" for s in states):
                break
            if any(s in {"ERROR", "CANCELLED", "FAILED"} for s in states):
                raise RuntimeError(f"Hardware jobs need attention: {states}")
            time.sleep(60)
