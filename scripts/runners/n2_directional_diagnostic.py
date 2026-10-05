"""Copied-state gauge audit, one-site polish, and conditional bounded M3000.

Uses the recorded Hamiltonian and ordering unchanged. The original failed gate
is immutable; a separate evidence certificate governs the new experiment.
"""
from pathlib import Path
import argparse
import importlib.util
import os
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('followup', ROOT / 'results/reviews/20261002/n2_followup_campaign.py')
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)
OLD = F.C
OUT = ROOT / 'results/n2_phase2/production/directional_20261005'
F.C = OUT
F.SCRIPT = Path(__file__).resolve()
CORES = list(range(36, 72))
NODES = [2, 3]


def state(driver, ket, mpo):
    energy, norm, numerator = F.expectation(driver, ket, mpo)
    return dict(energy_eh=energy, norm_squared=norm, numerator_eh=numerator,
                center=int(ket.center), dot=int(ket.dot), canonical_form=str(ket.canonical_form))


def persist(driver, ket, meta, folder):
    ket.save_data()
    ket.info.save_data(str(Path(meta['scratch']) / (str(ket.info.tag) + '-mps_info.bin')))
    result = dict(meta, mps_tag=str(ket.info.tag))
    F.save(folder / 'BEST_METADATA.json', result)
    return result


def gauge(folder, form):
    meta = F.read(folder / 'METADATA.json')
    driver, source, mpo = F.open_state(meta)
    before = state(driver, source, mpo)
    ket = driver.copy_mps(source, 'GAUGE_' + form.upper())
    if form != 'raw':
        driver.adjust_mps(ket, dot=1)
        target = 0 if form == 'left' else ket.n_sites - 1
        while ket.center != target:
            if ket.center > target:
                ket.move_left(None, driver.prule)
            else:
                ket.move_right(None, driver.prule)
    after = state(driver, ket, mpo)
    # block2 cannot align a dot=2 bra to the last-site center of a dot=1 ket.
    # Align a separate reference of the same site type before the cross overlap.
    reference = driver.copy_mps(source, 'OVERLAP_REFERENCE')
    if reference.dot != ket.dot:
        driver.adjust_mps(reference, dot=int(ket.dot))
    driver.align_mps_center(reference, ket)
    reference_state = state(driver, reference, mpo)
    if abs(reference_state['energy_eh']-before['energy_eh'])>1e-8:
        raise RuntimeError('Overlap reference conversion changed energy')
    overlap = float(driver.expectation(reference, driver.get_identity_mpo(), ket, iprint=0))
    fidelity = overlap**2 / (reference_state['norm_squared'] * after['norm_squared'])
    persist(driver, ket, meta, folder)
    F.save(folder / 'GAUGE.json', dict(form=form, before=before, after=after,
           energy_difference_eh=after['energy_eh']-before['energy_eh'], fidelity=fidelity,
           overlap_reference=reference_state,
           no_optimization=True, utc=F.now()))


def polish(folder, bond):
    import numpy as np
    meta = F.read(folder / 'METADATA.json')
    driver, source, mpo = F.open_state(meta)
    before = state(driver, source, mpo)
    ket = driver.copy_mps(source, 'POLISH_WORK')
    driver.adjust_mps(ket, dot=1)
    converted = state(driver, ket, mpo)
    if abs(converted['energy_eh']-before['energy_eh']) > 1e-8:
        raise RuntimeError('One-site conversion changed physical energy')
    best = before['energy_eh']
    driver.copy_mps(ket, 'POLISH_BEST')
    records = []
    for index in range(1, 5):
        direction = int(ket.center)
        start = time.monotonic()
        driver.dmrg(mpo, ket, n_sweeps=1, bond_dims=[bond], noises=[0.0],
                    thrds=[1e-10], tol=1e-8, iprint=1)
        bonds, discarded, ritz = driver.get_dmrg_results()
        retained = state(driver, ket, mpo)
        record = dict(sweep=index, direction_before_center=direction,
                      retained=retained, optimizer_ritz_energy_eh=float(np.asarray(ritz).reshape(-1)[-1]),
                      discarded_weight=float(np.asarray(discarded).reshape(-1)[-1]),
                      noise=0.0, dot=1, bond_dimension=bond, davidson_squared_residual_threshold=1e-10,
                      seconds=time.monotonic()-start, utc=F.now())
        records.append(record)
        if retained['energy_eh'] < best:
            best = retained['energy_eh']
            driver.copy_mps(ket, 'POLISH_BEST')
        F.save(folder / f'SWEEP_{index:03d}.json', record)
        print('PERSISTED', index, retained, flush=True)
    best_ket = driver.load_mps('POLISH_BEST')
    persist(driver, best_ket, meta, folder)
    tail = [x['retained']['energy_eh'] for x in records]
    ritz = [x['optimizer_ritz_energy_eh'] for x in records]
    F.save(folder / 'POLISH.json', dict(before=before, converted=converted, records=records,
           best_energy_eh=best, retained_tail_spread_eh=max(tail)-min(tail),
           retained_stability_gate_eh=1e-7, retained_stability_gate_pass=max(tail)-min(tail)<=1e-7,
           ritz_solver_gate_pass=max(abs(a-b) for a,b in zip(ritz,ritz[1:]))<=1e-8,
           representation_converged=False, exact_ground_state_certified=False))


