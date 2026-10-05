"""Curate current N2 presentation while preserving other systems and history."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from scripts.reporting.build_n2_readme_comparisons import read_data

rows=read_data()
table=['| R (Å) | QAT HCI (Eh) | QAT HI-VQE (Eh) | Project DMRG (Eh) | Δ HCI (µHa) | Project evidence |',
       '|---:|---:|---:|---:|---:|---|']
for row in rows:
    status=('Replay matched; fixed-M gate '+('passed' if row['gate'] else '**failed**')) if row['current'] else 'Historical; tensors unavailable'
    table.append(f"| {row['r']:.2f} | [{row['hci']:.7f}]({row['hci_source']}) | [{row['hivqe']:.7f}]({row['hivqe_source']}) | {row['ours']:.12f} | {row['delta_hci']:+.3f} | {status} |")
ledger='\n'.join(table)

def section(prefix):
    return f'''Two project checkpoints, **0.90 Å and 3.00 Å**, now reproduce their retained energies in independent replays. **HCI and HI-VQE are external Quantum Advantage Tracker references**; our DMRG results are calculations from this repository, with no QAT acceptance established. Lower energy is better. A finite-method comparison and a matched replay do not certify an exact ground-state energy.

### Where our current results stand

![Current N₂ anchors compared with QAT HCI and HI-VQE references]({prefix}research/n2/figures/readme/current_anchors.svg)

At **0.90 Å**, M3000 is **9.777 µHa below HCI** and **76.477 µHa below HI-VQE**. Its fixed-M gate passed, but the M2500→M3000 improvement of 3.501 µHa leaves bond-dimension convergence open. At **3.00 Å**, M2500 is **13.343 µHa above HCI** and **254.157 µHa below HI-VQE**. Its retained-state stability gate **failed**: 0.310 µHa spread versus the unchanged 0.100 µHa threshold.

### The full published N₂ curve

![Full nine-point N₂ reference curve and differences from QAT HCI]({prefix}research/n2/figures/readme/full_dissociation_curve.svg)

**QAT contains HCI and HI-VQE reference energies at all nine geometries, from 0.80 to 3.00 Å.** The recent [Yoo et al. paper, arXiv:2601.06935v2](https://arxiv.org/html/2601.06935v2#S3.SS2), revised 12 September 2026, reports this same cc-pVDZ CAS(14e,28o) curve in **Figure 6 and Table 4**. All nine HI-VQE energies match QAT exactly; tight HCI energies match at the paper's six-decimal precision. The plot retains QAT's seven-decimal HCI values. [Transcribed paper data and precision notes]({prefix}benchmarks/reference_results/N2_HIVQE_PAPER_2601_06935V2.json).

The upper panel shows the complete published reference grid; the lower panel resolves differences in microhartree along the same physical bond coordinate. Lines connect reported points, with no fitted or invented energies beyond the published 0.80–3.00 Å range. **Our currently replayed project curve contains only two anchors**, shown as blue diamonds. Open gray circles are seven historical project records whose checkpoint tensor sets are unavailable; they are not newly validated.

<details>
<summary>All nine geometries: energies, source links, and evidence status</summary>

{ledger}

`Δ HCI = (E_project − E_HCI) × 10⁶`, in microhartree (µHa). Negative means below the recorded HCI reference. Gaps use the reported, rounded reference energies; they are not uncertainty estimates. Each reference energy links to its geometry-specific QAT submission. Project values come from the canonical ledger; historical entries retain their evidence limitations.

</details>

The historical-versus-live 3.00 Å Hamiltonian equivalence remains unresolved. The comparisons above use the recorded live geometry identity; they do not equate the missing historical integral bytes.

Detailed sweep, truncation, stability, and resource figures are in the [completed follow-up review]({prefix}research/n2/phase2/production/FOLLOWUP_20261005_REVIEW.md). [Plot data and provenance]({prefix}research/n2/figures/readme/figure_manifest.json) · [Current status]({prefix}research/n2/STATUS.md).

'''

p=ROOT/'README.md';text=p.read_text(encoding='utf-8')
start=text.index('## Part I: classical benchmark results');end=text.index('## Part II: quantum and hybrid research',start)
text=text[:start]+'## Part I: classical benchmark results\n\n'+section('')+text[end:]
lines=text.splitlines()
for i,line in enumerate(lines):
    if line.startswith('- **A promising but still exploratory MPS curve:'):
        lines[i]='- **Two independently replayed project anchors:** 0.90 Å M3000 is 9.777 µHa below recorded HCI; 3.00 Å M2500 is 13.343 µHa above it. Seven other geometry records remain historical because their tensors are unavailable.'
    if line.startswith('- **M2500 progress, 2 October:'):
        lines[i]='- **Evidence gates remain visible:** the 0.90 Å fixed-M gate passed; the 3.00 Å retained stability gate failed. A copied-state directional audit and one-site polish are running in a separate detached campaign; M3000 escalation requires new evidence. Neither anchor establishes exact ground-state or bond-dimension convergence.'
    if line.startswith('1. **Repair the retained-MPS evidence chain.**'):
        lines[i]='1. **Resolve the remaining classical evidence gates.** Diagnose the 3.00 Å directional difference on copied checkpoints, preserve the failed retained gate, and assess the remaining 0.90 Å bond-dimension change. Recover missing historical tensors before promoting a complete curve.'
text='\n'.join(lines)+'\n'
text=text.replace('[Readme plot generator](scripts/reporting/build_n2_readme_figures.py)','[Readme comparison plot generator](scripts/reporting/build_n2_readme_comparisons.py)')
start=text.index('## Current canonical records —')
text=text[:start]+'''## Current canonical records — 5 October 2026

The N₂ headline row reports the independently replayed 3.00 Å M2500 state. Its retained stability gate failed, and no exact-ground-state certificate is claimed. The current 0.90 Å M3000 anchor is presented separately above.

Programme pages: [N2](research/n2/), [2Fe–2S](research/2fe2s/), [4Fe–4S](research/4fe4s/).

The copied-state diagnostic is running under nohup on the server. [Frozen plan, launch receipt, validation, and inspection commands](results/n2_phase2/production/directional_20261005/README.md). This documentation revision starts no additional calculation.
'''
p.write_text(text,encoding='utf-8')
p=ROOT/'research/n2/README.md';text=p.read_text(encoding='utf-8')
heading='## Current results and reference comparisons' if '## Current results and reference comparisons' in text else '## Geometry overview'
start=text.index(heading);end=text.index('## B. Benchmark definition',start)
body=section('')
# Research page is two levels below the repository root.
body=body.replace('](research/n2/','](')
body=body.replace('](benchmarks/','](../../benchmarks/')
body=body.replace('The full published N₂ curve','Geometry overview')
text=text[:start]+'## Current results and reference comparisons\n\n'+body+text[end:]
text=text.replace('### Geometry overview','## Geometry overview')
text=text.replace('## F. Evidence\n\n## Evidence','## F. Evidence')
p.write_text(text,encoding='utf-8')
print('Updated root and N2 READMEs from current canonical records; full source-linked ledger retained.')
