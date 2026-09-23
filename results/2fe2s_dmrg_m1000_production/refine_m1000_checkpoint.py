#!/usr/bin/env python3
"""Continue M=1000 and converge persisted post-truncation MPS expectation."""
import hashlib, json, os, socket, time
from pathlib import Path
import numpy as np
from pyblock2.driver.core import DMRGDriver, SymmetryTypes
D = Path(__file__).resolve().parent
cfg = json.loads((D / "configuration.json").read_text())
base_path = D / "result_original_m1000.json"
base = json.loads(base_path.read_text())
fc = Path(cfg["fcidump"])
digest = hashlib.sha256(fc.read_bytes()).hexdigest()
if digest != cfg["fcidump_sha256"]:
    raise SystemExit("Hamiltonian SHA-256 mismatch")
if base.get("completed_bond_dimensions") != [500, 1000]:
    raise SystemExit("Source run is not a completed 500->1000 schedule")
scratch = D / "scratch_refinement"
if not scratch.is_dir():
    raise SystemExit("Missing isolated refinement scratch copy")
def write_json(path, payload):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n")
    os.replace(tmp, path)
driver = DMRGDriver(scratch=str(scratch), symm_type=SymmetryTypes.SU2,
                    n_threads=18, stack_mem=10_000_000_000)
try:
    driver.read_fcidump(filename=str(fc), pg="c1", iprint=0)
    h = np.asarray(driver.h1e)
    g = driver.unpack_g2e(driver.g2e, n_sites=int(driver.n_sites))
    ix = np.asarray(driver.orbital_reordering(h, g, method="fiedler"), dtype=int)
    if ix.tolist() != cfg["ordering_indices"]:
        raise RuntimeError(f"Fiedler order mismatch: {ix.tolist()}")
    h = h[np.ix_(ix, ix)]; g = g[np.ix_(ix, ix, ix, ix)]
    sym = [int(x) for x in driver.orb_sym] if driver.orb_sym is not None else None
    if sym is not None: sym = [sym[i] for i in ix]
    driver.initialize_system(n_sites=int(driver.n_sites), n_elec=int(driver.n_elec), spin=int(driver.spin), orb_sym=sym)
    mpo = driver.get_qc_mpo(h1e=h, g2e=g, ecore=float(driver.ecore), unpack_g2e=False, iprint=0)
    ket = driver.load_mps("KET", nroots=1); driver.fix_restarting_mps(ket)
    initial_checkpoint = float(np.real(driver.expectation(ket, mpo, ket, iprint=0)))
    initial_ritz = float(base["forward_stages"][-1]["sweep_history"][-1]["energy"])
    driver.copy_mps(ket, "KET_BEST")
    best_checkpoint = initial_checkpoint; best_sweep = 0
    prev_checkpoint = initial_checkpoint; prev_ritz = initial_ritz
    consecutive = 0; records = []; stable_tol = 1e-8; stable_required = 3
    maximum_additional_sweeps = 40; started = time.time()
    print(json.dumps({"event":"refinement_initialized", "initial_ritz_energy_eh":initial_ritz,
        "initial_checkpoint_expectation_eh":initial_checkpoint, "initial_ritz_minus_checkpoint_eh":initial_ritz-initial_checkpoint,
        "n_threads":18,"bond_dimension":1000,"noise":0.0,"davidson_threshold":1e-9,
        "max_additional_sweeps":maximum_additional_sweeps}), flush=True)
    for i in range(1, maximum_additional_sweeps + 1):
        t = time.perf_counter()
        driver.dmrg(mpo, ket, n_sweeps=1, bond_dims=[1000], noises=[0.0], thrds=[1e-9], tol=1e-8, iprint=1)
        dmrg_seconds = time.perf_counter() - t
        bds, dws, energies = driver.get_dmrg_results()
        es = np.asarray(energies, dtype=float)
        if es.ndim > 1: es = es[:, 0]
        ritz = float(es[-1]); dw = float(np.asarray(dws, dtype=float).ravel()[-1]) if len(dws) else None
        driver.copy_mps(ket, "KET")
        t = time.perf_counter()
        checkpoint = float(np.real(driver.expectation(ket, mpo, ket, iprint=0)))
        expectation_seconds = time.perf_counter() - t
        dritz = ritz - prev_ritz; dcheckpoint = checkpoint - prev_checkpoint
        rec = {"sweep_number":20+i,"refinement_sweep":i,"bond_dimension":1000,
            "dmrg_ritz_energy_eh":ritz,"dmrg_ritz_delta_eh":dritz,
            "saved_mps_expectation_eh":checkpoint,"saved_mps_delta_eh":dcheckpoint,
            "ritz_minus_checkpoint_eh":ritz-checkpoint,"discarded_weight":dw,
            "noise":0.0,"davidson_threshold":1e-9,"dmrg_wall_time_s":dmrg_seconds,
            "expectation_wall_time_s":expectation_seconds}
        records.append(rec)
        if checkpoint < best_checkpoint:
            driver.copy_mps(ket, "KET_BEST"); best_checkpoint = checkpoint; best_sweep = i
        consecutive = consecutive + 1 if abs(dcheckpoint) <= stable_tol else 0
        hist = {"status":"running","initial_ritz_energy_eh":initial_ritz,
            "initial_checkpoint_expectation_eh":initial_checkpoint,"stable_tolerance_eh":stable_tol,
            "stable_sweeps_required":stable_required,"consecutive_stable_sweeps":consecutive,
            "started_unix":started,"latest":rec,"sweeps":records,
            "best_checkpoint_expectation_eh":best_checkpoint,"best_checkpoint_sweep":best_sweep}
        write_json(D/"refinement_history.json", hist)
        print("REFINEMENT_SWEEP " + json.dumps(rec | {"consecutive_stable_sweeps":consecutive,
            "best_checkpoint_expectation_eh":best_checkpoint,"best_checkpoint_sweep":best_sweep}), flush=True)
        prev_ritz = ritz; prev_checkpoint = checkpoint
        if consecutive >= stable_required: break
