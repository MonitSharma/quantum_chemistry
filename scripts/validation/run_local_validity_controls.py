"""Run local ideal validity controls with sector-deviation accounting."""
from __future__ import annotations
import hashlib, json, sys
from dataclasses import asdict
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.build_circuit_pool import CircuitCandidate
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.local_sampling import sample_candidate

OUT = ROOT / "results" / "budget_sqd_2fe2s"
SEEDS = (101, 103, 107, 109, 113)

def _hash(value): return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()
def _candidate(label, edges, angles, rationale):
    return CircuitCandidate(f"phase3_control_{label}", edges, [[min(a,b)%20,max(a,b)%20] for a,b in edges], [1.0]*len(edges), angles, 0, "alpha[0:20] | beta[0:20], orbital rotations via number-preserving Givens", len(edges)+1, len(edges), _hash({"edges":edges,"angles":angles,"label":label}), _hash(angles), rationale, "phase3_control")
def _primary():
    payload=json.loads((OUT/"circuit_generations.json").read_text(encoding="utf-8")); return next(row for row in payload["candidates"] if row["candidate_id"]=="generation_2_hybrid_angle_3")
def main():
    primary=_primary(); edges=primary["graph_edges"]; angles=primary["parameters"]
    controls=[_candidate("hf_preparation_measurement", [], [], "Hartree-Fock preparation plus measurement"),
              _candidate("hf_one_givens_layer", [[0,1],[20,21]], [0.04,0.04], "Hartree-Fock plus one shallow number-preserving Givens layer"),
              _candidate("near_zero_matched_depth", edges, [1e-4]*len(edges), "matched-depth near-zero-angle circuit"),
              _candidate("random_angle_matched_depth", edges, [float(x) for x in np.random.default_rng(4242).uniform(-0.08,0.08,len(edges))], "matched-depth random-angle number-preserving circuit")]
    npz=np.load(ROOT/"results"/"fe2s2_classical"/"fe2s2_40q_rhf_basis.npz"); system_hash=hashlib.sha256((ROOT/"results"/"fe2s2_classical"/"fe2s2_40q_rhf_basis.npz").read_bytes()).hexdigest()
    rows=[]
    for candidate in controls:
        for seed in SEEDS:
            stream=sample_candidate(candidate,1000,seed=seed,system_hash=system_hash); samples=np.asarray(stream["samples"],dtype=bool); deviations=[]; valid=0; alpha_valid=0; beta_valid=0; orbital=np.zeros(20,dtype=int)
            for row in samples:
                determinant=Determinant.from_sqd_convention(row); da=determinant.alpha.bit_count()-15; db=determinant.beta.bit_count()-15; deviations.append({"delta_N_alpha":da,"delta_N_beta":db}); valid += da==0 and db==0; alpha_valid += da==0; beta_valid += db==0
            rows.append({"candidate_id":candidate.candidate_id,"seed":seed,"shots":1000,"source_hash":candidate.source_hash,"parameter_hash":candidate.parameter_hash,"raw_data_hash":stream["raw_data_hash"],"particle_valid_rate":valid/1000,"alpha_sector_valid_rate":alpha_valid/1000,"beta_sector_valid_rate":beta_valid/1000,"joint_valid_rate":valid/1000,"single_particle_deviations":sum(abs(x["delta_N_alpha"]) + abs(x["delta_N_beta"]) == 1 for x in deviations),"multi_particle_deviations":sum(abs(x["delta_N_alpha"]) + abs(x["delta_N_beta"]) > 1 for x in deviations),"total_hamming_weight_deviation":sum(abs(x["delta_N_alpha"]) + abs(x["delta_N_beta"]) for x in deviations),"orbital_bit_flip_frequency":(orbital/1000).tolist(),"delta_distribution":deviations,"depth":candidate.depth_before_compilation,"two_qubit_gates":candidate.two_qubit_gates_before_compilation})
        print(candidate.candidate_id, flush=True)
    manifest=[asdict(candidate) for candidate in controls]
    (OUT/"emulator_validity_control_manifest.json").write_text(json.dumps({"schema_version":1,"controls":manifest,"local_shots_per_seed":1000,"seeds":SEEDS,"physical_jobs_submitted":0},indent=2)+"\n",encoding="utf-8")
    (OUT/"emulator_validity_control_results.json").write_text(json.dumps({"schema_version":1,"rows":rows,"physical_jobs_submitted":0},indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"controls":len(controls),"rows":len(rows)}))
if __name__=="__main__": main()
