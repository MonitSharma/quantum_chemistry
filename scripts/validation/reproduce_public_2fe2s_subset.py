"""Safely decode a pinned hardware subset and replay a bounded projection."""
import argparse, hashlib, io, json, pickle, sys, zipfile
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
OUT=ROOT/'results/2fe2s_helios_preparation_20261002'

class DataOnlyUnpickler(pickle.Unpickler):
    def find_class(self,module,name):
        # Only data constructors needed by this pinned NumPy object array.
        allowed={('numpy','ndarray'):np.ndarray,('numpy','dtype'):np.dtype,
                 ('numpy.core.multiarray','_reconstruct'):np._core.multiarray._reconstruct,
                 ('numpy._core.multiarray','_reconstruct'):np._core.multiarray._reconstruct}
        if (module,name) not in allowed:raise ValueError(f'Unexpected pickle class {module}.{name}')
        return allowed[module,name]

def extract():
    source=OUT/'external/experiments__2Fe-2S__experiment_data.zip'
    evidence=json.loads((OUT/'benchmark_comparison.json').read_text())
    record=next(r for r in evidence['source_records'] if r['path'].endswith('experiment_data.zip'))
    assert hashlib.sha256(source.read_bytes()).hexdigest()==record['sha256']
    with zipfile.ZipFile(source) as archive:
        member='experiment_data/2023-12-22T19-07-32.839270_results.npy'
        assert archive.getinfo(member).file_size<200_000_000
        stream=io.BytesIO(archive.read(member))
        version=np.lib.format.read_magic(stream)
        assert version==(1,0)
        shape,order,dtype=np.lib.format.read_array_header_1_0(stream)
        assert shape==(300,) and dtype.hasobject
        data=DataOnlyUnpickler(stream).load()
    assert isinstance(data,np.ndarray) and data.shape==(300,)
    batches=[]
    for i in range(3):
        counts=data[i];assert isinstance(counts,dict)
        total=0.;valid=[]
        for key,weight in counts.items():
            assert isinstance(key,str) and len(key)==40 and set(key)<=set('01')
            assert isinstance(weight,(int,float,np.number)) and np.isfinite(weight) and weight>=0
            total+=float(weight)
            # Explicit Qiskit display convention: highest beta qubit first.
            beta=int(key[:20],2);alpha=int(key[20:],2)
            if alpha.bit_count()==beta.bit_count()==15:
                valid.append(dict(alpha=alpha,beta=beta,weight=float(weight),raw_string=key))
        valid=sorted(valid,key=lambda r:(-r['weight'],r['alpha'],r['beta']))[:64]
        batches.append(dict(batch_index=i,total_weight=total,entries=len(counts),
                            retained_pairs=valid,retained_valid_weight=sum(r['weight'] for r in valid)))
    result=dict(status='EXTRACTED',archive_sha256=record['sha256'],source_commit=record['commit'],
                raw_data_kind='Normalized noninteger weights, not integer shot counts',
                mapping='Qiskit beta-high-to-low then alpha-high-to-low, bit zero is orbital zero',
                mapping_caveat='Standard Qiskit/ffsim convention; raw archive has no embedded decoder certificate.',
                subset_rule='First three archived batches, strict (15,15), highest-weight at most 64 joint pairs; no recovery',
                hqc_spent=0,provider_calls=0,batches=batches)
    (OUT/'public_subset.json').write_text(json.dumps(result,indent=2)+'\n')
    print([(b['batch_index'],len(b['retained_pairs']),b['retained_valid_weight']) for b in batches])

def solve():
    from pyscf import ao2mo,lib
    from pyscf.tools import fcidump
    from chemistry.budget_sqd.determinants import Determinant
    from chemistry.budget_sqd.dynamic_sci import build_sparse_hamiltonian,solve_sparse_ground_state
    lib.num_threads(4)
    source=json.loads((OUT/'public_subset.json').read_text())
    fc=ROOT/'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'
    assert hashlib.sha256(fc.read_bytes()).hexdigest()=='bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7'
    data=fcidump.read(str(fc),verbose=False);eri=ao2mo.restore(1,data['H2'],20)
    rows=[]
    for b in source['batches']:
        pairs={(r['alpha'],r['beta']) for r in b['retained_pairs']}
        pairs.add(((1<<15)-1,(1<<15)-1))
        pairs=sorted(pairs);dets=[Determinant(a,beta) for a,beta in pairs]
        h,stats=build_sparse_hamiltonian(dets,20,data['H1'],eri,data['ECORE'],nelec=(15,15),workers=1)
        e,c,res=solve_sparse_ground_state(h,tolerance=1e-10)
        # Independent diagonal checks on every retained determinant using Slater occupations.
        diagonals=[]
        for a,beta in pairs:
            oa=[i for i in range(20) if a>>i&1];ob=[i for i in range(20) if beta>>i&1]
            v=sum(data['H1'][i,i] for i in oa+ob)+data['ECORE']
            for occupied in [oa,ob]:
                v+=.5*sum(eri[i,i,j,j]-eri[i,j,j,i] for i in occupied for j in occupied)
            v+=sum(eri[i,i,j,j] for i in oa for j in ob)
            diagonals.append(v)
        parity=float(np.max(abs(h.diagonal()-diagonals)))
        assert parity<1e-10 and res<1e-7
        rows.append(dict(batch_index=b['batch_index'],dimension=len(pairs),physical_projected_energy_eh=e,
                         projected_residual_eh=res,diagonal_parity_max=parity,
                         interpretation='Small unpenalized projection; no singlet/record claim; not a reproduction of the published large-space energy.'))
    result=dict(status='BOUNDED_PROJECTION_REPLAY_PASSED',hqc_spent=0,provider_calls=0,rows=rows,
                decoder_caveat=source['mapping_caveat'],classical_hf_added=True,configuration_recovery=False)
    (OUT/'public_subset_replay.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--solve',action='store_true');args=p.parse_args()
    solve() if args.solve else extract()
