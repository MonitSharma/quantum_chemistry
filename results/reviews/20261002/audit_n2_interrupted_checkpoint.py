"""Audit an interrupted N2 BEST checkpoint without declaring its stage complete.

Run from the N2 server worktree. No optimization or changes to source tensors.
Two fresh processes evaluate byte-verified copies and report normalized energies.
"""
from pathlib import Path
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
CAMPAIGN = ROOT / 'results/n2_phase2/production/refinement_20261001'
SOURCE = CAMPAIGN / '3p00'
OUT = SOURCE / 'interrupted_checkpoint_audit'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024**2), b''):
            h.update(chunk)
    return h.hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')


def evaluate(folder):
    sys.path.insert(0, str(ROOT / 'chemistry/validate'))
    import numpy as np
    from run_n2_analysis import reopen_mps
    meta = json.loads((folder / 'source_result.json').read_text())
    fcidump = Path(meta['fcidump_path'])
    if sha(fcidump) != meta['fcidump_sha256']:
        raise RuntimeError('FCIDUMP identity failed')
    ordering = list(map(int, meta['ordering_indices']))
    if sha_ordering := meta.get('ordering_sha256'):
        # Use the same stable JSON hash as the production runner.
        from dmrg import stable_hash
        if stable_hash({'ordering_indices': ordering}) != sha_ordering:
            raise RuntimeError('Ordering digest mismatch')
    meta.update(mps_tag='KET_BEST', n_threads=18)
    start = time.monotonic()
    driver, ket = reopen_mps(meta, fcidump, folder / 'scratch', stack_mem_gb=32)
    h1 = np.asarray(driver.h1e)
    g2 = driver.unpack_g2e(driver.g2e, n_sites=int(driver.n_sites))
    if str(meta.get('ordering_method', 'none')).lower() != 'none':
        h1 = h1[np.ix_(ordering, ordering)]
        g2 = g2[np.ix_(ordering, ordering, ordering, ordering)]
    mpo = driver.get_qc_mpo(h1e=h1, g2e=g2,
                            ecore=float(meta['ecore']), unpack_g2e=False, iprint=0)
    numerator = float(driver.expectation(ket, mpo, ket, iprint=0))
    norm = float(driver.expectation(ket, driver.get_identity_mpo(), ket, iprint=0))
    if not math.isfinite(numerator) or not math.isfinite(norm) or abs(norm - 1) > 1e-8:
        raise RuntimeError(f'Invalid expectation or norm: {numerator}, {norm}')
    write(folder / 'EVALUATION.json', {
        'normalized_energy_eh': numerator / norm, 'expectation_eh': numerator,
        'norm_squared': norm, 'mps_tag': 'KET_BEST',
        'stored_bond_dimension': int(ket.info.bond_dim),
        'fcidump_sha256': meta['fcidump_sha256'],
        'ordering_sha256': meta['ordering_sha256'],
        'config_hash': meta['config_hash'], 'n_sites': meta['n_sites'],
        'n_electrons': meta['n_electrons'], 'two_s': meta['two_s'],
        'seconds': time.monotonic() - start, 'stack_memory_gb': 32,
        'scope': 'Retained state evaluation only; interrupted M2500 stage not completed.',
    })


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--evaluate':
        evaluate(Path(sys.argv[2]))
        return
    state = json.loads((CAMPAIGN / 'CAMPAIGN_STATUS.json').read_text())
    if state['phase'] != 'finished':
        raise RuntimeError('Campaign not stopped')
    for job in state['jobs'].values():
        if Path(f"/proc/{job['pid']}").exists():
            raise RuntimeError('Recorded worker PID still exists; inspect first')
    OUT.mkdir(exist_ok=False)
    inputs = [SOURCE / 'result.json', CAMPAIGN / '3p00.log',
              CAMPAIGN / 'CAMPAIGN_STATUS.json', CAMPAIGN / 'PLAN.json']
    files = sorted((SOURCE / 'scratch').glob('*KET_BEST*'))
    if not files or any(p.is_symlink() or not p.is_file() for p in files):
        raise RuntimeError('Missing or invalid BEST checkpoint')
    records = [{'name': p.name, 'bytes': p.stat().st_size, 'sha256': sha(p)} for p in files]
    provenance = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    for p in inputs:
        shutil.copy2(p, OUT / ('source_result.json' if p.name == 'result.json' else p.name))
    write(OUT / 'MANIFEST.json', {'source_files': provenance, 'checkpoint_files': records,
          'audit_script_sha256': sha(__file__), 'source_git_sha': subprocess.check_output(
              ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()})
    env = dict(os.environ, OMP_NUM_THREADS='18', MKL_NUM_THREADS='1',
               OPENBLAS_NUM_THREADS='1', OMP_DYNAMIC='FALSE',
               OMP_PROC_BIND='close', OMP_PLACES='cores')
    evaluations = []
    for run in (1, 2):
        folder = OUT / f'replay_{run}'
        (folder / 'scratch').mkdir(parents=True)
        shutil.copy2(SOURCE / 'result.json', folder / 'source_result.json')
        for p, record in zip(files, records):
            target = folder / 'scratch' / p.name
            shutil.copy2(p, target)
            if sha(target) != record['sha256']:
                raise RuntimeError('Checkpoint copy hash mismatch')
        cmd = ['numactl', '--all', '--physcpubind=36-53', '--interleave=2,3',
               sys.executable, '-u', str(Path(__file__).resolve()), '--evaluate', str(folder)]
        with (OUT / f'replay_{run}.log').open('w') as log:
            subprocess.run(cmd, env=env, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                           check=True, timeout=1800)
        evaluations.append(json.loads((folder / 'EVALUATION.json').read_text()))
    unchanged = all(sha(p) == rec['sha256'] for p, rec in zip(files, records))
    unchanged = unchanged and all(sha(ROOT / p) == digest for p, digest in provenance.items())
    diff = abs(evaluations[0]['normalized_energy_eh'] - evaluations[1]['normalized_energy_eh'])
    if not unchanged or diff > 1e-10:
        raise RuntimeError('Source changed or repeated evaluation inconsistent')
    write(OUT / 'AUDIT_REPORT.json', {
        'verified_retained_state': True, 'source_unchanged': unchanged,
        'energy_eh': evaluations[0]['normalized_energy_eh'],
        'fresh_process_difference_eh': diff, 'evaluations': evaluations,
        'completed_top_stage': False, 'optimization_converged': False,
        'representation_converged': False, 'exact_ground_state_certified': False,
        'note': 'Repeated evaluation verifies the saved state, not optimizer convergence or exactness.',
    })
    print((OUT / 'AUDIT_REPORT.json').read_text(), flush=True)


if __name__ == '__main__':
    main()
