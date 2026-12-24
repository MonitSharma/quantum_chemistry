"""Syntax check, official price quote and small noisy emulator test of the preflight circuit. Real hardware is refused."""
import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ALLOWED = ("Helios-1SC", "Helios-1E", "Helios-2SC", "Helios-2E")  # never add Helios-1 or Helios-2 here
EMULATORS = ("Helios-1E", "Helios-2E")


def parse_shots(text, n=36):
    """Strict reader for labelled QIR output (RESULT or INT records). Every shot must hold each of the 2n labels exactly once.

    Results arrive in chunks, each opened by a schema header. Every later chunk starts with a copy of the first shot of the first
    chunk (seen on Helios-2E in November and Helios-1E in December). A copy is dropped only when it is bit-for-bit identical, so
    the caller must still compare the total with the number of shots requested.
    """
    chunks, dropped = [], 0
    for part in text.split("HEADER\tschema_id")[1:]:
        rec = re.findall(r"OUTPUT\t(?:RESULT|INT)\t([01])\t([ab])\[(\d+)\]", part)
        assert len(rec) == part.count("OUTPUT\t"), "unrecognised OUTPUT records"
        assert len(rec) % (2 * n) == 0, f"{len(rec)} records is not a whole number of shots"
        shots = []
        for k in range(0, len(rec), 2 * n):
            shot = rec[k:k + 2 * n]
            assert len({(r, i) for _, r, i in shot}) == 2 * n, f"shot {k // (2 * n)} has repeated or missing labels"
            shots.append(tuple(sum(int(v) << int(i) for v, r, i in shot if r == reg) for reg in "ab"))
        if chunks and shots and shots[0] == chunks[0][0]:
            shots, dropped = shots[1:], dropped + 1
        chunks.append(shots)
    out = np.array([x for c in chunks for x in c], np.int64)
    return out[:, 0], out[:, 1], dict(shots=len(out), chunk_sizes=[len(c) for c in chunks], repeated_first_shots_dropped=dropped)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--circuit", type=Path, required=True)
    p.add_argument("--device", required=True, choices=ALLOWED)
    p.add_argument("--shots", type=int, required=True)
    p.add_argument("--chi", type=int, default=64)
    p.add_argument("--max-cost", type=float, required=True)
    p.add_argument("--swarm", type=Path, default=Path(__file__).resolve().parent.parent)
    p.add_argument("--timeout", type=int, default=3000)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--harvest", action="store_true", help="re-read the finished job recorded in --out; submits nothing")
    a = p.parse_args()
    assert a.device in ALLOWED
    sys.path.insert(0, str(a.swarm))
    import qnexus as qnx
    from pytket import Circuit
    from quantinuum_schemas.models import emulator_config as ec
    from run_helios_4fe4s_nexus import compile_to_qir_base_bitcode

    d = json.loads(a.circuit.read_text())
    circ = Circuit.from_dict(d["circuit"])
    code, meta = compile_to_qir_base_bitcode(circ)
    print({k: v for k, v in meta.items() if "sha" not in k}, flush=True)
    qnx.context.set_active_project(qnx.projects.get_or_create(name="qat-fe4s4-spsci-preflight"))
    if a.device in EMULATORS:
        cfg = qnx.models.HeliosConfig(system_name=a.device, emulator_config=qnx.models.HeliosEmulatorConfig(
            simulator=ec.MatrixProductStateSimulator(backend="auto", precision=64, chi=a.chi),
            error_model=ec.QSystemErrorModel(), runtime=qnx.models.HeliosRuntime()))
    else:
        cfg = qnx.models.HeliosConfig(system_name=a.device)
    tag = f"fe4s4_spsci_{a.device}_{a.shots}_{int(time.time())}"
    if a.harvest:
        r = json.loads(a.out.read_text())
        assert r["circuit_sha256"] == d["info"]["sha256"] and r["shots"] == a.shots and r["device"] == a.device
        job = qnx.jobs.get(id=r["job_id"])
    else:
        ref = qnx.qir.upload(qir=code, name=tag)
        extra = dict(target_region="us") if a.device.startswith("Helios-1") else {}
        job = qnx.start_execute_job(programs=[ref], n_shots=[a.shots], n_qubits=[72], max_cost=[a.max_cost], backend_config=cfg, name=tag, **extra)
        r = dict(utc=datetime.now(timezone.utc).isoformat(), device=a.device, real_hardware=False, shots=a.shots, max_cost=a.max_cost,
                 chi=a.chi if a.device in EMULATORS else None, job_id=str(job.id), circuit_sha256=d["info"]["sha256"], **meta)
        a.out.write_text(json.dumps(r, indent=1))  # job id is on disk before waiting
        print("job", job.id, flush=True)
    qnx.jobs.wait_for(job, timeout=a.timeout)
    st = qnx.jobs.status(job)
    r["status"] = str(st.status)
    try:
        r["cost_hqc"] = float(qnx.jobs.cost(job))
    except Exception as e:
        r["cost_error"] = f"{type(e).__name__}: {e}"[:300]
    if a.device in EMULATORS:
        text = qnx.jobs.results(job)[0].download_result().results
        a.out.with_suffix(".raw.txt").write_text(text)  # keep the raw record before parsing
        al, be, pm = parse_shots(text)
        n = np.ones(len(al), int)
        if len(al) != a.shots:
            print(f"WARNING: {len(al)} shots parsed, {a.shots} requested", flush=True)
        np.savez(a.out.with_suffix(".npz"), alphas=al, betas=be, counts=n)
        ok = (np.bitwise_count(al.astype(np.uint64)) == 27) & (np.bitwise_count(be.astype(np.uint64)) == 27)
        r.update(parsed=pm, valid_shots=int(n[ok].sum()), total_shots=int(n.sum()), distinct_alpha=len(np.unique(al[ok])),
                 distinct_beta=len(np.unique(be[ok])),
                 reference_shots=int(n[(al == d["info"]["ref_alpha"]) & (be == d["info"]["ref_beta"])].sum()))
    a.out.write_text(json.dumps(r, indent=1))
    print(json.dumps(r), flush=True)


if __name__ == "__main__":
    main()
