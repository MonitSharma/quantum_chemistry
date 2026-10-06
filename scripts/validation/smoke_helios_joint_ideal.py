"""Bounded local Aer-MPS smoke of the exact unfitted joint-circuit recipes."""
import hashlib,json,sys,time
from pathlib import Path
import numpy as np
from qiskit import transpile
from qiskit_aer import AerSimulator
from pyscf import fci,lib
from pyscf.fci import selected_ci
from pyscf.tools import fcidump
from prepare_helios_joint_sampler import circuit

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'results/2fe2s_helios_preparation_20261002'

def main():
    lib.num_threads(4)
    manifest=json.loads((OUT/'circuits/joint_sampler_preparation.json').read_text())
    fc=ROOT/'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'
    assert hashlib.sha256(fc.read_bytes()).hexdigest()==manifest['hamiltonian_lf_sha256']
    data=fcidump.read(str(fc),verbose=False)
    h2=fci.direct_spin1.absorb_h1e(data['H1'],data['H2'],20,(15,15),.5)
    result=dict(status='running',paid_jobs=0,hqc_spent=0,provider_calls=0,
                purpose='UNFITTED_INITIALIZATION_SMOKE_NOT_PROMOTION_PANEL',points=[])
    def save():(OUT/'ideal_smoke.json').write_text(json.dumps(result,indent=2)+'\n')
    save()
    for row in manifest['candidates']:
        for cap in [64,128]:
            qc=circuit(20,15,row['parameters'],row['layers']);qc.measure_all()
            sim=AerSimulator(method='matrix_product_state',max_parallel_threads=4,
                max_parallel_experiments=1,matrix_product_state_max_bond_dimension=cap,
                matrix_product_state_truncation_threshold=1e-12,mps_log_data=True,
                mps_sample_measure_algorithm='mps_apply_measure')
            tqc=transpile(qc,basis_gates=['u','cx'],optimization_level=1)
            start=time.perf_counter()
            sampled=sim.run(tqc,shots=256,seed_simulator=20261002).result()
            assert sampled.success
            counts=sampled.get_counts();pairs=[];invalid=0
            for key,n in counts.items():
                key=key.replace(' ','');a=int(key[20:],2);b=int(key[:20],2)
                if a.bit_count()!=15 or b.bit_count()!=15:invalid+=n
                else:pairs.append((a,b))
            assert invalid==0
            strings=np.unique([s for pair in pairs for s in pair]+[(1<<15)-1])
            point=dict(candidate=row['candidate'],bond_cap=cap,shots=256,
                       invalid_sector_shots=invalid,unique_joint_pairs=len(pairs),half_strings=len(strings),
                       product_dimension=len(strings)**2,sampling_seconds=time.perf_counter()-start,
                       counts=counts,aer_metadata=sampled.results[0].metadata)
            # Small diagnostic only, no adaptive recovery or optimization.
            if len(strings)<=48:
                solver=selected_ci.SelectedCI()
                energy,ci=selected_ci.kernel_fixed_space(solver,data['H1'],data['H2'],20,(15,15),
                    (strings,strings),tol=1e-10,tol_residual=1e-8,max_cycle=200,max_space=32,
                    ecore=data['ECORE'],verbose=0)
                hc=selected_ci.contract_2e(h2,ci,20,(15,15));norm=float(np.vdot(ci,ci).real)
                ray=float(np.vdot(ci,hc).real/norm+data['ECORE'])
                point.update(physical_energy_eh=ray,physical_projected_residual_eh=float(np.linalg.norm(hc-(ray-data['ECORE'])*ci)/np.sqrt(norm)),
                             spin_square=float(solver.spin_square(ci,20,(15,15))[0]/norm),solver_converged=bool(solver.converged))
            else:point['solve_status']='SKIPPED_OVER_SMOKE_CAP'
            result['points'].append(point);save()
            print(row['candidate'],cap,len(pairs),point.get('physical_energy_eh'),flush=True)
    result['status']='complete';result['training_completed']=False
    result['cap_doubling_counts_match']={label:result['points'][i*2]['counts']==result['points'][i*2+1]['counts']
                                       for i,label in enumerate('ABC')}
    result['interpretation']='MPS-cap smoke and initialization diagnostic only; not five-seed trained-circuit promotion or a certified 40-qubit simulator error bound.'
    save()
if __name__=='__main__':main()
