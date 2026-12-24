"""Syntax check, quote and emulator run of the error-detected circuit. Real hardware is refused."""
import argparse
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from encoded_circuit import decode

ALLOWED = ("Helios-1SC", "Helios-1E")  # never add Helios-1 here


def to_qir(c):
    """Already native; no optimiser is run, so the check structure is kept."""
    import pyqir
    from pytket.qir import QIRFormat, QIRProfile, pytket_to_qir
    s = pytket_to_qir(c, qir_format=QIRFormat.STRING, profile=QIRProfile.BASE)
    s = "\n".join(x for x in s.splitlines() if "declare i1 @__quantum__qis__read_result__body(ptr)" not in x) + "\n"
    return pyqir.Module.from_ir(pyqir.Context(), s).bitcode


def parse(text, nd, nc):
    """Strict reader: every shot must hold each label once; an exact repeat of the first shot at the start of a later chunk is dropped."""
    chunks, dropped = [], 0
    for part in text.split("HEADER\tschema_id")[1:]:
        rec = re.findall(r"OUTPUT\t(?:RESULT|INT)\t([01])\t([dec])\[(\d+)\]", part)
        assert len(rec) == part.count("OUTPUT\t") and len(rec) % (nd + nc) == 0, "unrecognised or incomplete records"
        shots = []
        for k in range(0, len(rec), nd + nc):
            m = {(r, int(i)): int(v) for v, r, i in rec[k:k + nd + nc]}
            assert len(m) == nd + nc, "repeated or missing labels"
            shots.append([m["d", i] for i in range(nd // 2)] + [m["e", i] for i in range(nd - nd // 2)] + [m["c", i] for i in range(nc)])
        if chunks and shots and shots[0] == chunks[0][0]:
            shots, dropped = shots[1:], dropped + 1
        chunks.append(shots)
    out = np.array([x for c in chunks for x in c], int)
    return out[:, :nd], out[:, nd:], dict(shots=len(out), chunk_sizes=[len(c) for c in chunks], repeated_first_shots_dropped=dropped)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--circuit", type=Path, required=True)
    p.add_argument("--device", required=True, choices=ALLOWED)
    p.add_argument("--shots", type=int, required=True)
    p.add_argument("--max-cost", type=float, required=True)
    p.add_argument("--chi", type=int, default=128)
    p.add_argument("--timeout", type=int, default=20000)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--harvest", action="store_true")
    p.add_argument("--ideal", action="store_true", help="emulator without noise")
    a = p.parse_args()
    assert a.device in ALLOWED
    import qnexus as qnx
    from pytket import Circuit
    from quantinuum_schemas.models import emulator_config as ec
    d = json.loads(a.circuit.read_text())
    inf = d["info"]
    project = qnx.projects.get_or_create(name="qat-fe4s4-spsci-preflight")
    if a.harvest:
        r = json.loads(a.out.read_text())
        assert r["circuit_sha256"] == inf["sha256"] and r["shots"] == a.shots and r["device"] == a.device
        job = qnx.jobs.get(id=r["job_id"])
    else:
        assert not a.out.exists(), "already recorded; use --harvest"
        code = to_qir(Circuit.from_dict(d["circuit"]))
        cfg = qnx.models.HeliosConfig(system_name=a.device) if a.device == "Helios-1SC" else qnx.models.HeliosConfig(
            system_name=a.device, emulator_config=qnx.models.HeliosEmulatorConfig(
                simulator=ec.MatrixProductStateSimulator(backend="auto", precision=64, chi=a.chi),
                error_model=ec.NoErrorModel() if a.ideal else ec.QSystemErrorModel(), runtime=qnx.models.HeliosRuntime()))
        tag = f"fe4s4_enc_{a.device}_{a.shots}_{int(time.time())}"
        ref = qnx.qir.upload(qir=code, name=tag, project=project)
        job = qnx.start_execute_job(programs=[ref], n_shots=[a.shots], n_qubits=[inf["n_qubits"]], max_cost=[a.max_cost], backend_config=cfg,
                                    name=tag, project=project, target_region="us")
        r = dict(utc=datetime.now(timezone.utc).isoformat(), device=a.device, real_hardware=False, noise=not a.ideal, shots=a.shots, max_cost=a.max_cost,
                 chi=a.chi if a.device == "Helios-1E" else None, job_id=str(job.id), circuit_sha256=inf["sha256"],
                 qir_sha256=hashlib.sha256(code).hexdigest())
        a.out.write_text(json.dumps(r, indent=1))
        print("job", job.id, flush=True)
    qnx.jobs.wait_for(job, timeout=a.timeout)
    r.update(status=str(qnx.jobs.status(job).status), cost_hqc=float(qnx.jobs.cost(job)))
    a.out.write_text(json.dumps(r, indent=1))
    if a.device == "Helios-1E":
        text = qnx.jobs.results(job)[0].download_result().results
        a.out.with_suffix(".raw.txt").write_text(text)
        D, C, r["parsed"] = parse(text, inf["k"] + 2, inf["ncat"] + 2)
        w, ch = decode(D, C, inf["k"])
        ok = ch.all(1)
        num = (w[:, :36].sum(1) == 27) & (w[:, 36:].sum(1) == 27)
        pw = 1 << np.arange(36, dtype=np.int64)
        for name, keep in (("accepted_valid", ok & num), ("number_only", num)):
            np.savez(a.out.with_name(f"{a.out.stem}_{name}.npz"), alphas=w[keep][:, :36] @ pw, betas=w[keep][:, 36:] @ pw, counts=np.ones(keep.sum(), int))
        r.update(total=len(w), passed_ghz=int(ch[:, 0].sum()), passed_cat=int(ch[:, 1].sum()), passed_X=int(ch[:, 2].sum()), passed_Z=int(ch[:, 3].sum()),
                 accepted=int(ok.sum()), accepted_right_number=int((ok & num).sum()), right_number=int(num.sum()))
        a.out.write_text(json.dumps(r, indent=1))
    print(json.dumps(r), flush=True)


if __name__ == "__main__":
    main()
