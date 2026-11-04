"""Reconcile N2 reporting after a successful interrupted-state audit."""
from pathlib import Path
import importlib.util
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
C = ROOT / 'results/n2_phase2/production/refinement_20261001'
A = C / '3p00/interrupted_checkpoint_audit'


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')


def main():
    report = json.loads((A / 'AUDIT_REPORT.json').read_text())
    assert report['verified_retained_state'] and report['source_unchanged']
    assert not report['completed_top_stage']
    manifest = json.loads((A / 'MANIFEST.json').read_text())
    import hashlib
    raw = C / '3p00/result.json'
    assert hashlib.sha256(raw.read_bytes()).hexdigest() == manifest['source_files'][str(raw.relative_to(ROOT))]
    meta = json.loads(raw.read_text())
    import subprocess
    (A/'AUDIT_CODE.patch').write_text(subprocess.check_output(
        ['git', 'diff', '--', 'chemistry/validate/run_n2_analysis.py'], cwd=ROOT, text=True))
    core_checks = {}
    for tag in ['0p90', '3p00']:
        source_meta = json.loads((C/tag/'result.json').read_text())
        fcidump = Path(source_meta['fcidump_path'])
        assert hashlib.sha256(fcidump.read_bytes()).hexdigest() == source_meta['fcidump_sha256']
        constants = []
        for line in fcidump.read_text().splitlines():
            fields = line.split()
            if len(fields) == 5 and fields[1:] == ['0', '0', '0', '0']:
                constants.append(float(fields[0].replace('D', 'E').replace('d', 'e')))
        assert len(constants) == 1, 'Ambiguous FCIDUMP constant entries'
        assert abs(constants[0] - source_meta['ecore']) < 1e-12
        core_checks[tag] = {'fcidump_sha256': source_meta['fcidump_sha256'],
                            'fcidump_constant_eh': constants[0],
                            'metadata_ecore_eh': source_meta['ecore'], 'match': True}
    write(A / 'CORE_ENERGY_CHECK.json', core_checks)
    write(A / 'IMPLEMENTATION_AND_ENVIRONMENT.json', {
        'files_sha256': {p: hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
            for p in ['chemistry/validate/run_n2_analysis.py', 'chemistry/validate/dmrg.py',
                      'results/reviews/20261002/audit_n2_interrupted_checkpoint.py']},
        'python': sys.version,
        'block2_version': __import__('importlib.metadata', fromlist=['version']).version('block2'),
        'audit_stack_memory_gb': 32, 'threads': 18, 'cpu_binding': '36-53',
        'numa_memory_interleave': '2,3', 'blas_threads': 1,
        'initial_attempt': '8 GB arena exhausted; preserved under interrupted_checkpoint_audit_arena8gb_failure; no source writes',
        'reconstruction': 'Base source commit in MANIFEST.json plus AUDIT_CODE.patch and the hash-pinned audit script.',
    })
    state = json.loads((C / 'CAMPAIGN_STATUS.json').read_text())
    plan = json.loads((C / 'PLAN.json').read_text())
    log = (C / '3p00.log').read_text()
    energies = re.findall(r'Time elapsed\s*=\s*([\d.]+)\s*\| E\s*=\s*([-\d.]+)\s*\| DW\s*=\s*([\deE+.-]+)', log)
    assert len(energies) == 21
    assert state['phase'] == 'finished' and state['jobs']['3p00']['exit_code'] == -15
    assert state['jobs']['3p00']['peak_rss_gib'] < plan['jobs']['3p00']['rss_cap_gib']
    e = report['energy_eh']
    hci = plan['jobs']['3p00']['hci_reference_eh']
    summary = {
        'status': 'interrupted_runtime_limit', 'verified_retained_state': True,
        'completed_sweeps_at_M2500': len(energies), 'requested_sweeps': 24,
        'interrupted_sweep': 22, 'completed_top_stage': False,
        'stop_reason': '18-hour runtime guard (inferred from controller timestamps and peak RSS below cap)',
        'original_worker_exit_code': -15, 'energy_eh': e,
        'last_optimizer_energy_eh': float(energies[-1][1]),
        'last_completed_sweep_discarded_weight': float(energies[-1][2]),
        'checkpoint_discarded_weight': None, 'checkpoint_best_sweep_index': None,
        'gain_from_M2000_microha': (plan['jobs']['3p00']['source_energy_eh'] - e) * 1e6,
        'above_recorded_hci_microha': (e - hci) * 1e6,
        'optimization_converged': False, 'representation_converged': False,
        'exact_ground_state_certified': False,
        'peak_process_tree_rss_gib': state['jobs']['3p00']['peak_rss_gib'],
        'audit_report': str((A / 'AUDIT_REPORT.json').relative_to(ROOT)),
        'note': 'Source result and tensors archived unchanged before status reconciliation. '
                'M2500 was interrupted; old completed stages/energy fields still describe M2000 KET. '
                'Audited energy belongs to KET_BEST and is recorded separately. '
                'BEST sweep index and its discarded weight cannot be recovered from stage metadata.',
    }
    write(C / '3p00/FINAL_SUMMARY.json', summary)
    meta.update(status='partial', converged=False, optimization_converged=False,
                failure_reason='runtime_guard_interrupted_M2500',
                error_message='Controller terminated during sweep 22 after its 18-hour cap.')
    meta['analysis_files']['interrupted_best_checkpoint_audit'] = summary['audit_report']
    meta['warnings'].append(summary['note'])
    # Do not replace KET's M2000 energy with BEST's M2500 energy, or mark M2500 complete.
    write(raw, meta)
    canonical = ROOT / 'results/project_state/CANONICAL_STATUS.json'
    data = json.loads(canonical.read_text()); n = data['systems']['n2']
    data['last_reviewed'] = '2026-10-02'
    n['accepted_external']['classical']['source'] = n['geometries']['3.00A']['external_hci']['source']
    n['accepted_external']['quantum_hybrid']['source'] = n['geometries']['3.00A']['external_hivqe']['source']
    previous = dict(n['geometries']['3.00A']['our_best_variational'])
    n['geometries']['3.00A'].setdefault('historical_project_results', []).append(previous)
    g = n['geometries']['3.00A']['our_best_variational']
    g.update(energy_eh=e, method='DMRG M2500 KET_BEST; interrupted-stage state audited twice',
             bond_dimension=report['evaluations'][0]['stored_bond_dimension'],
             discarded_weight=None, optimization_converged=False,
             representation_converged=False, certified=False, scientific_label='VALIDATED',
             result_path=str((C / '3p00/FINAL_SUMMARY.json').relative_to(ROOT)),
             resource_record=str((C / 'CAMPAIGN_STATUS.json').relative_to(ROOT)),
             independent_replay_energy_eh=e, replay_energy_match=None,
             repeat_evaluation_match=True, replay_report=summary['audit_report'],
             completed_top_stage=False,
             note='VALIDATED describes retained-state evaluation only. No saved M2500 stage energy exists for an optimizer/checkpoint match gate.')
    n['our_best_exploratory'].update(energy_eh=e,
        method='DMRG M2500 at 3.00A; audited interrupted retained state',
        scientific_label='VALIDATED', converged=False, residual=None, evidence=summary['audit_report'])
    n['current_state'] = 'M2500_anchors_replayed_3p00_stage_interrupted'
    n['current_blocker'] = ('Both anchor states are independently evaluated. 0.90A passes its fixed-M solver gate but lacks bond-dimension convergence. '
        '3.00A stopped after 21/24 sweeps at the 18-hour guard; its saved BEST state is validated, but the M2500 stage is incomplete. '
        'Neither state is an exact-ground-state certificate; seven other geometries retain historical replay mismatches.')
    n['next_experiment'] = ('Continue a byte-verified copy of the audited 3.00A BEST state with a small bounded zero-noise M2500 run, '
        'saving per-sweep retained energies and an independent final replay. Measure actual sweep scaling before larger M; '
        'test bond-dimension convergence and repair remaining geometry replay mismatches before curve-wide claims.')
    n['resources']['hpc']['summary'] = ('Two M2500 anchors ran with 18 threads each. Controller peaks: 111.30 GiB (0.90A), '
        '127.35 GiB (3.00A); 180 GiB caps. 3.00A hit the 18-hour guard. Subsequent audit ran evaluations only; no production restart.')
    write(canonical, data)
    from scripts.reporting.build_system_pages import block
    from scripts.reporting.build_portfolio_tables import system_page, portfolio
    from scripts.certification.generate_readme import BEGIN, END, render_table
    p = ROOT / 'research/n2/STATUS.md'; text = p.read_text()
    text = re.sub(r'<!-- CANONICAL-STATUS:BEGIN -->.*?<!-- CANONICAL-STATUS:END -->',block(n),text,flags=re.S)
    p.write_text(text)
    (ROOT/'generated/n2_results.md').write_text(system_page('n2',n))
    (ROOT/'generated/portfolio_summary.md').write_text(portfolio(data))
    p=ROOT/'README.md'; text=p.read_text()
    text=re.sub(re.escape(BEGIN)+r'\n.*?\n'+re.escape(END),BEGIN+'\n'+render_table(data)+'\n'+END,text,flags=re.S)
    p.write_text(text)
    audit_link='phase2/production/REFINEMENT_20261001_REVIEW.md'
    rows=[]
    for key,g in n['geometries'].items():
        b=g['our_best_variational']; label=b['scientific_label']
        if key=='0.90A': label='Retained replay verified; fixed-M solver gate passed'
        elif key=='3.00A': label='Retained state audited twice; stage interrupted'
        else: label='Historical exploratory; source/replay mismatch'
        rows.append(f"| {g['geometry_angstrom']:.2f} | `{g['fcidump_sha256'][:8]}...` | {g['external_hci']['energy_eh']:.7f} | {g['external_hivqe']['energy_eh']:.7f} | {b['energy_eh']:.12f} | {label} |")
    p=ROOT/'research/n2/README.md'; text=p.read_text()
    start=text.index('| R (A)'); end=text.index('## Curated overview figures')
    text=text[:start]+'| R (A) | FCIDUMP SHA | Recorded QAT HCI | Recorded QAT HI-VQE | Current retained-state energy (Eh) | Status |\n|---:|---|---:|---:|---:|---|\n'+'\n'.join(rows)+f'\n\nUpdated 2026-10-02. [Anchor audit and claim boundaries]({audit_link}). The two current anchors supersede their historical curve checkpoints. No geometry is certified as an exact ground state. Comparisons use the repository reference ledger at the same geometry; a lower finite-M energy does not prove exactness or a runtime advantage.\n\n'+text[end:]
    text=text.replace('## Curated overview figures','## Historical curve figures')
    text=text.replace('The curve shows the nine geometry-matched','These figures predate the October anchor refinement and remain historical. The current values are in the table above. The curve shows the nine geometry-matched')
    p.write_text(text)
    p=ROOT/'research/n2/RESULTS.md'; text=p.read_text()
    insert=f'''\n## Current anchor results (2026-10-02)\n\n| Geometry | Retained-state energy (Eh) | Difference from recorded HCI (µHa) | Status |\n|---:|---:|---:|---|\n| 0.90 Å | -109.062606676067 | -6.2761 | M2500 completed; independent replay passed; fixed-M solver gate passed |\n| 3.00 Å | {e:.12f} | {(e-hci)*1e6:+.4f} | M2500 interrupted after 21/24 sweeps; BEST state evaluated twice |\n\n[Audit protocol, evidence and limitations]({audit_link}). Both are finite-M retained-state results. Optimizer Ritz values are not interchangeable with retained-state expectation values. The 3.00 Å stage is incomplete; its best-sweep index and discarded weight are unknown. Exact ground-state and full-curve certification remain unestablished.\n\nThe sections below preserve historical calculations and replay failures. Their running/partial labels describe those archived snapshots, not current jobs. Historical optimizer energies are not independently verified retained-state bounds.\n'''
    text=text.replace('\n', '\n'+insert,1)
    text=text.replace('Every source/checkpoint energy comparison fails','In this historical nine-checkpoint campaign, every source/checkpoint energy comparison fails')
    text=text.replace('## 4. DMRG calculations','## 4. Historical DMRG calculations')
    text=text.replace('| DMRG / MPS HPC run, 3.00 Å | **−108.9614568676** | +0.039 | Yes |', '| DMRG / MPS HPC run, 3.00 Å | **−108.9614568676** | +0.039 | Optimizer value; retained bound unverified |')
    text=text.replace('| DMRG / MPS HPC run, 2.00 Å | −108.9851329122 | — | Yes |', '| DMRG / MPS HPC run, 2.00 Å | −108.9851329122 | — | Optimizer value; retained bound unverified |')
    p.write_text(text)
    p=ROOT/'research/n2/GEOMETRIES.md'; text=p.read_text()
    text=text.replace('Each section describes',f'Current anchor results are summarized in the [October refinement audit]({audit_link}) and [current overview](README.md). Values explicitly marked archived below remain historical.\n\nEach section describes')
    text=text.replace('- Current `hpc_record` DMRG/MPS value:','- Historical `hpc_record` DMRG/MPS value:')
    text=text.replace('- Status: active comparison point, with a DMRG provenance mismatch requiring resolution before curve-wide claims.',f'- Current M2500 BEST retained-state energy: `{e:.12f} Eh`; evaluated twice after runtime interruption; no optimizer or bond-dimension convergence claim.\n- Status: interrupted-stage state validated; the historical/live FCIDUMP equivalence question remains separate from the hash-verified live-Hamiltonian run.')
    p.write_text(text)
    p=ROOT/'docs/status/N2_STATUS.md'; text=p.read_text()
    text=text.replace('\n','\n\n> Historical status snapshot dated 2026-08-29. Its memory limits, active-job labels and blocker diagnoses do not describe the October server campaign. See [current N₂ status](../../research/n2/STATUS.md) and [refinement audit](../../research/n2/phase2/production/REFINEMENT_20261001_REVIEW.md). Preserved as historical evidence.\n',1)
    p.write_text(text)
    review=f'''# N₂ anchor refinement review — 2026-10-02

## Results and allowed claims

| Geometry | Independently evaluated retained energy (Eh) | M2000-to-current gain (µHa) | Difference from recorded HCI (µHa) | Outcome |
|---:|---:|---:|---:|---|
| 0.90 Å | -109.062606676067 | 7.1977 | -6.2761 | 24 M2500 sweeps completed; fixed-M solver gate passed |
| 3.00 Å | {e:.12f} | {summary['gain_from_M2000_microha']:.4f} | {summary['above_recorded_hci_microha']:+.4f} | 21/24 sweeps completed; interrupted during sweep 22 |

Energies are retained-state expectations, not pre-truncation optimizer Ritz energies. For 3.00 Å the last logged Ritz energy is {summary['last_optimizer_energy_eh']:.12f} Eh; it is diagnostic only. Its last completed sweep discarded weight is {summary['last_completed_sweep_discarded_weight']:.6g}; that value is not assigned to the saved BEST checkpoint. BEST's sweep index and discarded weight are unknown because the stage did not finish writing metadata.

The 0.90 Å replay agrees with the saved direct expectation within 1.42e-14 Eh. Its final retained sweep directions still differ by approximately 0.135 µHa, so the fixed-M solver gate is distinguished from retained-state stability and bond-dimension convergence. The 3.00 Å BEST checkpoint was loaded in two fresh processes; normalized energies differ by {report['fresh_process_difference_eh']:.3g} Eh. Norm squared values are {report['evaluations'][0]['norm_squared']:.16g} and {report['evaluations'][1]['norm_squared']:.16g}. This validates the stored state; it does not complete the interrupted optimization.

No exact-ground-state certificate, full nine-point certification, speed advantage over HCI, or quantum advantage is claimed. The references are the geometry-matched values recorded in the repository ledger, not a newly surveyed literature record. Historical/live FCIDUMP equivalence remains unresolved; these calculations use the live geometry-specific hashes, checked against their own archived metadata.

The published issue bodies were checked through the web reader on 2026-10-02: [0.90 Å HCI](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/195) records -109.0626004 Eh and [3.00 Å HCI](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/188) records -108.9614962 Eh, matching the ledger. The reported HCI runs used 4480 cores; their wall times cannot be compared directly with this 18-thread refinement, which also inherits earlier M2000 preparation. The [3.00 Å HI-VQE issue](https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io/issues/115) matches the recorded -108.9612287 Eh. This is a check of the served issue bodies, not a comprehensive or uncached survey of new submissions.

## Provenance and recovery

- 0.90 Å FCIDUMP: `{n['geometries']['0.90A']['fcidump_sha256']}`.
- 3.00 Å FCIDUMP: `{n['geometries']['3.00A']['fcidump_sha256']}`.
- Both use 14 electrons, 28 spatial orbitals, SU2 with 2S=0, and the recorded orbital permutation and core energy.
- The FCIDUMP constant term was parsed for both anchors and matched their recorded `ecore` within 1e-12 Eh. It is included once in the replay MPO; energies are reported using that file's total-energy convention.
- Original source checkpoints were copied and byte-verified before refinement. The preparation manifest, original source metadata, frozen plan, launch record and controller outcomes are retained.
- The original 0.90 Å worker exited 1 after DMRG completed because a nested replay inherited a restricted CPU affinity. The `numactl --all` repair and a real affinity regression check are recorded. Only replay was repeated; DMRG was not rerun.
- 3.00 Å exited by SIGTERM (-15) at the 18-hour cap. Peak sampled process-tree RSS was 127.35 GiB, below its 180 GiB cap. The runtime-stop classification is an inference from the timestamps and memory evidence; the original controller's combined memory/runtime wording is preserved.
- Before audit, all 88 BEST files, raw result metadata, production log, plan and controller status were hashed. Each fresh process loaded its own byte-verified copy. Source hashes were checked again after both evaluations. Evaluation writes occurred only in audit scratch copies.
- The first evaluation attempt exhausted the replay helper's 8 GB block2 arena and aborted. Its manifest and error log are retained under `interrupted_checkpoint_audit_arena8gb_failure`. The successful attempt explicitly requested a 32 GB arena; the default helper setting remains 8 GB for existing callers. This was an allocation limit inside block2, not exhaustion of server RAM or proof of checkpoint corruption.
- The raw 3.00 Å `result.json` is archived in the audit directory. Its current status is reconciled to `partial`; completed stages and energy fields still describe the earlier M2000 KET. The audited M2500 BEST energy is separate, with no fabricated completed-stage entry or optimizer/checkpoint match flag.

## Resources and reproducibility

Production used 18 physical cores per anchor, BLAS=1, 32 GB block2 stack setting, and two NUMA memory nodes per job. Peaks were 111.30 GiB (0.90 Å) and 127.35 GiB (3.00 Å), sampled by the controller across process trees. They are observed samples, not continuously measured maxima. The 0.90 Å calculation took 14.9965 hours; 3.00 Å was capped at 18 hours. Historical stage metadata include earlier work, so aggregate inherited fields should not be read as incremental refinement cost.

The frozen plan records M2500, maximum 24 sweeps, minimum 6, eight final zero-noise sweeps, energy tolerance 1e-8 Eh, and final Davidson threshold 1e-9. The 18-versus-36-thread preparation experiment measured replay contractions, with only about 10.6% speedup from doubling threads. Full-sweep scaling is unmeasured. The audit uses the original Hamiltonian reconstruction and ordering code but fresh driver instances; it is a repeatability check within the same software implementation, not an independent solver cross-check.

Audit command (from the server N₂ worktree):

```sh
nohup /home/hclau/quantum_chemistry/.venv/bin/python -u results/reviews/20261002/audit_n2_interrupted_checkpoint.py > audit.log 2>&1 &
```

The audit script refuses an existing output directory to prevent overwriting evidence. To reproduce, preserve the archived directory and adapt the output path in a reviewed copy of the script. The script records hashes, software source commit, copied file manifests, two evaluations and comparison tolerance. It performs no optimization. Git stores compact metadata and logs; MPS tensors remain on the server and their hashes are committed. Cloning GitHub alone cannot reproduce energies without those tensors and FCIDUMPs.

## Evidence

- [Frozen plan](../../../../results/n2_phase2/production/refinement_20261001/PLAN.json)
- [Controller outcome](../../../../results/n2_phase2/production/refinement_20261001/CAMPAIGN_STATUS.json)
- [0.90 Å summary](../../../../results/n2_phase2/production/refinement_20261001/0p90/FINAL_SUMMARY.json)
- [0.90 Å replay recovery certificate](../../../../results/n2_phase2/production/refinement_20261001/0p90/REPLAY_RECOVERY_CERTIFICATE.json)
- [3.00 Å summary](../../../../results/n2_phase2/production/refinement_20261001/3p00/FINAL_SUMMARY.json)
- [3.00 Å repeated-state audit](../../../../results/n2_phase2/production/refinement_20261001/3p00/interrupted_checkpoint_audit/AUDIT_REPORT.json)
- [Audit source and tensor hashes](../../../../results/n2_phase2/production/refinement_20261001/3p00/interrupted_checkpoint_audit/MANIFEST.json)
- [Implementation hashes and environment](../../../../results/n2_phase2/production/refinement_20261001/3p00/interrupted_checkpoint_audit/IMPLEMENTATION_AND_ENVIRONMENT.json)
- [Replay implementation delta from the recorded base commit](../../../../results/n2_phase2/production/refinement_20261001/3p00/interrupted_checkpoint_audit/AUDIT_CODE.patch)
- [Core-energy convention check](../../../../results/n2_phase2/production/refinement_20261001/3p00/interrupted_checkpoint_audit/CORE_ENERGY_CHECK.json)
- [External reference check](../../../../results/reviews/20261002/N2_REFERENCE_CHECK.json)
- [Audit implementation](../../../../results/reviews/20261002/audit_n2_interrupted_checkpoint.py)

## Next work

Continue a verified copy of 3.00 Å BEST for a small bounded zero-noise M2500 experiment, with per-sweep retained-energy persistence and a final independent replay. Measure full-sweep scaling before selecting additional threads. Then test larger-M stability under a measured memory budget and resolve the seven historical curve replay mismatches. No new production calculation was launched during this review.
'''
    (ROOT/'research/n2/phase2/production/REFINEMENT_20261001_REVIEW.md').write_text(review)
    p=ROOT/'research/n2/phase2/production/README.md'
    p.write_text(p.read_text()+'\n## October 2026 anchor refinement\n\n[Audited outcomes and reproducibility](REFINEMENT_20261001_REVIEW.md): 0.90 Å completed; 3.00 Å hit the runtime cap and its retained BEST state was audited twice. Neither is a full-curve or exact-ground-state certificate.\n')
    p=C/'README.md'; text=p.read_text()
    text=text.replace('Production has not been launched. This is a separate, frozen M2500 experiment; the historical n2_production_v1 profile is unchanged.',
        'Production launched 2026-10-01 at 18:42 Singapore and finished 2026-10-02 at 12:43 Singapore. 0.90 Å completed; 3.00 Å was interrupted by the runtime cap. Both retained states now have independent evaluation evidence. See [the final review](../../../../research/n2/phase2/production/REFINEMENT_20261001_REVIEW.md). The preparation protocol below remains the frozen historical plan; it is not an instruction to relaunch this campaign.')
    text=text.replace('## Tomorrow\'s inspection','## Outcome inspection')
    p.write_text(text)
    print(json.dumps(summary,indent=2))


if __name__ == '__main__':
    main()
