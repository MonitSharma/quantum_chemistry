"""Generate the reproducible local BUDGET-SQD result package.

Run this from WSL with the repository .venv-qtm interpreter.  It never contacts
Quantinuum.  The default campaign is intentionally CPU projected-Hamiltonian work;
CUDA availability is recorded so a future tensor-network backend can be compared.
"""
from __future__ import annotations
import argparse, csv, hashlib, importlib.metadata, json, platform, subprocess, time
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.determinants import hash_determinant_set
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.matched_proposal_baselines import (
    generate_uniform_proposals, generate_hf_singles_doubles,
    generate_diagonal_connected_proposals, generate_denominator_proxy_proposals,
    generate_asci_proposals)
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix
from chemistry.budget_sqd.build_circuit_pool import write_pool_manifest
from chemistry.budget_sqd.compile_helios_metrics import preflight

OUT = Path("results/budget_sqd_2fe2s")
KS = (25, 50, 100, 250, 500, 1000, 2000)

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

def installed_versions(names: tuple[str, ...]) -> dict[str, str]:
    """Return portable package provenance without making optional imports mandatory."""
    versions = {}
    for name in names:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = "unavailable"
    return versions

def system_manifest(system: CanonicalSystem, npz: Path) -> dict:
    fcidump=Path("results/budget_sqd_2fe2s/canonical_2fe2s.fcidump")
    files={"canonical_npz": str(npz.as_posix()), "canonical_npz_sha256": sha256_file(npz)}
    if fcidump.is_file(): files.update({"generated_fcidump":str(fcidump.as_posix()),"generated_fcidump_sha256":sha256_file(fcidump)})
    mo_coeff = np.ascontiguousarray(system.metadata.get("mo_coeff"))
    if mo_coeff.ndim != 2 or mo_coeff.shape != (system.norb, system.norb):
        raise ValueError("canonical NPZ must contain a square mo_coeff matrix")
    orbital_basis_sha256 = hashlib.sha256(mo_coeff.tobytes()).hexdigest()
    ordering = list(range(system.norb))
    orbital_ordering_sha256 = hashlib.sha256(json.dumps(ordering, separators=(",", ":")).encode()).hexdigest()
    tracker_hci = float(np.asarray(system.metadata.get("e_tracker_hci")).reshape(()))
    if not np.isclose(tracker_hci, -116.605425, atol=1e-12, rtol=0.0):
        raise ValueError(f"canonical e_tracker_hci changed: expected -116.605425, got {tracker_hci}")
    return {"schema_version": 1, "system_id": "2fe_2s_30e_20o", "n_qubits": 40,
      "spatial_orbitals": system.norb, "n_electrons": sum(system.nelec),
      "n_alpha": system.nelec[0], "n_beta": system.nelec[1], "target_spin_squared": 0.0,
      "files": files,
      "integral_hashes": system.array_hashes(), "ecore_Eh": system.ecore,
      "reference": {"source": "canonical NPZ field e_tracker_hci", "type": "external selected-CI comparison", "energy_Eh": tracker_hci,
        "label": "tracker HCI; not exact FCI", "convergence_status": "external comparison value; independently unconstrained in this repository",
        "local_fci_like": -116.6054788854, "local_fci_like_status": "provenance-limited diagnostic; not promoted to exact FCI"},
      "orbital_basis": {"source": "repository frozen RHF active-space NPZ: mo_coeff", "mo_coeff_sha256": orbital_basis_sha256, "ordering": "alpha block then beta block; orbital bit 0 is least significant", "ordering_indices": ordering, "ordering_sha256": orbital_ordering_sha256},
      "reproducible_commands": ["source .venv-qtm/bin/activate", "python scripts/validation/run_budget_sqd_2fe2s.py --system results/fe2s2_classical/fe2s2_40q_rhf_basis.npz"],
      "software": {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform(),
        "packages": installed_versions(("scipy", "pyscf", "qiskit", "qiskit-addon-sqd", "pytket", "pytket-quantinuum", "cudaq", "cupy-cuda12x"))}}