def prepare(meta, folder):
    meta = dict(meta, n_threads=36, audit_cores=CORES, audit_nodes=NODES)
    return F.clone(meta, folder)


def controller(smoke=False):
    import fcntl
    OUT.mkdir(parents=True, exist_ok=True)
    lock = (OUT / '.controller.lock').open('w')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    base = OLD / ('H4_followup_smoke' if smoke else '3p00_M2500_continuation')
    meta = F.read(base / 'BEST_METADATA.json')
    source_result = F.read(base/'FINAL_SUMMARY.json')
    original = source_result['checkpoint_files']
    F.verify(meta['scratch'], original)
    prefix = 'smoke_' if smoke else ''
    F.save(OUT/(prefix+'PLAN.json'), dict(utc=F.now(), source_metadata=meta,
        source_git_sha=F.subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        source_files=original, source_implementation_sha256=F.sha(Path(__file__)),
        helper_implementation_sha256=F.sha(ROOT/'results/reviews/20261002/n2_followup_campaign.py'),
        forms=['raw','left','right'], gauge_energy_tolerance_eh=1e-8,
        overlap_fidelity_tolerance=1e-8, polish_sweeps=4, polish_noise=0.0,
        retained_spread_gate_eh=1e-7, ritz_change_gate_eh=1e-8,
        M3000_max_sweeps=12, physical_cores=CORES, numa_nodes=NODES,
        polish_rss_cap_gib=180, polish_hours=8, M3000_rss_cap_gib=220, M3000_hours=24,
        original_failed_gate_sha256=F.sha(OLD/'3p00_M2500_continuation/FINAL_SUMMARY.json')))
    try:
        gauges = []
        for form in ['raw', 'left', 'right']:
            name = prefix + 'gauge_' + form
            F.save(OUT/(prefix+'CAMPAIGN_STATUS.json'), dict(phase='running',stage=name,utc=F.now()))
            folder = OUT / name
            prepare(meta, folder)
            F.run_guarded(name, CORES, NODES, 36, 180, 3, ['--gauge', str(folder), '--form', form])
            saved = F.read(folder / 'BEST_METADATA.json')
            # Worker has exited before replay: avoid holding two large drivers.
            F.run_guarded(name+'_replay', CORES, NODES, 36, 180, 2, ['--replay', str(folder)])
            data = F.read(folder / 'GAUGE.json')
            data['replay'] = F.read(folder / 'independent_replay/REPLAY.json')
            gauges.append(data)
        raw_energy = gauges[0]['after']['energy_eh']
        source_match = abs(raw_energy-source_result['energy_eh'])<=1e-8
        gauge_pass = source_match and all(abs(x['after']['energy_eh']-raw_energy)<=1e-8
                         and abs(x['replay']['energy_eh']-raw_energy)<=1e-8
                         and abs(x['fidelity']-1)<=1e-8 for x in gauges)
        F.save(OUT / (prefix+'GAUGE_CERTIFICATE.json'), dict(records=gauges, passed=gauge_pass,
               energy_tolerance_eh=1e-8, fidelity_tolerance=1e-8, original_source_files=original,
               archived_source_energy_eh=source_result['energy_eh'], archived_source_match=source_match))
        if not gauge_pass:
            raise RuntimeError('Equivalent-form audit failed; no polish or M3000')
        name = prefix+'one_site_M'+str(8 if smoke else 2500)
        F.save(OUT/(prefix+'CAMPAIGN_STATUS.json'), dict(phase='running',stage=name,utc=F.now()))
        folder = OUT/name
        prepare(meta, folder)
        F.run_guarded(name, CORES, NODES, 36, 180, 8,
                      ['--polish', str(folder), '--bond', str(8 if smoke else 2500)])
        F.run_guarded(name+'_replay', CORES, NODES, 36, 180, 2, ['--replay', str(folder)])
        result = F.read(folder/'POLISH.json')
        replay = F.read(folder/'independent_replay/REPLAY.json')
        match = abs(replay['energy_eh']-result['best_energy_eh'])<=1e-8
        eligible = gauge_pass and match and result['retained_stability_gate_pass'] and result['ritz_solver_gate_pass']
        F.verify(meta['scratch'], original)
        certificate = dict(utc=F.now(), smoke=smoke, gauge_pass=gauge_pass, independent_replay=replay,
            replay_match=match, polish=result, source_unchanged=True, eligible_for_bounded_M3000=eligible,
            original_failed_gate_path=str(OLD/'3p00_M2500_continuation/FINAL_SUMMARY.json'),
            original_gate_preserved=True, new_retained_gate_eh=1e-7,
            claim='A new experiment eligibility decision, not representation convergence or exactness.')
        F.save(OUT/(prefix+'EXPERIMENT_GATE.json'), certificate)
        if smoke:
            if not eligible: raise RuntimeError('H4 validation failed')
            F.optimize('smoke_two_site_M8', F.read(folder/'BEST_METADATA.json'), replay['energy_eh'],
                       8, 4, CORES, NODES, 36, 180, 2, 'validation')
        elif eligible:
            F.save(OUT/'CAMPAIGN_STATUS.json', dict(phase='running',stage='3p00_M3000_bounded',utc=F.now()))
            F.optimize('3p00_M3000_bounded', F.read(folder/'BEST_METADATA.json'), replay['energy_eh'],
                       3000, 12, CORES, NODES, 36, 220, 24, 'refinement')
        F.verify(meta['scratch'], original)
        F.save(OUT/(prefix+'CAMPAIGN_STATUS.json'), dict(phase='complete' if eligible else 'stopped_at_gate',
               utc=F.now(), eligible_for_bounded_M3000=eligible))
    except BaseException as exc:
        F.save(OUT/(prefix+'CAMPAIGN_STATUS.json'), dict(phase='stopped_for_review', utc=F.now(),
               error=repr(exc), traceback=traceback.format_exc()))
        raise


