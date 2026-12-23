"""Execute or resume the frozen 16-circuit molecular pilot on the Helios-2E emulator."""
import gzip
import hashlib
import math
import time
from pathlib import Path

import qnexus as qnx
from qnexus.exceptions import ZeroMatches

from quote import OUT, read
from helios2e_runner import assert_safe_helios_config, make_helios2e_config
from run_pathways_n2_followup import save

ARCHIVE = OUT / "helios2e"
ARCHIVE.mkdir(exist_ok=True)
LEDGER = ARCHIVE / "receipts.json"


def backend(width):
    if width == 40:
        cfg = make_helios2e_config(noisy=True, chi=128)
    else:
        cfg = qnx.models.HeliosConfig(
            system_name="Helios-2E", emulator_config=qnx.models.HeliosEmulatorConfig(
                simulator=qnx.models.StatevectorSimulator(), error_model=qnx.models.QSystemErrorModel(name="alpha"),
                runtime=qnx.models.HeliosRuntime()))
    assert_safe_helios_config(cfg)
    assert cfg.system_name == "Helios-2E"
    return cfg


def run():
    circuits = read(OUT / "pilot_quote.json")["circuits"]
    assert len(circuits) == 16 and sum(c["shots"] for c in circuits) == 12100
    ledger = read(LEDGER) if LEDGER.exists() else {}
    project = qnx.projects.get(name="qchem-bundle-a-helios1")
    for item in circuits:
        name, shots, sha = item["circuit"], item["shots"], item["qir_sha256"]
        check = read(OUT / item["receipt"])[name]
        assert sha == check["stats"]["qir_sha256"] and check["shots"] == shots
        width = check["stats"]["n_qubits"]
        cfg = backend(width)
        if name in ledger:
            assert ledger[name]["sha256"] == sha and ledger[name]["shots"] == shots
            continue
        suffix = f"{name}_{shots}_{sha[:12]}"
        prog = qnx.qir.get(project=project, name="md_sc_" + suffix)
        if hashlib.sha256(prog.download_qir()).hexdigest() != sha:
            raise ValueError("Nexus QIR hash mismatch for " + name)
        job_name = "md_2e_alpha_v1_" + suffix
        cap = math.ceil(1.08 * item["quoted_hardware_hqc"])
        try:
            job = qnx.jobs.get(name=job_name, project=project)
        except ZeroMatches:
            job = qnx.start_execute_job(programs=[prog], n_shots=[shots], n_qubits=[width],
                       max_cost=[cap], backend_config=cfg, project=project, name=job_name)
        ledger[name] = dict(job_id=str(job.id), qir_id=str(prog.id), sha256=sha, shots=shots, width=width,
                            config=cfg.model_dump(mode="json"), max_emu_hqc=cap, status="SUBMITTED")
        save(LEDGER, ledger)
        print(name, job.id, flush=True)
    while True:
        for name, row in ledger.items():
            path = ARCHIVE / (name + ".tsv.gz")
            if row.get("raw_sha256") and path.exists():
                continue
            job = qnx.jobs.get(id=row["job_id"])
            status = qnx.jobs.status(job).status.name
            if status != row["status"]:
                print(name, status, flush=True)
            row["status"] = status
            if status == "COMPLETED":
                raw = qnx.jobs.results(job)[0].download_result().results.encode("utf-8")
                tmp = path.with_suffix(".tmp")
                tmp.write_bytes(gzip.compress(raw, mtime=0))
                tmp.replace(path)
                row["raw_sha256"] = hashlib.sha256(raw).hexdigest()
                row["emulator_hqc"] = float(qnx.jobs.cost(job))
        save(LEDGER, ledger)
        if all(row["status"] in {"COMPLETED","ERROR","FAILED","CANCELLED"} for row in ledger.values()):
            return
        time.sleep(45)


if __name__ == "__main__":
    run()
