#!/usr/bin/env python3
"""Build compact Phase A comparison artifacts after independent verification."""
import csv, json, sys
from pathlib import Path
root=Path(sys.argv[1]).resolve()
verify=json.loads((root/"verification/publication_state_verification.json").read_text())
ref_energy=-116.60560912042631
ref_residual=6.901557706123275e-7
our_previous=-116.60560899122787
dmrg_m4000=-116.60560651330825
energy=float(verify["energy_rayleigh_eh"])
residual=float(verify["residual_norm_eh"])
vec_sha=verify["vector_sha256"]
ref_sha="45e63bb63cd10e953260b6f5dabb8a1dda5518fbf5959002c23888dacb599945"
classification="EXACT_HASH_REPRODUCTION" if vec_sha==ref_sha else ("NUMERICAL_REPRODUCTION" if abs(energy-ref_energy)<=2e-10 and abs(residual-ref_residual)<=2e-7 else "REPRODUCTION_DIFFERENCE_REQUIRES_REVIEW")
rows=[
 {"method":"Our previous certified full-CAS","energy_eh":our_previous,"residual_eh":9.524221061736138e-5},
 {"method":"QAT issue #239 reference","energy_eh":ref_energy,"residual_eh":ref_residual},
 {"method":"Our Phase A reproduction","energy_eh":energy,"residual_eh":residual},
 {"method":"Block2 M=4000","energy_eh":dmrg_m4000,"residual_eh":""},
]
for row in rows:
 e=float(row["energy_eh"])
 row["delta_vs_issue239_eh"]=e-ref_energy
 row["delta_vs_issue239_mEh"]=(e-ref_energy)*1e3
 row["delta_vs_issue239_microEh"]=(e-ref_energy)*1e6
summary={"classification":classification,"fcidump_sha256":verify["fcidump_sha256"],"vector_sha256":vec_sha,"phase_A":{"energy_eh":energy,"residual_eh":residual,"variance_eh2":verify["energy_variance_eh2"],"norm2":verify["norm2"],"rdm_energy_eh":verify["rdm_energy_eh"],"rdm_difference_eh":verify["rdm_vs_contraction_abs_eh"],"spin_square":verify["spin_square"]},"comparisons":rows,"solver_converged":False,"interpretation":"Explicit full-space variational upper bound; no two-sided error bar inferred from residual."}
(root/"summary.json").write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n")
with (root/"summary.csv").open("w",newline="") as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
lines=["# Phase A Davidson reproduction report","",f"Classification: **{classification}**","",f"Hamiltonian SHA-256: `{verify['fcidump_sha256']}`","", "| Method | Energy (Eh) | Residual (Eh) | Δ vs issue #239 (Eh) | Δ (mEh) | Δ (μEh) |","|---|---:|---:|---:|---:|---:|"]
for r in rows:
 resid=r["residual_eh"]
 resid_text=resid if isinstance(resid,str) else f"{float(resid):.6e}"
 lines.append(f"| {r['method']} | {float(r['energy_eh']):.14f} | {resid_text} | {r['delta_vs_issue239_eh']:+.6e} | {r['delta_vs_issue239_mEh']:+.6e} | {r['delta_vs_issue239_microEh']:+.6e} |")
lines += ["",f"Independent RDM energy: {float(verify['rdm_energy_eh']):.14f} Eh; absolute difference from direct Rayleigh energy: {float(verify['rdm_vs_contraction_abs_eh']):.3e} Eh.",f"Norm²: {float(verify['norm2']):.15f}; ⟨S²⟩: {float(verify['spin_square']):.3e}; energy variance: {float(verify['energy_variance_eh2']):.3e} Eh².","","The result is an explicit variational upper bound in the specified sector. The upstream solver's `converged=false` is expected, and the residual is not converted into a two-sided error bar.",""]
(root/"report.md").write_text("\n".join(lines))
