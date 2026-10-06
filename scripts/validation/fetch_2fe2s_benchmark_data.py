"""Fetch pinned public benchmark evidence and safe raw-data inventory, zero HQC."""
import hashlib, io, json, urllib.request, zipfile
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'results/2fe2s_helios_preparation_20261002'
SQD_SHA='865bd762d3f96ee79bb362eb3dd46951b48b426e'
TRACKER_SHA='1db844f1540a198c5620af49247e09fc28e7f61b'
CANONICAL_SHA='bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7'

def fetch(url,limit=35_000_000):
    req=urllib.request.Request(url,headers={'User-Agent':'2fe2s-zero-hqc-research'})
    with urllib.request.urlopen(req,timeout=45) as r:
        if int(r.headers.get('Content-Length','0'))>limit:raise ValueError('download exceeds limit')
        data=r.read(limit+1)
    if len(data)>limit:raise ValueError('download exceeds limit')
    return data

def main():
    OUT.mkdir(parents=True,exist_ok=True);external=OUT/'external';external.mkdir(exist_ok=True)
    records=[]
    def get(repo,commit,path):
        url=f'https://raw.githubusercontent.com/{repo}/{commit}/{path}'
        data=fetch(url);name=path.replace('/','__')
        (external/name).write_bytes(data)
        records.append(dict(repository=repo,commit=commit,path=path,url=url,
                            local_file='external/'+name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
        return data
    repo='jrm874/sqd_data_repository'
    fc=get(repo,SQD_SHA,'integrals/2Fe-2S/fcidump_Fe2S2_MO.txt')
    matched=hashlib.sha256(fc).hexdigest()==CANONICAL_SHA
    assert matched
    energies=[]
    for state in 'ABC':
        path=f'experiments/2Fe-2S/sqd_hardware_energetics/energy-variance_data_SQD_eigenstate_{state}.txt'
        data=get(repo,SQD_SHA,path)
        rows=np.loadtxt(io.StringIO(data.decode()),skiprows=2)
        best=rows[np.argmin(rows[:,1])]
        energies.append(dict(state=state,rows=len(rows),minimum_reported_energy_eh=float(best[1]),
                             dimension_at_minimum=int(best[2]),reported_variance_over_energy_squared=float(best[0]),
                             provenance='Published table, not independently replayed wavefunction; spin identity requires source interpretation.'))
    get(repo,SQD_SHA,'classical_reference_energies/2Fe-2S/classical_methods_energies.txt')
    tracker=get('quantum-advantage-tracker/quantum-advantage-tracker.github.io',TRACKER_SHA,
                'data/variational-problems/submissions.json')
    entries=[x for x in json.loads(tracker) if x.get('hamiltonian')=='2fe_2s_30e_20o']
    hi=[x for x in entries if x.get('method')=='HI-VQE'][0]
    raw=get(repo,SQD_SHA,'experiments/2Fe-2S/experiment_data.zip')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        inventory=[dict(name=p.filename,bytes=p.file_size,compressed_bytes=p.compress_size) for p in z.infolist()]
        # Read only small text loaders for review; never execute downloaded code or unpickle data.
        previews={p.filename:z.read(p).decode('utf-8',errors='replace')[:8000]
                  for p in z.infolist() if p.filename.endswith('.py') and p.file_size<100_000 and not p.filename.startswith('__MACOSX/')}
    result=dict(status='PRIMARY_RECORDS_FETCHED_RAW_REPRODUCTION_PENDING',hqc_spent=0,provider_calls=0,
                canonical_lf_sha256=CANONICAL_SHA,sqd_integrals_exact_byte_match=matched,
                tracker_commit=TRACKER_SHA,tracker_2fe2s_entries=entries,
                provisional_recorded_target_eh=hi['energy'],
                target_status='Current pinned tracker hardware entry; not an exhaustive global record audit or independent HI-VQE replay',
                sqd_hardware_tables=energies,source_records=records,
                raw_archive_inventory=inventory,loader_previews=previews)
    (OUT/'benchmark_comparison.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(target=hi,exact_hamiltonian_match=matched,sqd_tables=energies,
                         archive_members=inventory[:12],loader_previews=previews),indent=2))
if __name__=='__main__':main()