def main():
    global OUT
    p = argparse.ArgumentParser()
    p.add_argument('--controller', action='store_true')
    p.add_argument('--smoke', action='store_true')
    p.add_argument('--gauge', type=Path)
    p.add_argument('--form', choices=['raw','left','right'])
    p.add_argument('--polish', type=Path)
    p.add_argument('--bond', type=int, default=2500)
    p.add_argument('--replay', type=Path)
    p.add_argument('--evaluate', type=Path)
    p.add_argument('--worker', type=Path)
    a = p.parse_args()
    if a.smoke:
        OUT = OUT/'validation_H4'
        F.C = OUT
    if a.controller: controller(a.smoke)
    elif a.gauge: gauge(a.gauge, a.form)
    elif a.polish: polish(a.polish, a.bond)
    elif a.replay:
        F.independent_replay(F.read(a.replay/'BEST_METADATA.json'), a.replay/'independent_replay')
    elif a.evaluate: F.evaluate(a.evaluate)
    elif a.worker:
        original_open = F.open_state
        def open_two_site(meta):
            driver, ket, mpo = original_open(meta)
            before = state(driver, ket, mpo)
            driver.adjust_mps(ket, dot=2)
            after = state(driver, ket, mpo)
            F.save(Path(meta['scratch']).parent/'TWO_SITE_CONVERSION.json', dict(before=before,after=after))
            if abs(before['energy_eh']-after['energy_eh'])>1e-8:
                raise RuntimeError('Two-site conversion changed energy')
            return driver, ket, mpo
        F.open_state = open_two_site
        F.worker(a.worker)
    else: p.error('Choose an operation')


if __name__ == '__main__':
    main()
