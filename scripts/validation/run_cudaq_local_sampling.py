"""Run a small, non-submitting CUDA-Q sample campaign for all eight candidates."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.build_circuit_pool import build_circuit_pool
from chemistry.budget_sqd.cudaq_sampling import sample_candidate_cudaq
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.sample_schema import analyze_samples, make_sample_stream
from chemistry.budget_sqd.system import CanonicalSystem


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=10)
    parser.add_argument("--target", default="tensornet-mps")
    parser.add_argument("--output", default="results/budget_sqd_2fe2s/cudaq_local_sampling.json")
    args = parser.parse_args()
    system = CanonicalSystem.load(ROOT / "results/fe2s2_classical/fe2s2_40q_rhf_basis.npz")
    records = []
    for index, candidate in enumerate(build_circuit_pool()):
        try:
            record = sample_candidate_cudaq(candidate, shots=args.shots, target=args.target, seed=41 + index)
            raw_samples = record.pop("samples")
            system_manifest = json.loads(
                (ROOT / "results/budget_sqd_2fe2s/system_manifest.json").read_text(encoding="utf-8")
            )
            system_hash = system_manifest["files"]["canonical_npz_sha256"]
            stream = make_sample_stream(
                raw_samples,
                system_hash=system_hash,
                circuit_hash=candidate.source_hash,
                backend="cudaq",
                backend_type="local_gpu",
                compiler_version=record["compiler"],
                seed=record["seed"],
                ideal_noisy_hardware="ideal",
            )
            record["sample_stream"] = stream
            record["analysis"] = analyze_samples(stream, nelec=(15, 15))
            valid_determinants = {
                Determinant.from_sqd_convention(row)
                for row in stream["samples"]
                if Determinant.from_sqd_convention(row).is_valid(15, 15)
            }
            if valid_determinants:
                energy = solve_exact_joint_subspace(
                    sorted(valid_determinants, key=lambda d: (d.alpha, d.beta)),
                    system.h1e, system.eri, system.ecore, system.nelec,
                )
                record["analysis"]["unique_joint_energy_Eh"] = energy.variational_energy
                record["analysis"]["unique_joint_solver_residual"] = energy.residual_norm
        except Exception as exc:
            record = {
                "candidate_id": candidate.candidate_id,
                "circuit_source_hash": candidate.source_hash,
                "backend": "cudaq",
                "backend_type": "local_gpu",
                "target": args.target,
                "shots": 0,
                "status": "unavailable",
                "error": f"{type(exc).__name__}: {exc}",
            }
        records.append(record)
        print(candidate.candidate_id, record["shots"], record.get("transpiled_operation_count", "unavailable"), flush=True)
    payload = {
        "schema_version": 1,
        "system": "2fe_2s_30e_20o",
        "campaign": "local_cudaq_gpu_discovery",
        "submission": False,
        "records": records,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {output}")


if __name__ == "__main__":
    main()
