from pathlib import Path
import sys,json
sys.path.insert(0, '/home/hclau/quantum_chemistry_n2')
from pyscf import gto,scf,tools
from chemistry.validate.dmrg import run_dmrg
p=Path(__file__).parent/'tiny_continuation_v2'
p.mkdir(exist_ok=True)
mol=gto.M(atom='H 0 0 0; H 0 0 1.0; H 0 0 2.0; H 0 0 3.0',basis='sto-3g',verbose=0)
mf=scf.RHF(mol).run()
tools.fcidump.from_scf(mf,str(p/'FCIDUMP'))
kwargs=dict(fcidump_path=p/'FCIDUMP',instance='H4_persistence_validation',bond_dims=[2,4],n_threads=1,scratch=p/'scratch',checkpoint_path=p/'result.json',minimum_sweeps=2,maximum_sweeps=2,zero_noise_sweeps=2,stack_mem_gb=0.5,iprint=0)
first=run_dmrg(**kwargs)
assert first.completed_bond_dimensions==[2,4]
assert not first.converged
old_history=[x.to_dict() if hasattr(x,'to_dict') else repr(x) for x in first.forward_stages]
first.energy_match=True
first.replayed_checkpoint_energy=first.persisted_checkpoint_energy
first.save(p/'result.json')
kwargs.update(maximum_sweeps=4,zero_noise_sweeps=4,continue_unconverged_top=True)
second=run_dmrg(**kwargs)
assert len(second.forward_stages)==3
assert second.completed_bond_dimensions==[2,4]
stage=second.forward_stages[-1]
assert stage.phase=='forward_continuation'
assert stage.requested_bond_dimension==4
assert all(s.requested_noise==0 and s.requested_davidson_threshold==1e-9 for s in stage.sweep_history)
assert second.energy_match is None and second.replayed_checkpoint_energy is None
assert len(second.continuation_events)==1
assert Path(second.continuation_events[0]['source_result']).exists()
assert second.ordering_sha256
assert second.persisted_checkpoint_energy<=first.persisted_checkpoint_energy+1e-8
print(json.dumps(dict(validation='PASS',completed_dimensions=second.completed_bond_dimensions,stages=len(second.forward_stages),continuation_sweeps=stage.n_sweeps_completed,converged=second.converged,retained_energy=second.persisted_checkpoint_energy),indent=2))

source=json.loads(Path(second.continuation_events[0]['source_result']).read_text())
assert source['status']=='partial'
assert source['persisted_checkpoint_energy']==first.persisted_checkpoint_energy
archive=p/'source_replay'
archive.mkdir(exist_ok=True)
(archive/'result.json').write_text(json.dumps(source))
before=(p/'result.json').read_bytes()
kwargs['reorder']='none'
kwargs['skip_if_complete']=False
try:
    run_dmrg(**kwargs)
except ValueError:
    pass
else:
    raise AssertionError('Incompatible continuation was not rejected')
assert (p/'result.json').read_bytes()==before
print('Source metadata and failed-resume preservation: PASS')
