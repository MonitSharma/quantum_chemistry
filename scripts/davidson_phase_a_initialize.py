#!/usr/bin/env python3
"""Restartable, provenance-recording Phase A initializer for the QAT #239 run.

Uses PySCF direct_spin1's unmodified deterministic default initial guess and
Davidson implementation. The callback only writes periodic vector checkpoints.
"""
import datetime, hashlib, json, math, os, sys, time
from pathlib import Path
import numpy as np
import pyscf
from pyscf import ao2mo, fci, lib
from pyscf.tools import fcidump

EXPECTED = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"

def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""): h.update(b)
    return h.hexdigest()

def atomic_npy(path, arr):
    tmp = str(path) + ".tmp"
    with open(tmp, "wb") as f:
        np.save(f, np.asarray(arr, dtype=np.float64), allow_pickle=False)
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)

def atomic_json(path, obj):
    tmp = str(path) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=2, sort_keys=True); f.write("\n"); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)

def main():
    if len(sys.argv) != 3: raise SystemExit("usage: davidson_phase_a_initialize.py FCIDUMP OUTPUT_DIR")
    inp, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if sha(inp) != EXPECTED: raise SystemExit("FCIDUMP SHA-256 mismatch")
    threads = int(os.environ.get("OMP_NUM_THREADS", "64"))
    maxmem = int(os.environ.get("PYSCF_MAX_MEMORY", "450000"))
    maxcycle = int(os.environ.get("FCI_MAX_CYCLE", "110"))
    maxspace = int(os.environ.get("FCI_MAX_SPACE", "14"))
    lib.num_threads(threads)
    data = fcidump.read(str(inp), verbose=False)
    norb, nall, ms2 = int(data["NORB"]), int(data["NELEC"]), int(data["MS2"])
    nelec = ((nall + ms2)//2, (nall - ms2)//2)
    ecore = float(data["ECORE"])
    h1 = np.asarray(data["H1"], dtype=np.float64)
    eri = ao2mo.restore(8, np.asarray(data["H2"], dtype=np.float64), norb)
    shape = (math.comb(norb, nelec[0]), math.comb(norb, nelec[1]))
    # Resume only from this stage's last atomically saved Ritz vector.
    ckpt = out / "latest_checkpoint.npy"
    meta = out / "latest_checkpoint.json"
    startcycle = 0
    ci0 = None
    if ckpt.exists() and meta.exists():
        prior = json.loads(meta.read_text())
        ci0 = np.load(ckpt, allow_pickle=False)
        if ci0.shape != shape or ci0.dtype != np.float64: raise RuntimeError("Stage A checkpoint shape/dtype mismatch")
        startcycle = int(prior["cycle"]) + 1
        if startcycle >= maxcycle: raise RuntimeError("checkpoint already reached cycle limit; inspect files before recovery")
        print(json.dumps({"event":"resume_from_checkpoint","cycle":startcycle,"sha256":sha(ckpt)}), flush=True)
    solver = fci.direct_spin1.FCI()
    solver.max_memory, solver.max_cycle, solver.max_space = maxmem, maxcycle-startcycle, maxspace
    solver.conv_tol, solver.verbose, solver.davidson_only, solver.pspace_size = 1e-10, 5, True, 800
    started = time.time(); started_at = datetime.datetime.now(datetime.timezone.utc).isoformat(); last = {"cycle": startcycle-1}
    trajectory = out / "trajectory.jsonl"
    def callback(envs):
        cyc = int(envs["icyc"]) + startcycle
        energy = float(np.asarray(envs["e"]).reshape(-1)[0]) + ecore
        dx = float(np.asarray(envs["dx_norm"]).reshape(-1)[0])
        rec = {"cycle":cyc,"energy_eh":energy,"residual_norm_eh":dx,"elapsed_s":time.time()-started}
        with trajectory.open("a") as f: f.write(json.dumps(rec, sort_keys=True)+"\n"); f.flush(); os.fsync(f.fileno())
        last.update(rec)
        if (cyc+1) % 8 == 0:
            arr = np.asarray(envs["x0"][0], dtype=np.float64).reshape(shape)
            atomic_npy(ckpt, arr); atomic_json(meta, {**rec,"vector_sha256":sha(ckpt),"vector_path":str(ckpt)})
            print(json.dumps({"event":"checkpoint_saved",**rec,"sha256":sha(ckpt)}), flush=True)
    energy, vector = solver.kernel(h1, eri, norb, nelec, ecore=ecore, ci0=ci0, callback=callback)
    vector = np.asarray(vector, dtype=np.float64).reshape(shape)
    final = out / "fci_ritz_vector.npy"; atomic_npy(final, vector)
    h2e = fci.direct_spin1.absorb_h1e(h1, eri, norb, nelec, 0.5)
    hc = np.asarray(fci.direct_spin1.contract_2e(h2e, vector, norb, nelec), dtype=np.float64).reshape(shape)
    norm2 = float(np.vdot(vector.ravel(), vector.ravel()).real)
    electronic = float(np.vdot(vector.ravel(), hc.ravel()).real/norm2)
    rayleigh = electronic + ecore
    residual = float(np.linalg.norm((hc-electronic*vector).ravel())/np.sqrt(norm2))
    result = {"stage":"A","started_at":started_at,"ended_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"fcidump_sha256":sha(inp),"vector_path":str(final),"vector_sha256":sha(final),"vector_shape":list(shape),"norm2":norm2,"energy_kernel_eh":float(energy),"energy_rayleigh_eh":rayleigh,"residual_norm_eh":residual,"solver_converged":bool(solver.converged),"threads":lib.num_threads(),"max_memory_mb":maxmem,"max_cycle":maxcycle,"max_space":maxspace,"pspace_size":800,"resume_cycle_start":startcycle,"wall_time_s":time.time()-started}
    atomic_json(out/"fci_ritz_result.json", result)
    atomic_npy(ckpt, vector); atomic_json(meta,{"cycle":maxcycle-1,"energy_eh":rayleigh,"residual_norm_eh":residual,"vector_sha256":sha(ckpt),"vector_path":str(ckpt),"final":True})
    print(json.dumps({"event":"stage_complete",**result}, sort_keys=True), flush=True)

if __name__ == "__main__": main()
