"""One approved run on REAL Helios-1 hardware: 500 shots of the preflight circuit, at most 350 HQC (user approval, 24 December 2026).

The circuit, its compiled program, the shot count and the cap are fixed here. An attempt marker is written before the submission, and
the script refuses to submit again while that marker exists. `--harvest` only reads the recorded job.

Analysis fixed before the data were seen:
  1. `check_shots.py`, unchanged criteria.
  2. All valid shots, single-excitation closure, carry-over 1000, 3.0 M determinants, orbitals of `er12_400k.npz`; report E and E_P.
  3. Controls at the same size: single-determinant pool (-327.235266, no shots) and all strings (-327.236642, no shots), both already run,
     and the same shots with orbital assignments shuffled between shots at fixed electron number and orbital frequency.
  The result is reported whatever it is.
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from nexus_check import parse_shots

SHOTS, CAP = 500, 350.0
CIRCUIT_SHA = "875197332d7949fc924e7991c8fb0c5c0807ab5c591060e77335d70dcbdf059b"
COMPILED_SHA = "72eaa2e4739964a1e9ae3cb0f05e545b2fb32c9a780dca786aab812bf2e49cad"

p = argparse.ArgumentParser()
p.add_argument("--circuit", type=Path, required=True)
p.add_argument("--swarm", type=Path, required=True)
p.add_argument("--out", type=Path, required=True)
p.add_argument("--submit", action="store_true")
p.add_argument("--harvest", action="store_true")
p.add_argument("--timeout", type=int, default=80000)
a = p.parse_args()
sys.path.insert(0, str(a.swarm))
import qnexus as qnx  # noqa: E402

project = qnx.projects.get_or_create(name="qat-fe4s4-spsci-helios1")
if a.submit:
    from pytket import Circuit
    from run_helios_4fe4s_nexus import compile_to_qir_base_bitcode
    assert not a.out.exists(), "an attempt is already recorded; never submit twice"
    d = json.loads(a.circuit.read_text())
    code, meta = compile_to_qir_base_bitcode(Circuit.from_dict(d["circuit"]))
    assert d["info"]["sha256"] == CIRCUIT_SHA and meta["compiled_circuit_sha256"] == COMPILED_SHA, "not the tested circuit"
    r = dict(utc=datetime.now(timezone.utc).isoformat(), device="Helios-1", real_hardware=True, shots=SHOTS, max_cost=CAP,
             quoted_hqc=338.0, circuit_sha256=CIRCUIT_SHA, status="ATTEMPTED", **meta)
    ref = qnx.qir.upload(qir=code, name="fe4s4_spsci_helios1_500", project=project)
    with a.out.open("x") as f:
        f.write(json.dumps(r, indent=1))
    job = qnx.start_execute_job(programs=[ref], n_shots=[SHOTS], n_qubits=[72], max_cost=[CAP], name="fe4s4_spsci_helios1_500",
                                backend_config=qnx.models.HeliosConfig(system_name="Helios-1"), project=project, target_region="us")
    r.update(job_id=str(job.id), status="SUBMITTED")
    a.out.write_text(json.dumps(r, indent=1))
    print("submitted", job.id, qnx.jobs.status(job).status, flush=True)
if a.harvest:
    r = json.loads(a.out.read_text())
    job = qnx.jobs.get(id=r["job_id"])
    qnx.jobs.wait_for(job, timeout=a.timeout)
    st = qnx.jobs.status(job)
    r.update(status=str(st.status), cost_hqc=float(qnx.jobs.cost(job)), completed=str(getattr(st, "completed_time", None)))
    a.out.write_text(json.dumps(r, indent=1))
    text = qnx.jobs.results(job)[0].download_result().results
    a.out.with_suffix(".raw.txt").write_text(text)
    al, be, r["parsed"] = parse_shots(text)
    np.savez(a.out.with_suffix(".npz"), alphas=al, betas=be, counts=np.ones(len(al), int))
    ok = (np.bitwise_count(al.astype(np.uint64)) == 27) & (np.bitwise_count(be.astype(np.uint64)) == 27)
    np.savez(a.out.with_name(a.out.stem + "_valid.npz"), alphas=al[ok].astype(np.uint64), betas=be[ok].astype(np.uint64), raw=len(al))
    r.update(total_shots=len(al), valid_shots=int(ok.sum()))
    a.out.write_text(json.dumps(r, indent=1))
    print(json.dumps({k: r[k] for k in ("job_id", "status", "cost_hqc", "parsed", "total_shots", "valid_shots")}), flush=True)
