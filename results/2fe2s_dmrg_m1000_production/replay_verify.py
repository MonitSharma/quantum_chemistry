#!/usr/bin/env python3
"""Fresh-process replay of KET and KET_BEST against direct MPS energies."""
import hashlib,json,time
from pathlib import Path
import numpy as np
from pyblock2.driver.core import DMRGDriver,SymmetryTypes
OUT=Path(__file__).resolve().parent
cfg=json.loads((OUT/"configuration.json").read_text()); prod=json.loads((OUT/"production_summary.json").read_text())
fc=Path(cfg["fcidump"]); digest=hashlib.sha256(fc.read_bytes()).hexdigest()
if digest!=cfg["fcidump_sha256"] or prod["fcidump_sha256"]!=digest: raise SystemExit("Hamiltonian hash mismatch")
if prod["status"]!="complete" or not prod["converged"]: raise SystemExit("Refinement is not converged")
scratch=OUT/"replay_scratch"
if not scratch.is_dir(): raise SystemExit("Replay scratch clone is missing")
driver=DMRGDriver(scratch=str(scratch),symm_type=SymmetryTypes.SU2,n_threads=18,stack_mem=10_000_000_000)
try:
    driver.read_fcidump(filename=str(fc),pg="c1",iprint=0)
    h=np.asarray(driver.h1e); g=driver.unpack_g2e(driver.g2e,n_sites=int(driver.n_sites))
    ix=np.asarray(driver.orbital_reordering(h,g,method="fiedler"),dtype=int)
    if ix.tolist()!=cfg["ordering_indices"]: raise RuntimeError(f"Fiedler order mismatch: {ix.tolist()}")
    h=h[np.ix_(ix,ix)]; g=g[np.ix_(ix,ix,ix,ix)]
    sym=[int(x) for x in driver.orb_sym] if driver.orb_sym is not None else None
    if sym is not None: sym=[sym[i] for i in ix]
    driver.initialize_system(n_sites=int(driver.n_sites),n_elec=int(driver.n_elec),spin=int(driver.spin),orb_sym=sym)
    mpo=driver.get_qc_mpo(h1e=h,g2e=g,ecore=float(driver.ecore),unpack_g2e=False,iprint=0)
    expected={"KET":prod["final_checkpoint_expectation_eh"],"KET_BEST":prod["best_checkpoint_expectation_eh"]}
    values={}
    for tag,target in expected.items():
        ket=driver.load_mps(tag,nroots=1); driver.fix_restarting_mps(ket)
        energy=float(np.real(driver.expectation(ket,mpo,ket,iprint=0))); diff=abs(energy-float(target))
        values[tag]={"expected_direct_energy_eh":target,"replayed_energy_eh":energy,
            "absolute_difference_eh":diff,"passed":diff<=1e-8}
finally: driver.finalize()
record={"status":"complete" if all(v["passed"] for v in values.values()) else "failed",
    "passed":all(v["passed"] for v in values.values()),"tolerance_eh":1e-8,"checkpoints":values,
    "hamiltonian_sha256":digest,"verified_unix":time.time(),"fresh_process":True,"optimization_rerun":False}
(OUT/"replay_verification.json").write_text(json.dumps(record,indent=2)+"\n")
print("REPLAY_RESULT "+json.dumps(record),flush=True)
if not record["passed"]: raise SystemExit("Fresh-process MPS replay failed 1e-8 Eh tolerance")