finally:
    driver.finalize()
converged = consecutive >= stable_required; finished = time.time()
result = {"status":"complete" if converged else "not_converged","converged":converged,
    "source_result":"result_original_m1000.json","source_result_sha256":hashlib.sha256(base_path.read_bytes()).hexdigest(),
    "convergence_metric":"direct post-truncation persisted MPS expectation energy",
    "stable_tolerance_eh":stable_tol,"stable_sweeps_required":stable_required,
    "consecutive_stable_sweeps":consecutive,"initial_ritz_energy_eh":initial_ritz,
    "initial_checkpoint_expectation_eh":initial_checkpoint,"final_ritz_energy_eh":prev_ritz,
    "final_checkpoint_expectation_eh":prev_checkpoint,"best_checkpoint_expectation_eh":best_checkpoint,
    "best_checkpoint_sweep":best_sweep,"started_unix":started,"finished_unix":finished,
    "sweeps":records,"max_additional_sweeps":maximum_additional_sweeps,
    "mps_location":str(scratch)+"::KET","best_mps_location":str(scratch)+"::KET_BEST",
    "fcidump_sha256":digest,"ordering_indices":ix.tolist(),"n_threads":18,"bond_dimension":1000}
write_json(D/"refinement_result.json", result)
write_json(D/"refinement_history.json", {"status":result["status"],
    "initial_ritz_energy_eh":initial_ritz,"initial_checkpoint_expectation_eh":initial_checkpoint,
    "stable_tolerance_eh":stable_tol,"stable_sweeps_required":stable_required,
    "consecutive_stable_sweeps":consecutive,"started_unix":started,"finished_unix":finished,
    "latest":records[-1] if records else None,"sweeps":records,
    "final_checkpoint_expectation_eh":prev_checkpoint,"best_checkpoint_expectation_eh":best_checkpoint,
    "best_checkpoint_sweep":best_sweep})
summary = {"status":result["status"],"converged":converged,"convergence_metric":result["convergence_metric"],
    "convergence_tolerance_eh":stable_tol,"stable_sweeps_required":stable_required,
    "consecutive_stable_sweeps":consecutive,"started_unix":started,"finished_unix":finished,
    "hostname":socket.gethostname(),"git_sha":base.get("git_sha"),"block2":"0.5.3",
    "fcidump_sha256":digest,"ordering_indices":ix.tolist(),"n_threads":18,"bond_dimension":1000,
    "final_ritz_energy_eh":prev_ritz,"final_checkpoint_expectation_eh":prev_checkpoint,
    "best_checkpoint_expectation_eh":best_checkpoint,"best_checkpoint_sweep":best_sweep,
    "final_ritz_minus_checkpoint_eh":prev_ritz-prev_checkpoint,
    "mps_location":str(scratch)+"::KET","best_mps_location":str(scratch)+"::KET_BEST",
    "refinement_sweeps":records,"maximum_additional_sweeps":maximum_additional_sweeps}
write_json(D/"production_summary.json", summary)
print("REFINEMENT_COMPLETE " + json.dumps({"status":summary["status"],"converged":converged,
    "final_checkpoint_expectation_eh":prev_checkpoint,"best_checkpoint_expectation_eh":best_checkpoint,
    "additional_sweeps":len(records)}), flush=True)
if not converged: raise SystemExit(2)