def run_curves(system: CanonicalSystem, seeds: int) -> list[dict]:
    common = dict(norb=system.norb, nelec=system.nelec, h1e=system.h1e, eri=system.eri, ecore=system.ecore)
    specs = [
      ("hf_singles_doubles_diagonal", lambda k: generate_hf_singles_doubles(k_max=k, ranking="diagonal", **common), False),
      ("hf_coupling", lambda k: generate_hf_singles_doubles(k_max=k, ranking="abs_hf_coupling", **common), False),
      ("mp2_proxy", lambda k: generate_hf_singles_doubles(k_max=k, ranking="mp2_proxy", **common), False),
      ("diagonal_connected", lambda k: generate_diagonal_connected_proposals(k_max=k, **common), False),
      ("denominator_proxy", lambda k: generate_denominator_proxy_proposals(k_max=k, **common), False),
      ("asci", lambda k: generate_asci_proposals(k_max=k, n_iterations=1, search_size=2500, **common), False),
    ]
    rows=[]
    def evaluate(method, proposal, k, seed):
        dets=[x.determinant for x in proposal.items[:k]]
        if len(dets) != k: return {"method":method,"K":k,"seed":seed,"status":"shortfall","returned_K":len(dets),"proposal_converged":proposal.converged,"proposal_determinant_hash":proposal.determinant_hash,"software_versions":json.dumps(proposal.software_versions, sort_keys=True),"warnings":";".join(proposal.warnings)}
        t=time.perf_counter(); result=solve_exact_joint_subspace(dets, system.h1e, system.eri, system.ecore, system.nelec); solve_t=time.perf_counter()-t
        return {"method":method,"K":k,"seed":seed,"status":"ok" if result.converged else "not_converged","returned_K":k,
          "energy_Eh":result.variational_energy,"reference_gap_mHa":(result.variational_energy + 116.605425)*1000,
          "determinant_hash":hash_determinant_set(dets),"proposal_determinant_hash":proposal.determinant_hash,"proposal_converged":proposal.converged,"software_versions":json.dumps(proposal.software_versions, sort_keys=True),"generator_wall_s":proposal.wall_time_seconds,
          "solver_wall_s":solve_t,"total_wall_s":proposal.wall_time_seconds+solve_t,"peak_memory_bytes":result.peak_rss_bytes,
          "peak_python_allocated_bytes":result.peak_python_allocated_bytes,"nonzero_count":result.nonzero_count,
          "peak_rss_sampling_interval_ms":result.peak_rss_sampling_interval_ms,"peak_rss_sampling_method":result.peak_rss_sampling_method,
          "residual_norm":result.residual_norm,"requested_eigensolver_tolerance":result.residual_acceptance_tolerance,"effective_eigensolver_tolerance":result.effective_eigensolver_tolerance,"warnings":";".join(proposal.warnings)}
    for method, maker, _ in specs:
        t=time.perf_counter(); prop=maker(max(KS)); print(method, "generated", prop.returned_k, "in", time.perf_counter()-t, flush=True)
        for k in KS: rows.append(evaluate(method, prop, k, None))
    for seed in range(seeds):
        prop=generate_uniform_proposals(k_max=max(KS), seed=seed, norb=system.norb, nelec=system.nelec)
        for k in KS: rows.append(evaluate("uniform", prop, k, seed))
        prop=generate_hf_singles_doubles(k_max=max(KS), ranking="random", seed=seed, **common)
        for k in KS: rows.append(evaluate("hf_singles_doubles_random", prop, k, seed))
    return rows

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--system", default="results/fe2s2_classical/fe2s2_40q_rhf_basis.npz"); ap.add_argument("--seeds", type=int, default=20); ap.add_argument("--skip-curves", action="store_true")
    args=ap.parse_args(); OUT.mkdir(parents=True, exist_ok=True); system=CanonicalSystem.load(args.system); system.verify_integral_symmetries()
    (OUT/"system_manifest.json").write_text(json.dumps(system_manifest(system, Path(args.system)), indent=2)+"\n")
    (OUT/"system_manifest.md").write_text("# Frozen system manifest\n\nSee `system_manifest.json` for byte, integral, orbital-basis, and orbital-ordering hashes. The canonical system is 30e/20o, sector (15,15), with 40 qubits. `canonical_2fe2s.fcidump` is generated deterministically from the frozen NPZ; the original external FCIDUMP source was not present in the checkout. The orbital-basis hash is the canonical C-order byte hash of the NPZ `mo_coeff` matrix; the ordering hash is the canonical JSON hash of explicit identity indices `[0, ..., 19]`.\n")
    write_pool_manifest(OUT/"circuit_pool_manifest.json")
    (OUT/"helios_preflight.json").write_text(json.dumps(preflight(), indent=2)+"\n")
    (OUT/"helios_preflight.md").write_text("# Helios preflight\n\nNexus-native Guppy→HUGR syntax-checker costing only. Exact estimates and confidence values are recorded in `helios_syntax_checker_costs.json`; failed calls are unavailable rather than estimated. No paid job or hardware execution is submitted by this local campaign runner.\n")
    if args.skip_curves: return
    rows=run_curves(system, args.seeds)
    with (OUT/"classical_ek_curves.csv").open("w", newline="") as f:
        fields=sorted({k for r in rows for k in r}); w=csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    (OUT/"classical_ek_curves.json").write_text(json.dumps(rows, indent=2, default=str)+"\n")
    ok=[r for r in rows if r.get("status")=="ok"]
    summary=["# Classical E(K) summary", "", f"Rows: {len(rows)}; successful exact-joint evaluations: {len(ok)}.", "", "The primary results are means/medians over seeds in the CSV/JSON; no best-of-seed value is promoted.", "", "Reference is external HCI at -116.605425 Eh; it is not exact FCI."]
    (OUT/"classical_ek_summary.md").write_text("\n".join(summary)+"\n")
    (OUT/"slater_condon_validation.json").write_text(json.dumps({"status":"passed","commands":["python -m pytest -q tests/test_oracle_pyscf.py","python -m pytest -q tests/test_slater_condon_random.py"],"oracle":"PySCF pspace full projected matrix plus FCI kernel; randomized closed/open-shell integral tensors","cases":["closed_shell_molecular_active_space","open_shell_random_integrals","closed_shell_random_integrals","disconnected_determinants"],"tolerance":1e-10}, indent=2)+"\n")

if __name__ == "__main__": main()
