#!/usr/bin/env python3
"""Run exactly two M=2000 Block2 sweeps from the cloned M=1000 KET_BEST."""
import hashlib,json,os,sys,time,socket
from pathlib import Path
import numpy as np
from pyblock2.driver.core import DMRGDriver,SymmetryTypes
B=Path(__file__).resolve().parent
cfg=json.loads((B/'benchmark_config.json').read_text())
if len(sys.argv)!=4: raise SystemExit('usage: run_one_benchmark.py cores scratch output_json')
cores=int(sys.argv[1]); scratch=Path(sys.argv[2]); outfile=Path(sys.argv[3])
key=str(cores); c=cfg['configurations'][key]
if not scratch.is_dir(): raise SystemExit('cloned scratch is missing')
if int(os.environ.get('OMP_NUM_THREADS','0'))!=cores: raise SystemExit('OMP_NUM_THREADS mismatch')
if os.environ.get('MKL_NUM_THREADS')!='1' or os.environ.get('OPENBLAS_NUM_THREADS')!='1': raise SystemExit('BLAS thread limit mismatch')
fc=Path(cfg['fcidump']); fhash=hashlib.sha256(fc.read_bytes()).hexdigest()
if fhash!=cfg['fcidump_sha256']: raise SystemExit('FCIDUMP hash mismatch')
def state_hash(path,tag='KET_BEST'):
 files=sorted(path.glob(f'F.MPS.{tag}.*'))+sorted(path.glob(f'F.MPS.INFO.{tag}.*'))
 info=path/f'{tag}-mps_info.bin'
 if info.exists(): files.append(info)
 if not files: raise RuntimeError(f'No files found for {tag}')
 h=hashlib.sha256()
 for p in files: h.update(p.name.encode()); h.update(p.read_bytes())
 return h.hexdigest()
source_hash=state_hash(scratch)
started=time.time(); driver=DMRGDriver(scratch=str(scratch),symm_type=SymmetryTypes.SU2,n_threads=cores,stack_mem=20_000_000_000)
records=[]
try:
    driver.read_fcidump(filename=str(fc),pg='c1',iprint=0)
    h=np.asarray(driver.h1e); g=driver.unpack_g2e(driver.g2e,n_sites=int(driver.n_sites))
    ix=np.asarray(driver.orbital_reordering(h,g,method='fiedler'),dtype=int)
    if ix.tolist()!=cfg['ordering_indices']: raise RuntimeError('Fiedler ordering mismatch')
    if int(driver.n_sites)!=cfg['orbitals'] or int(driver.n_elec)!=cfg['electrons'] or int(driver.spin)!=cfg['spin']: raise RuntimeError('system mismatch')
    h=h[np.ix_(ix,ix)]; g=g[np.ix_(ix,ix,ix,ix)]
    sym=[int(x) for x in driver.orb_sym] if driver.orb_sym is not None else None
    if sym is not None: sym=[sym[i] for i in ix]
    driver.initialize_system(n_sites=cfg['orbitals'],n_elec=cfg['electrons'],spin=cfg['spin'],orb_sym=sym)
    mpo=driver.get_qc_mpo(h1e=h,g2e=g,ecore=float(driver.ecore),unpack_g2e=False,iprint=0)
    identity=driver.get_identity_mpo()
    ket=driver.load_mps('KET_BEST',nroots=1); driver.fix_restarting_mps(ket)
    norm=float(np.real(driver.expectation(ket,identity,ket,iprint=0)))
    numerator=float(np.real(driver.expectation(ket,mpo,ket,iprint=0)))
    initial_energy=numerator/norm
    if abs(initial_energy-cfg['source_expected_direct_energy_eh'])>1e-8: raise RuntimeError(f'Warm-start energy changed: {initial_energy}')
    driver.copy_mps(ket,'KET')
    base={'status':'running','cores':cores,'physical_cores':c['physical_cores'],'numa_nodes':c['numa_nodes'],
      'cpu_ids':c['cpu_ids'],'membind':c['membind'],'n_threads':cores,'target_M':2000,
      'source_checkpoint':'scratch_refinement::KET_BEST','source_state_hash':source_hash,
      'starting_direct_energy_eh':initial_energy,'starting_norm':norm,'fcidump_sha256':fhash,
      'ordering_indices':ix.tolist(),'block2':'0.5.3','sweeps':[],'started_unix':started}
    def save(status):
      payload=base|{'status':status,'sweeps':records,'finished_unix':time.time() if status!='running' else None}
      tmp=outfile.with_suffix('.tmp'); tmp.write_text(json.dumps(payload,indent=2)+'\n'); os.replace(tmp,outfile)
    save('running')
    for sweep in range(1,3):
      t=time.perf_counter()
      driver.dmrg(mpo,ket,n_sweeps=1,bond_dims=[2000],noises=[0.0],thrds=[1e-9],tol=0.0,iprint=1)
      dmrg_wall=time.perf_counter()-t
      bds,dws,energies=driver.get_dmrg_results(); es=np.asarray(energies,dtype=float)
      if es.ndim>1: es=es[:,0]
      ritz=float(es[-1]); dw=float(np.asarray(dws,dtype=float).ravel()[-1]) if len(dws) else None
      driver.copy_mps(ket,'KET')
      t=time.perf_counter(); norm=float(np.real(driver.expectation(ket,identity,ket,iprint=0)))
      numerator=float(np.real(driver.expectation(ket,mpo,ket,iprint=0))); direct=numerator/norm
      eval_wall=time.perf_counter()-t
      rec={'sweep':sweep,'target_M':2000,'actual_bond_dimension':int(np.max(np.asarray(bds))) if len(bds) else None,
         'ritz_energy_eh':ritz,'direct_persisted_mps_energy_eh':direct,'norm':norm,
         'discarded_weight':dw,'dmrg_wall_time_s':dmrg_wall,'direct_energy_eval_wall_time_s':eval_wall,
         'sweep_end_to_end_s':dmrg_wall+eval_wall}
      records.append(rec); save('running')
      print('BENCHMARK_SWEEP '+json.dumps(rec),flush=True)
finally:
    driver.finalize()
base['source_state_hash']=source_hash
size=sum(p.stat().st_size for p in scratch.rglob('*') if p.is_file())
save('complete')
# Include scratch usage and process affinity evidence after successful driver close.
outdata=json.loads(outfile.read_text()); outdata['scratch_bytes_after']=size; outdata['scratch_bytes_after_gib']=size/1024**3
outdata['host']=socket.gethostname(); outdata['python_main_thread_cpu']=min(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None
outfile.write_text(json.dumps(outdata,indent=2)+'\n')
print('BENCHMARK_RUN_COMPLETE '+json.dumps({'cores':cores,'mean_dmrg_sweep_s':float(np.mean([x['dmrg_wall_time_s'] for x in records])),'scratch_bytes_after':size}),flush=True)
